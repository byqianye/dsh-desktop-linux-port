#!/bin/bash
# Install the out-of-process Sharp facade into one extracted desktop tree.
#
#   install-image-worker.sh <tree> <arch>
#     tree = out-x64 | out-arm64
#     arch = x64 | arm64
#
# Layout produced (all outside app.asar, which standalone Node cannot read):
#   <tree>/resources/image-worker/{client.cjs,worker.cjs}
#   <tree>/resources/image-worker/worker-modules/node_modules/{sharp,@img/*,...}
#   <tree>/resources/app/dsh/node_modules/sharp/  <- facade package replacing native sharp
set -euo pipefail

TREE="${1:?用法: install-image-worker.sh <tree> <arch>}"
ARCH="${2:?用法: install-image-worker.sh <tree> <arch>}"
ROOT="$(cd "$(dirname "$0")" && pwd)"
case "$TREE" in
  /*) SRC="$TREE/resources" ;;
  *)  SRC="$ROOT/$TREE/resources" ;;
esac
NM="$SRC/app/dsh/node_modules"
WORKER="$SRC/image-worker"

[ -d "$NM" ] || { echo "找不到 node_modules: $NM" >&2; exit 1; }

echo "== 安装 image-worker ($ARCH) -> $TREE"

# ---------------------------------------------------------------- worker ----
mkdir -p "$WORKER/worker-modules/node_modules"
cp "$ROOT/image-worker-src/client.cjs" "$WORKER/client.cjs"
cp "$ROOT/image-worker-src/worker.cjs" "$WORKER/worker.cjs"

# --------------------------------------------------- private sharp closure ---
# Only what `sharp` needs to load libvips out of process: the JS package itself plus
# the platform binaries and its two runtime dependencies.
#
# Re-running this script must not copy the facade into its own worker closure: after a
# first install `$NM/sharp` is the facade, and its only file is `dist/index.cjs`. The
# original native package always lives in `.sharp-native-backup/sharp` once installed.
W="$WORKER/worker-modules/node_modules"
rm -rf "$W/sharp" "$W/@img" "$W/detect-libc" "$W/semver"
mkdir -p "$W/@img"
NATIVE_SHARP="$NM/sharp"
if [ -d "$NM/.sharp-native-backup/sharp" ]; then
  NATIVE_SHARP="$NM/.sharp-native-backup/sharp"
fi
if [ ! -f "$NATIVE_SHARP/dist/sharp.cjs" ]; then
  echo "找不到原生 sharp：$NATIVE_SHARP 不是完整包（只有 facade？）" >&2
  echo "请从上游 dmg / npm 重新解出 sharp 后再跑本脚本。" >&2
  exit 1
fi
cp -a "$NATIVE_SHARP" "$W/sharp"
if [ ! -f "$W/sharp/dist/sharp.cjs" ]; then
  echo "worker 闭包里的 sharp 仍是 facade，拒绝继续" >&2
  exit 1
fi
cp -a "$NM/@img/colour" "$W/@img/colour"
case "$ARCH" in
  x64)
    cp -a "$NM/@img/sharp-linux-x64" "$W/@img/sharp-linux-x64"
    cp -a "$NM/@img/sharp-libvips-linux-x64" "$W/@img/sharp-libvips-linux-x64"
    ;;
  arm64)
    cp -a "$NM/@img/sharp-linux-arm64" "$W/@img/sharp-linux-arm64"
    cp -a "$NM/@img/sharp-libvips-linux-arm64" "$W/@img/sharp-libvips-linux-arm64"
    ;;
  *) echo "未知架构: $ARCH" >&2; exit 1 ;;
esac
for dep in detect-libc semver; do
  [ -d "$NM/$dep" ] && cp -a "$NM/$dep" "$W/$dep"
done
echo "  闭包: $(find "$WORKER/worker-modules" -type f | wc -l) 个文件, $(du -sh "$WORKER/worker-modules" | cut -f1)"

# ------------------------------------------------------- facade replacement --
# Move the native sharp aside (kept for diagnostics but no longer resolvable) and
# install a facade that mirrors the real package's `main` so the Host's
# createRequire(...)("sharp") resolves here.
if [ -d "$NM/sharp" ] && [ ! -d "$NM/.sharp-native-backup/sharp" ]; then
  mkdir -p "$NM/.sharp-native-backup"
  mv "$NM/sharp" "$NM/.sharp-native-backup/sharp"
fi
SHARP_VER="$(python3 -c "import json; print(json.load(open('$W/sharp/package.json'))['version'])" 2>/dev/null)" \
  || { echo "读不到 $W/sharp/package.json 的版本（原生包不完整？）" >&2; exit 1; }
FACADE="$NM/sharp"
mkdir -p "$FACADE/dist"
cat > "$FACADE/package.json" <<JSON
{
  "name": "sharp",
  "version": "$SHARP_VER",
  "description": "Out-of-process Sharp facade: keeps libvips out of the Electron process on Linux.",
  "main": "./dist/index.cjs",
  "type": "commonjs",
  "engines": { "node": ">=20.9.0" },
  "license": "Apache-2.0"
}
JSON
cat > "$FACADE/dist/index.cjs" <<'JS'
'use strict';
/**
 * Sharp facade entry point.
 *
 * Mirrors the real package's `main` so `createRequire(...)("sharp")` resolves here.
 * The implementation lives in the resources-level image-worker directory because it
 * must spawn a standalone Node process, and standalone Node cannot read `app.asar`.
 */
const { existsSync } = require('node:fs');
const { dirname, join } = require('node:path');

/** Resources root: this file sits at <resources>/app/dsh/node_modules/sharp/dist/. */
function resourcesRoot() {
  const configured = process.env.DSH_DESKTOP_RESOURCES_DIR;
  if (configured !== undefined && configured !== '') return configured;
  return join(__dirname, '..', '..', '..', '..', '..');
}

const candidates = [
  join(resourcesRoot(), 'image-worker', 'client.cjs'),
  process.env.DSH_DESKTOP_RESOURCES_DIR
    ? join(process.env.DSH_DESKTOP_RESOURCES_DIR, 'image-worker', 'client.cjs')
    : '',
];

for (const candidate of candidates) {
  if (candidate !== '' && existsSync(candidate)) {
    module.exports = require(candidate);
    return;
  }
}

throw new Error(
  'sharp: image worker is missing. Expected <resources>/image-worker/client.cjs; ' +
  'the DeepSeek Harness Linux build ships it beside the runtime payload.',
);
JS

echo "  facade: $FACADE"

# Smoke-test the private closure on the bundled Node before declaring success.
NODE_BIN="$SRC/runtime/primary-runtime/dependencies/node/bin/node"
if [ -x "$NODE_BIN" ]; then
  "$NODE_BIN" -e '
    const sharp = require(process.argv[1]);
    sharp({ create: { width: 8, height: 8, channels: 3, background: "#123456" } })
      .png().toBuffer()
      .then((buf) => sharp(buf).metadata())
      .then((md) => {
        if (md.format !== "png" || md.width !== 8) throw new Error("bad metadata: " + JSON.stringify(md));
        process.stdout.write("  worker 闭包自检: png " + md.width + "x" + md.height + "\n");
      })
      .catch((error) => { console.error("  worker 闭包自检失败: " + error.message); process.exit(1); });
  ' "$W/sharp" || { echo "worker 闭包不可用" >&2; exit 1; }
fi
echo "  完成"
