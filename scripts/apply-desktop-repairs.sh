#!/bin/bash
# Focused repair overlay; run only against a disposable, extracted resources tree.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ASSETS="$HERE"
[ -d "$ASSETS/patches" ] || ASSETS="$(cd "$HERE/.." && pwd)"
RESOURCES="${1:?usage: apply-desktop-repairs.sh <resources> <x64|arm64>}"
ARCH="${2:?usage: apply-desktop-repairs.sh <resources> <x64|arm64>}"
case "$ARCH" in x64|arm64) ;; *) echo "unsupported arch: $ARCH" >&2; exit 2;; esac
MAIN="$RESOURCES/app/lib/main.js"
[ -f "$MAIN" ] || { echo "missing main entry: $MAIN" >&2; exit 1; }
# Validate both transforms before writing any payload. Anchor drift stops the overlay.
python3 - "$ASSETS" "$MAIN" <<'PY'
import importlib.util, sys
from pathlib import Path
root, main = map(Path, sys.argv[1:])
def load(name):
    spec = importlib.util.spec_from_file_location(name, root / "patches" / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
text, status = load("patch-main").apply_tray_restart(main.read_text(encoding="utf-8"))
if status.startswith("missing"):
    raise SystemExit(status)
text, _ = load("patch-diagnostics").transform(text)
import subprocess
subprocess.run(["node", "--input-type=module", "--check"], input=text, text=True, check=True)
PY
python3 "$ASSETS/scripts/clean-runtime-shims.py" "$RESOURCES"
python3 "$ASSETS/scripts/runtime-manifest.py" "$RESOURCES" --arch "$ARCH" --preflight
python3 "$ASSETS/patches/patch-main.py" "$MAIN" --tray-restart-only
python3 "$ASSETS/patches/patch-diagnostics.py" "$MAIN"
install -m 0644 "$ASSETS/diagnostics-src/dsh-diagnostics.cjs" "$RESOURCES/app/lib/dsh-diagnostics.cjs"
python3 "$ASSETS/patches/patch-quit-lifecycle.py" "$MAIN" --check
python3 "$ASSETS/patches/patch-diagnostics.py" "$MAIN" --check
node --check "$MAIN"
python3 "$ASSETS/scripts/runtime-manifest.py" "$RESOURCES" --arch "$ARCH"
python3 "$ASSETS/scripts/runtime-manifest.py" "$RESOURCES" --arch "$ARCH" --check
