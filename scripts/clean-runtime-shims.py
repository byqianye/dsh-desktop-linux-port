#!/usr/bin/env python3
"""Remove only dangling Node shims whose package trees are deliberately trimmed."""
import os
import sys
from pathlib import Path

TARGETS = {
    "npm": "../lib/node_modules/npm/bin/npm-cli.js",
    "npx": "../lib/node_modules/npm/bin/npx-cli.js",
    "corepack": "../lib/node_modules/corepack/dist/corepack.js",
}

def clean(resources: Path) -> list[str]:
    node = resources / "runtime/primary-runtime/dependencies/node"
    removed = []
    for name, target in TARGETS.items():
        link = node / "bin" / name
        if link.is_symlink() and os.readlink(link) == target and not link.exists():
            link.unlink()
            removed.append(link.relative_to(resources).as_posix())
    return removed

if __name__ == "__main__":
    try:
        removed = clean(Path(sys.argv[1]).resolve(strict=True))
    except (OSError, IndexError) as exc:
        print(f"clean-runtime-shims: {exc}", file=sys.stderr)
        raise SystemExit(1)
    for path in removed:
        print("removed known dangling package shim: " + path)
    print(f"checked known Node shims; removed {len(removed)}")
