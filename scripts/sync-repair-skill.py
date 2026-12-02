#!/usr/bin/env python3
"""Synchronize the DSH Desktop repair overlay into the effective porting skill."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile


FILES = {
    "patches/patch-main.py": "patches/patch-main.py",
    "patches/patch-quit-lifecycle.py": "patches/patch-quit-lifecycle.py",
    "patches/patch-diagnostics.py": "patches/patch-diagnostics.py",
    "scripts/runtime-manifest.py": "scripts/runtime-manifest.py",
    "scripts/clean-runtime-shims.py": "scripts/clean-runtime-shims.py",
    "diagnostics-src/dsh-diagnostics.cjs": "diagnostics-src/dsh-diagnostics.cjs",
    "tests/test_tray_restart.py": "tests/test_tray_restart.py",
    "tests/tray-restart-runtime.cjs": "tests/tray-restart-runtime.cjs",
    "tests/quit-lifecycle-runtime.cjs": "tests/quit-lifecycle-runtime.cjs",
    "tests/test_diagnostics.py": "tests/test_diagnostics.py",
    "tests/diagnostics-runtime.cjs": "tests/diagnostics-runtime.cjs",
    "tests/test_runtime_manifest.py": "tests/test_runtime_manifest.py",
    "scripts/apply-desktop-repairs.sh": "apply-repairs.sh",
    "trim-app-tree.sh": "trim-app-tree.sh",
    "tests/test_runtime_trim.py": "tests/test_runtime_trim.py",
    "tests/test_repair_overlay.py": "tests/test_repair_overlay.py",
}
META_NAME = "DSH-LOCAL.json"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def mode(path: Path) -> str:
    return format(stat.S_IMODE(path.stat().st_mode), "04o")


def git_head(root: Path) -> str:
    try:
        return subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def source_entries(source: Path) -> list[dict[str, str]]:
    entries = []
    for src_rel, dst_rel in FILES.items():
        src = source / src_rel
        if not src.is_file():
            raise SystemExit(f"missing overlay source: {src}")
        entries.append({"source": src_rel, "destination": dst_rel, "sha256": sha256(src), "mode": mode(src)})
    return entries


def metadata(source: Path) -> dict:
    return {
        "schema": 1,
        "kind": "dsh-local-repair-overlay",
        "source": {
            "repository": "dsh-linux-repair",
            "commit": git_head(source),
            "relative_files": True,
        },
        "upstream_provenance": "../../UPSTREAM.json",
        "overlay": {
            "scope": "DSH Desktop rc.5 Electron resources",
            "replay": "apply-repairs.sh",
            "checks": ["lifecycle", "diagnostics", "node-syntax", "runtime-manifest"],
            "rollback": "../dsh-desktop-linux-backups/backup-1",
        },
        "files": source_entries(source),
    }


def destination(skill_root: Path) -> Path:
    return skill_root / "modules/port-macos-to-linux/assets/dsh-desktop-linux"


def atomic_copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dst.parent, prefix=f".{dst.name}.", delete=False) as tmp:
        tmp_path = Path(tmp.name)
        with src.open("rb") as inp:
            shutil.copyfileobj(inp, tmp)
        tmp.flush()
        os.fsync(tmp.fileno())
    os.chmod(tmp_path, stat.S_IMODE(src.stat().st_mode))
    os.replace(tmp_path, dst)


def backup(dest: Path, root: Path) -> Path | None:
    if not dest.exists():
        return None
    b1 = root / "backup-1"
    b2 = root / "backup-2"
    root.mkdir(parents=True, exist_ok=True)
    if b1.exists():
        if b2.exists():
            shutil.rmtree(b2)
        os.replace(b1, b2)
    shutil.copytree(dest, b1, symlinks=True)
    return b1


def compare(source: Path, dest: Path) -> list[str]:
    problems = []
    expected = metadata(source)
    meta = dest / META_NAME
    if not meta.is_file():
        problems.append(f"missing {meta}")
    else:
        try:
            actual = json.loads(meta.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            problems.append(f"invalid {meta}: {exc}")
        else:
            if actual != expected:
                problems.append(f"provenance drift: {meta}")
    for item in expected["files"]:
        path = dest / item["destination"]
        if not path.is_file():
            problems.append(f"missing {path}")
            continue
        if sha256(path) != item["sha256"] or mode(path) != item["mode"]:
            problems.append(f"drift: {path}")
    return problems


def apply(source: Path, dest: Path, skill_root: Path) -> None:
    expected = metadata(source)
    problems = compare(source, dest) if dest.exists() else ["destination absent"]
    if not problems:
        print("already synchronized")
        return
    backup_dir = skill_root / "modules/port-macos-to-linux/assets/dsh-desktop-linux-backups"
    saved = backup(dest, backup_dir)
    for item in expected["files"]:
        atomic_copy(source / item["source"], dest / item["destination"])
    atomic_copy_from_bytes(json.dumps(expected, ensure_ascii=False, indent=2).encode("utf-8") + b"\n", dest / META_NAME, 0o644)
    print(f'synchronized {len(expected["files"])} files')
    if saved:
        print(f"rollback backup: {saved}")


def atomic_copy_from_bytes(data: bytes, dst: Path, file_mode: int) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dst.parent, prefix=f".{dst.name}.", delete=False) as tmp:
        tmp_path = Path(tmp.name)
        tmp.write(data)
        tmp.flush()
        os.fsync(tmp.fileno())
    os.chmod(tmp_path, file_mode)
    os.replace(tmp_path, dst)


def rollback(dest: Path, backup_root: Path, generation: int, skill_root: Path) -> None:
    source = backup_root / f"backup-{generation}"
    if not source.is_dir():
        raise SystemExit(f"rollback backup missing: {source}")
    current_backup_root = skill_root / "modules/port-macos-to-linux/assets/dsh-desktop-linux-backups"
    # Rotation renames or removes the selected generation; stage it first.
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix='.rollback-') as tmp:
        staged = Path(tmp) / 'selected'
        shutil.copytree(source, staged, symlinks=True)
        backup(dest, current_backup_root)
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(staged, dest, symlinks=True)
    print(f"restored {source} -> {dest}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--skill-root", type=Path, default=Path.home() / ".dsh/skills/portable-tauri-app-install")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true", help="verify the effective skill without changing it")
    group.add_argument("--rollback", type=int, choices=(1, 2), metavar="GEN", help="restore backup-1 or backup-2")
    args = parser.parse_args()
    source = args.source_root.resolve()
    skill_root = args.skill_root.expanduser().resolve()
    dest = destination(skill_root)
    if args.rollback:
        rollback(dest, skill_root / "modules/port-macos-to-linux/assets/dsh-desktop-linux-backups", args.rollback, skill_root)
        return 0
    if args.check:
        problems = compare(source, dest)
        if problems:
            print("\n".join(problems))
            return 1
        print("repair skill synchronized")
        return 0
    apply(source, dest, skill_root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
