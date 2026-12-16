#!/usr/bin/env python3
"""Describe the final Linux resources without replacing the upstream provenance."""
import argparse
import hashlib
import json
import os
import stat
import sys
import tempfile
from pathlib import Path

NAME = 'linux-port-manifest.json'
RUNTIME = Path('app/dsh/desktop-runtime.json')
BASELINE = Path('app/dsh/desktop-runtime.upstream.json')

def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

def load(path):
    with path.open(encoding='utf-8') as f:
        return json.load(f)

def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()

def atomic(path, content):
    if path.exists() and path.read_bytes() == content:
        return
    fd, tmp = tempfile.mkstemp(prefix='.' + path.name + '-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(content)
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def inventory(root, excluded=()):
    result = []
    for directory, dirs, files in os.walk(root, followlinks=False):
        dirs.sort()
        for name in sorted(dirs + files):
            p = Path(directory) / name
            rel = p.relative_to(root).as_posix()
            if rel in excluded:
                continue
            mode = p.lstat().st_mode
            if stat.S_ISLNK(mode):
                target = os.readlink(p)
                try:
                    resolved = p.resolve(strict=True)
                except (OSError, RuntimeError) as exc:
                    raise ValueError('unresolved symlink: ' + rel + ' -> ' + target) from exc
                if os.path.isabs(target) or not resolved.is_relative_to(root.resolve()):
                    raise ValueError('escaping/absolute symlink: ' + rel)
                result.append({'path': rel, 'type': 'symlink', 'target': target})
            elif stat.S_ISREG(mode):
                result.append({'path': rel, 'type': 'file', 'bytes': p.stat().st_size,
                               'sha256': sha(p), 'executable': bool(mode & 0o111)})
            elif not stat.S_ISDIR(mode):
                raise ValueError('unsupported file type: ' + rel)
    return sorted(result, key=lambda x: x['path'])

def runtime_descriptor(resources, baseline, arch, upstream_bytes):
    root = resources / RUNTIME.parent
    if not isinstance(baseline, dict) or baseline.get('schemaVersion') != 1:
        raise ValueError('unsupported desktop-runtime schema')
    release = baseline.get('release')
    if not isinstance(release, dict) or any(not isinstance(release.get(k), str) for k in ('version', 'nodeVersion', 'pnpmVersion')):
        raise ValueError('invalid release metadata')
    packages = baseline.get('sharedPackages')
    if not isinstance(packages, list):
        raise ValueError('invalid sharedPackages')
    names = set()
    for p in packages:
        name = p.get('name', '')
        rel = Path(p.get('path', ''))
        if not name or name in names or rel.is_absolute() or '..' in rel.parts or str(rel) != 'node_modules/' + name:
            raise ValueError('invalid shared package path/name')
        names.add(name)
        actual = load(root / rel / 'package.json')
        if actual.get('version') != p.get('version'):
            raise ValueError('shared package version drift: ' + name)
    for name in ('@deepseek-ai/dsh', '@deepseek-ai/dsh-desktop-host'):
        if not any(p['name'] == name and p['version'] == release['version'] for p in packages):
            raise ValueError('missing/mismatched required package: ' + name)
    # Existing consumers require the v1 regular-file shape. Symlinks have a separate
    # full-tree inventory; only real files belong in the compatibility descriptor.
    files = [{k: v for k, v in p.items() if k != 'type'} for p in inventory(root, {'desktop-runtime.json'}) if p['type'] == 'file']
    if not (resources / BASELINE).exists():
        files.append({k: v for k, v in virtual_file(BASELINE.name, upstream_bytes).items() if k != 'type'})
    files.sort(key=lambda p: p['path'])
    return {'schemaVersion': 1, 'release': release, 'platform': 'linux', 'arch': arch,
            'sharedPackages': packages, 'files': files,
            'linuxPort': {'schemaVersion': 1, 'upstreamFile': BASELINE.name,
                          'upstreamSha256': hashlib.sha256(upstream_bytes).hexdigest()}}

def virtual_file(path, content):
    return {'path': str(path), 'type': 'file', 'bytes': len(content),
            'sha256': hashlib.sha256(content).hexdigest(), 'executable': False}


def run(resources, arch, check, preflight=False):
    resources = resources.resolve(strict=True)
    if arch not in ('x64', 'arm64'):
        raise ValueError('unsupported Linux arch')
    descriptor = resources / RUNTIME
    original = resources / BASELINE
    if original.exists():
        upstream_bytes = original.read_bytes()
    else:
        if check:
            raise ValueError('missing preserved upstream descriptor')
        upstream_bytes = descriptor.read_bytes()
        if 'linuxPort' in json.loads(upstream_bytes):
            raise ValueError('derived descriptor has lost upstream provenance')
    baseline = json.loads(upstream_bytes)
    expected = runtime_descriptor(resources, baseline, arch, upstream_bytes)
    # Validate the entire tree before any metadata is changed.
    files = inventory(resources, {NAME})
    if not original.exists():
        files.append(virtual_file(BASELINE.as_posix(), upstream_bytes))
    files = [p for p in files if p['path'] != RUNTIME.as_posix()]
    files.append(virtual_file(RUNTIME.as_posix(), encode(expected)))
    files.sort(key=lambda p: p['path'])
    manifest = {'schemaVersion': 1, 'platform': 'linux', 'arch': arch,
                'release': baseline['release']['version'],
                'upstreamDescriptorSha256': hashlib.sha256(upstream_bytes).hexdigest(), 'files': files}
    target = resources / NAME
    if check:
        if load(descriptor) != expected:
            raise ValueError('desktop-runtime metadata/files drift')
        if load(target) != manifest:
            raise ValueError('Linux resources added/deleted/modified or target metadata drift')
        if descriptor.stat().st_mode & 0o111:
            raise ValueError('desktop-runtime executable mode drift')
    elif not preflight:
        if not original.exists():
            atomic(original, upstream_bytes)
        atomic(descriptor, encode(expected))
        atomic(target, encode(manifest))
    label = 'CHECK' if check else ('PREFLIGHT' if preflight else 'GENERATE')
    print(label + ' Linux resources: ' + str(len(files)) + ' entries, ' + arch)

if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('resources', type=Path)
    ap.add_argument('--arch', required=True, choices=('x64', 'arm64'))
    group = ap.add_mutually_exclusive_group()
    group.add_argument('--check', action='store_true')
    group.add_argument('--preflight', action='store_true', help='validate inputs without writing metadata')
    args = ap.parse_args()
    try:
        run(args.resources, args.arch, args.check, args.preflight)
    except (OSError, ValueError, KeyError, TypeError) as e:
        print('runtime-manifest: ' + str(e), file=sys.stderr)
        sys.exit(1)
