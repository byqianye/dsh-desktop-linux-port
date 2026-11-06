'use strict';
/**
 * Out-of-process raster worker for the DeepSeek Harness desktop shell.
 *
 * Runs on the bundled standalone Node runtime — never on Electron — so libvips is
 * loaded in a process that shares no symbol space with Chromium, GTK, or Electron's
 * Node environment. A libvips fault therefore kills only this worker; the client
 * notices the exit and restarts it on the next request, so image handling degrades to
 * a failed operation instead of taking the desktop shell down.
 *
 * Wire format over stdio, both directions:
 *   [4-byte LE uint32 header length][header JSON (utf8)][optional payload bytes]
 *
 * Sources are addressed by handle. Uploads are deduplicated by content digest, and a
 * handle is only evicted after it has been idle for HANDLE_TTL_MS, so a handle cannot
 * disappear while another request is still using it.
 */
const { createHash } = require('node:crypto');
const { createRequire } = require('node:module');
const { existsSync } = require('node:fs');
const { join } = require('node:path');

/**
 * Resolve Sharp from this worker's private closure.
 *
 * The closure sits beside the worker (`worker-modules/`) so libvips loads from paths
 * physically outside `app.asar` (standalone Node has no asar support), and so the
 * Electron process tree never resolves this copy.
 */
function resolveSharp() {
  const vendored = join(__dirname, 'worker-modules', 'node_modules', 'sharp', 'package.json');
  if (existsSync(vendored)) return createRequire(vendored)('sharp');
  const hint = process.env.DSH_IMAGE_SHARP_ROOT;
  if (hint !== undefined && hint !== '') return createRequire(join(hint, 'package.json'))('sharp');
  return require('sharp');
}

const sharp = resolveSharp();

/** Bounded cache of uploaded sources, addressed by handle; the client reuses them. */
const HANDLES = new Map();
/** Content digest -> handle, so uploading the same bytes twice never creates a second handle. */
const DIGESTS = new Map();
const MAX_HANDLES = 64;
/** Resident-byte cap; the TTL sweep usually keeps the cache far below it. */
const MAX_HANDLE_BYTES = 512 * 1024 * 1024;
/** Idle time after which a handle is safe to drop: no live request can be that old. */
const HANDLE_TTL_MS = 60_000;
/** A freshly uploaded handle may be waiting for its run frame; never sweep it this young. */
const HANDLE_MIN_AGE_MS = 5_000;
let nextHandle = 1;
let residentBytes = 0;

/** Buffers travel as tagged base64 inside JSON so the client can revive them. */
function encodeValue(value) {
  if (Buffer.isBuffer(value)) return { __dshBuffer: value.toString('base64') };
  if (value instanceof Uint8Array) return { __dshBuffer: Buffer.from(value).toString('base64') };
  if (Array.isArray(value)) return value.map(encodeValue);
  if (value !== null && typeof value === 'object') {
    const out = {};
    for (const key of Object.keys(value)) {
      const inner = value[key];
      if (inner === undefined) continue;
      out[key] = encodeValue(inner);
    }
    return out;
  }
  return value;
}

function serializeError(error) {
  return {
    name: error && error.name ? String(error.name) : 'Error',
    message: error && error.message ? String(error.message) : String(error),
    code: error && error.code !== undefined ? String(error.code) : undefined,
  };
}

/**
 * Drop handles that have been idle longer than HANDLE_TTL_MS.
 *
 * Eviction is age-based rather than insertion-based on purpose: the client holds a
 * source handle from upload until its terminal reply, so a handle younger than the TTL
 * may still be referenced by an in-flight request. A hard cap only applies after the
 * age sweep, which means it can never fire under normal DSH concurrency.
 */
function forgetEntry(handle, entry) {
  HANDLES.delete(handle);
  residentBytes -= entry.buffer.byteLength;
  if (DIGESTS.get(entry.digest) === handle) DIGESTS.delete(entry.digest);
}

function sweepHandles() {
  const now = Date.now();
  for (const [handle, entry] of HANDLES) {
    if (now - entry.at <= HANDLE_TTL_MS) continue;
    forgetEntry(handle, entry);
  }
  // The caps are a backstop for a client that never sends `release`. Never evict a
  // handle that a run request is currently using, and never one uploaded moments ago
  // that may be waiting for its run frame.
  while (HANDLES.size > MAX_HANDLES || residentBytes > MAX_HANDLE_BYTES) {
    let victim;
    for (const [handle, entry] of HANDLES) {
      if (entry.busy === true || now - entry.at < HANDLE_MIN_AGE_MS) continue;
      victim = handle;
      break;
    }
    if (victim === undefined) break;
    const entry = HANDLES.get(victim);
    forgetEntry(victim, entry);
  }
}

function rememberHandle(buffer, force) {
  const digest = createHash('sha256').update(buffer).digest('hex');
  if (force !== true) {
    const existing = DIGESTS.get(digest);
    if (existing !== undefined) {
      const entry = HANDLES.get(existing);
      if (entry !== undefined) {
        entry.at = Date.now();
        return existing;
      }
      DIGESTS.delete(digest);
    }
  } else {
    const existing = DIGESTS.get(digest);
    if (existing !== undefined) {
      const entry = HANDLES.get(existing);
      // A forced re-upload must not delete a handle that another request is still
      // using; leave that orphan to the TTL sweep.
      if (entry === undefined || entry.busy !== true) forgetHandle(existing);
    }
  }
  const handle = nextHandle++;
  HANDLES.set(handle, { buffer, digest, at: Date.now(), busy: false });
  residentBytes += buffer.byteLength;
  DIGESTS.set(digest, handle);
  sweepHandles();
  return handle;
}

function forgetHandle(handle) {
  const entry = HANDLES.get(handle);
  if (entry === undefined) return;
  forgetEntry(handle, entry);
}

/**
 * Replay the recorded lazy pipeline against real libvips.
 *
 * Operations are replayed generically, so any chainable Sharp method the Host uses in
 * future keeps working without touching this worker.
 */
function buildPipeline(request, buffer) {
  let image = sharp(buffer, request.inputOptions ?? {});
  for (const op of request.ops ?? []) {
    const method = image[op.name];
    if (typeof method !== 'function') {
      throw new Error(`image worker: unknown pipeline operation ${String(op.name)}`);
    }
    const result = method.apply(image, op.args ?? []);
    if (result !== undefined) image = result;
  }
  return image;
}

/** Apply the explicit output format when the client recorded one. */
function applyFormat(pipeline, terminal, options) {
  const encoder = pipeline[terminal.format];
  if (typeof encoder !== 'function') {
    throw new Error(`image worker: unknown output format ${String(terminal.format)}`);
  }
  const result = encoder.call(pipeline, options);
  return result === undefined ? pipeline : result;
}

async function runTerminal(request, buffer) {
  const terminal = request.terminal ?? {};
  const formatOptions = terminal.formatOptions ?? null;
  const pipeline = formatOptions === null
    ? buildPipeline(request, buffer)
    : applyFormat(buildPipeline(request, buffer), terminal, formatOptions);

  if (terminal.name === 'metadata') {
    return { json: encodeValue(await sharp(buffer, request.inputOptions ?? {}).metadata()) };
  }
  if (terminal.name === 'stats') {
    return { json: encodeValue(await pipeline.stats()) };
  }
  if (terminal.name === 'toFile') {
    return { json: encodeValue(await pipeline.toFile(terminal.path)) };
  }
  if (terminal.name === 'toBuffer') {
    if (terminal.raw === true) {
      return { json: null, payload: await pipeline.raw().toBuffer() };
    }
    if (terminal.resolveWithObject === true) {
      const result = await pipeline.toBuffer({ resolveWithObject: true });
      return { json: encodeValue({ info: result.info }), payload: result.data };
    }
    return { json: null, payload: await pipeline.toBuffer() };
  }
  throw new Error(`image worker: unsupported terminal operation ${String(terminal.name)}`);
}

async function handleFrame(header, payload) {
  if (header.kind === 'upload') {
    return {
      header: { id: header.id, ok: true, json: { handle: rememberHandle(payload, header.force === true) } },
    };
  }
  if (header.kind === 'release') {
    forgetHandle(header.handle);
    return { header: { id: header.id, ok: true, json: null } };
  }
  if (header.kind === 'ping') {
    return { header: { id: header.id, ok: true, json: { pid: process.pid, versions: process.versions } } };
  }
  if (header.kind !== 'run') throw new Error(`image worker: unsupported request kind ${String(header.kind)}`);
  const entry = header.uploaded === true ? HANDLES.get(header.handle) : undefined;
  const buffer = header.uploaded === true ? entry?.buffer : payload;
  if (!Buffer.isBuffer(buffer)) {
    const error = new Error('image worker: source bytes are no longer available');
    error.code = 'SOURCE_GONE';
    throw error;
  }
  if (entry !== undefined) {
    entry.at = Date.now();
    entry.busy = true;
  }
  let result;
  try {
    result = await runTerminal(header, buffer);
  } finally {
    if (entry !== undefined) {
      entry.at = Date.now();
      entry.busy = false;
    }
  }
  return {
    header: {
      id: header.id,
      ok: true,
      json: result.json ?? null,
      payloadLength: result.payload ? result.payload.length : 0,
    },
    payload: result.payload,
  };
}

/* ---------------------------------------------------------------- framing -- */
let inbound = Buffer.alloc(0);
let writing = Promise.resolve();

function frame(header, payload) {
  const headerBytes = Buffer.from(JSON.stringify(header), 'utf8');
  const prefix = Buffer.alloc(4);
  prefix.writeUInt32LE(headerBytes.length, 0);
  return payload && payload.length
    ? Buffer.concat([prefix, headerBytes, payload])
    : Buffer.concat([prefix, headerBytes]);
}

function send(header, payload) {
  const bytes = frame(header, payload);
  writing = writing.then(() => new Promise((resolve) => {
    if (process.stdout.write(bytes)) resolve();
    else process.stdout.once('drain', resolve);
  }));
  return writing;
}

function drainInbound() {
  for (;;) {
    if (inbound.length < 4) return;
    const headerLength = inbound.readUInt32LE(0);
    if (headerLength === 0 || headerLength > 8 * 1024 * 1024) {
      process.stderr.write('image worker: malformed frame header\n');
      process.exit(2);
    }
    if (inbound.length < 4 + headerLength) return;
    let header;
    try {
      header = JSON.parse(inbound.toString('utf8', 4, 4 + headerLength));
    } catch {
      process.stderr.write('image worker: request header is not valid JSON\n');
      process.exit(2);
      return;
    }
    const payloadLength = Number.isInteger(header.payloadLength) ? header.payloadLength : 0;
    if (inbound.length < 4 + headerLength + payloadLength) return;
    const payload = payloadLength === 0
      ? Buffer.alloc(0)
      : Buffer.from(inbound.subarray(4 + headerLength, 4 + headerLength + payloadLength));
    inbound = inbound.subarray(4 + headerLength + payloadLength);
    void dispatch(header, payload);
  }
}

async function dispatch(header, payload) {
  try {
    const result = await handleFrame(header, payload);
    await send(result.header, result.payload);
  } catch (error) {
    await send({ id: header.id, ok: false, error: serializeError(error) });
  }
}

process.stdin.on('data', (chunk) => {
  inbound = inbound.length === 0 ? chunk : Buffer.concat([inbound, chunk]);
  drainInbound();
});
/* The client owns this process: a closed request pipe ends the worker. */
process.stdin.on('end', () => process.exit(0));
process.stdin.on('close', () => process.exit(0));
process.stdout.on('error', () => process.exit(0));
