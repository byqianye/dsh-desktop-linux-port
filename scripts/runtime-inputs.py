#!/usr/bin/env python3
"""Inspect and prepare runtime inputs for the Linux port."""

import argparse
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path


NATIVE_PACKAGES = (
    ("sharp-linux-{arch}.tgz", "sharp", "@img/sharp-linux-{arch}"),
    ("sharp-libvips-linux-{arch}.tgz", "sharp", "@img/sharp-libvips-linux-{arch}"),
    ("koffi-linux-{arch}.tgz", "koffi", "@koromix/koffi-linux-{arch}"),
    ("sherpa-onnx-linux-{arch}.tgz", "sherpa-onnx-node", "sherpa-onnx-linux-{arch}"),
    ("ARB-linux-{arch}.tgz", "node-addon-require-builtin", "node-addon-require-builtin-linux-{arch}-gnu"),
    ("ripgrep-linux-{arch}.tgz", "@vscode/ripgrep", "@vscode/ripgrep-linux-{arch}"),
    ("nas-linux-{arch}.tgz", "@deepseek-ai/node-addon-system", "@deepseek-ai/node-addon-system-linux-{arch}"),
    ("libreoffice-kit-linux-{arch}-glibc.tgz", "@deepseek-ai/libreoffice-kit", "@deepseek-ai/libreoffice-kit-linux-{arch}-glibc"),
    ("node-pty.tgz", "node-pty", None),
)


def fail(message):
    raise ValueError(message)


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"cannot read JSON {path}: {exc}")


def release_info(resources):
    resources = Path(resources)
    runtime_path = resources / "runtime/primary-runtime/runtime.json"
    runtime = read_json(runtime_path)
    plist = resources.parent / (
        "Frameworks/Electron Framework.framework/Versions/A/Resources/Info.plist"
    )
    try:
        with plist.open("rb") as stream:
            electron = plistlib.load(stream).get("CFBundleVersion")
    except (OSError, plistlib.InvalidFileException) as exc:
        fail(f"cannot read Electron Info.plist {plist}: {exc}")

    result = {
        "desktop": runtime.get("desktopVersion"),
        "electron": str(electron) if electron is not None else None,
        "node": runtime.get("node"),
        "python": runtime.get("python"),
        "pnpm": runtime.get("pnpm"),
    }
    missing = [key for key, value in result.items() if not value]
    if missing:
        fail(f"release metadata missing: {', '.join(missing)}")
    return result, runtime_path, runtime


def inspect_release(resources):
    result, _, _ = release_info(resources)
    print(json.dumps(result, sort_keys=True))


def parse_version(value):
    match = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.-]+))?(?:\+[0-9A-Za-z.-]+)?", value)
    if not match:
        fail(f"unsupported semantic version: {value}")
    major, minor, patch = map(int, match.group(1, 2, 3))
    prerelease = match.group(4)
    return major, minor, patch, prerelease


def compare_versions(left, right):
    left_core = left[:3]
    right_core = right[:3]
    if left_core != right_core:
        return (left_core > right_core) - (left_core < right_core)
    if left[3] is None:
        return 0 if right[3] is None else 1
    if right[3] is None:
        return -1
    left_ids = left[3].split(".")
    right_ids = right[3].split(".")
    for left_id, right_id in zip(left_ids, right_ids):
        if left_id == right_id:
            continue
        left_numeric = left_id.isdigit()
        right_numeric = right_id.isdigit()
        if left_numeric and right_numeric:
            left_value, right_value = int(left_id), int(right_id)
            return (left_value > right_value) - (left_value < right_value)
        if left_numeric != right_numeric:
            return -1 if left_numeric else 1
        return (left_id > right_id) - (left_id < right_id)
    return (len(left_ids) > len(right_ids)) - (len(left_ids) < len(right_ids))


def satisfies(version, version_range):
    """Handle exact, caret, tilde, comparator and OR ranges used by npm manifests."""
    actual = parse_version(version)
    for alternative in version_range.split("||"):
        tokens = re.findall(r"(?:\^|~|>=|<=|>|<|=)?\s*v?\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?", alternative)
        if not tokens:
            if alternative.strip() in ("*", "x", "X"):
                return True
            continue
        if len(tokens) != len(re.sub(r"\s+", " ", alternative.strip()).split()) and " " not in alternative.strip():
            continue
        checks = []
        for token in tokens:
            match = re.fullmatch(r"(\^|~|>=|<=|>|<|=)?\s*(v?\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?)", token)
            if not match:
                checks = []
                break
            operator, raw = match.groups()
            bound = parse_version(raw)
            compared = compare_versions(actual, bound)
            if operator in (None, "="):
                ok = compared == 0
            elif operator == ">=":
                ok = compared >= 0
            elif operator == ">":
                ok = compared > 0
            elif operator == "<=":
                ok = compared <= 0
            elif operator == "<":
                ok = compared < 0
            elif operator == "~":
                ok = compared >= 0 and actual[:2] == bound[:2]
            else:  # ^ follows npm's zero-major compatibility rules.
                if bound[0] > 0:
                    upper = (bound[0] + 1, 0, 0, None)
                elif bound[1] > 0:
                    upper = (0, bound[1] + 1, 0, None)
                else:
                    upper = (0, 0, bound[2] + 1, None)
                ok = compared >= 0 and compare_versions(actual, upper) < 0
            checks.append(ok)
        if checks and all(checks):
            return True
    return False


def package_manifest_from_tar(path):
    try:
        with tarfile.open(path, "r:gz") as archive:
            member = archive.getmember("package/package.json")
            stream = archive.extractfile(member)
            if stream is None:
                fail(f"missing package/package.json in {path.name}")
            return json.load(stream), set(archive.getnames())
    except (OSError, tarfile.TarError, KeyError, json.JSONDecodeError) as exc:
        fail(f"cannot inspect {path.name}: {exc}")


def read_package_manifest(app_tree, package_name):
    path = Path(app_tree) / "dsh/node_modules" / Path(*package_name.split("/")) / "package.json"
    return read_json(path)


def verify_node_archive(path, version, arch):
    try:
        with tarfile.open(path, "r:xz") as archive:
            node_members = [
                member for member in archive.getmembers()
                if re.fullmatch(rf"node-v[^/]+-linux-{re.escape(arch)}/bin/node", member.name)
            ]
            if len(node_members) != 1 or not node_members[0].isfile():
                fail(f"Node archive must contain one Linux {arch} bin/node: {path.name}")
            with tempfile.TemporaryDirectory(prefix="dsh-node-check-") as temp:
                root = Path(temp)
                try:
                    archive.extractall(root, filter="data")
                except TypeError:
                    fail("safe Node archive inspection requires Python 3.12 or newer")
                node = root / node_members[0].name
                node.chmod(node.stat().st_mode | 0o111)
                try:
                    result = subprocess.run(
                        [str(node), "--version"], text=True, capture_output=True,
                        timeout=15, check=False,
                    )
                except (OSError, subprocess.TimeoutExpired) as exc:
                    fail(f"cannot run Node archive {path.name}: {exc}")
                if result.returncode != 0:
                    fail(f"Node archive failed --version ({result.returncode}): {result.stderr.strip()}")
                actual = result.stdout.strip().removeprefix("v")
                if actual != version:
                    fail(f"Node version mismatch: expected {version}, found {actual or 'unknown'}")
    except (OSError, tarfile.TarError) as exc:
        fail(f"cannot inspect Node archive {path.name}: {exc}")


def verify_native_cache(resources, app_tree, cache_dir, arch):
    release, _, _ = release_info(resources)
    cache = Path(cache_dir)
    app_tree = Path(app_tree)
    electron_path = cache / f"electron-{release['electron']}-linux-{arch}.zip"
    try:
        with zipfile.ZipFile(electron_path) as archive:
            electron_version = archive.read("version").decode("utf-8").strip().removeprefix("v")
    except (OSError, KeyError, UnicodeDecodeError, zipfile.BadZipFile) as exc:
        fail(f"cannot verify Electron cache {electron_path.name}: {exc}")
    if electron_version != release["electron"]:
        fail(f"Electron version mismatch: expected {release['electron']}, found {electron_version}")

    node_path = cache / f"node-v{release['node']}-linux-{arch}.tar.xz"
    if not node_path.is_file():
        fail(f"missing Node cache {node_path.name}")
    verify_node_archive(node_path, release["node"], arch)

    native_dir = cache / f"linux-{arch}"
    for filename_pattern, requester, dependency_pattern in NATIVE_PACKAGES:
        filename = filename_pattern.format(arch=arch)
        archive_path = native_dir / filename
        if not archive_path.is_file():
            fail(f"missing native cache {filename}")
        requester_name = requester.format(arch=arch)
        app_manifest = read_package_manifest(app_tree, requester_name)
        if dependency_pattern is None:
            expected_name = requester_name
            expected_range = app_manifest.get("version")
        else:
            expected_name = dependency_pattern.format(arch=arch)
            expected_range = (app_manifest.get("optionalDependencies") or {}).get(expected_name)
        if not expected_range:
            fail(f"{requester_name} package.json does not declare {expected_name}")
        cached_manifest, archive_members = package_manifest_from_tar(archive_path)
        if cached_manifest.get("name") != expected_name:
            fail(f"{filename}: expected package {expected_name}, found {cached_manifest.get('name')}")
        cached_version = cached_manifest.get("version", "")
        if not satisfies(cached_version, str(expected_range)):
            fail(f"{filename}: expected {expected_name} {expected_range}, found {cached_version}")
        if requester == "node-pty":
            prebuild = f"package/prebuilds/linux-{arch}/pty.node"
            if prebuild not in archive_members:
                fail(f"node-pty missing linux-{arch} prebuild in {filename}")

    print(f"cache verified: Electron {release['electron']}, Node {release['node']}, Linux {arch}")


def copy_node_archive(archive_path, destination, version, arch):
    expected_root = f"node-v{version}-linux-{arch}"
    with tempfile.TemporaryDirectory(prefix="dsh-node-prepare-") as temp:
        root = Path(temp)
        try:
            with tarfile.open(archive_path, "r:xz") as archive:
                archive.extractall(root, filter="data")
        except (OSError, tarfile.TarError) as exc:
            fail(f"cannot extract Node archive {archive_path}: {exc}")
        source = root / expected_root
        if not (source / "bin/node").is_file():
            fail(f"Node archive missing {expected_root}/bin/node")
        destination = Path(destination)
        shutil.rmtree(destination, ignore_errors=True)
        destination.mkdir(parents=True, exist_ok=True)
        for name in ("bin", "lib", "include", "share", "LICENSE"):
            item = source / name
            if item.exists() or item.is_symlink():
                target = destination / name
                if item.is_dir() and not item.is_symlink():
                    shutil.copytree(item, target, symlinks=True)
                else:
                    shutil.copy2(item, target, follow_symlinks=False)


def pypdf_source(official_primary, runtime):
    version = (runtime.get("pythonPackages") or {}).get("pypdf")
    if not version:
        fail("official runtime.json does not declare pythonPackages.pypdf")
    python_version = str(runtime["python"])
    python_minor = ".".join(python_version.split(".")[:2])
    site = Path(official_primary) / "dependencies/python/lib" / f"python{python_minor}" / "site-packages"
    package = site / "pypdf"
    dist = site / f"pypdf-{version}.dist-info"
    metadata = dist / "METADATA"
    if not package.is_dir() or not metadata.is_file():
        fail(f"official pypdf {version} package files missing under {site}")
    declared = None
    for line in metadata.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.lower().startswith("version:"):
            declared = line.split(":", 1)[1].strip()
            break
    if declared != version:
        fail(f"official pypdf version mismatch: runtime.json says {version}, METADATA says {declared or 'missing'}")
    return version, package, dist


def prepare_runtime(official_primary, linux_primary, target, node_archive, app_version, arch):
    official_primary = Path(official_primary)
    linux_primary = Path(linux_primary)
    target = Path(target)
    official_runtime_path = official_primary / "runtime.json"
    linux_runtime_path = linux_primary / "runtime.json"
    official_runtime = read_json(official_runtime_path)
    linux_runtime = read_json(linux_runtime_path)
    python_version = official_runtime.get("python")
    if linux_runtime.get("python") != python_version:
        fail(f"python version mismatch: expected {python_version}, found {linux_runtime.get('python')}")
    pnpm_version = official_runtime.get("pnpm")
    if linux_runtime.get("pnpm") != pnpm_version:
        fail(f"pnpm version mismatch: expected {pnpm_version}, found {linux_runtime.get('pnpm')}")
    if official_runtime.get("desktopVersion") != app_version:
        fail(f"desktop version mismatch: expected {official_runtime.get('desktopVersion')}, found {app_version}")
    node_version = official_runtime.get("node")
    if not node_version:
        fail("official runtime.json does not declare Node version")
    pypdf_version, pypdf_package, pypdf_dist = pypdf_source(official_primary, official_runtime)

    temp_target = target.with_name(target.name + ".tmp")
    shutil.rmtree(temp_target, ignore_errors=True)
    try:
        shutil.copytree(linux_primary, temp_target, symlinks=True)
        copy_node_archive(node_archive, temp_target / "dependencies/node", node_version, arch)
        python_minor = ".".join(str(python_version).split(".")[:2])
        site = temp_target / "dependencies/python/lib" / f"python{python_minor}" / "site-packages"
        site.mkdir(parents=True, exist_ok=True)
        shutil.rmtree(site / "pypdf", ignore_errors=True)
        for old in site.glob("pypdf-*.dist-info"):
            shutil.rmtree(old)
        shutil.copytree(pypdf_package, site / "pypdf", symlinks=True)
        shutil.copytree(pypdf_dist, site / f"pypdf-{pypdf_version}.dist-info", symlinks=True)
        runtime = read_json(temp_target / "runtime.json")
        runtime.update({
            "desktopVersion": app_version,
            "platform": "linux",
            "arch": "x64" if arch == "x64" else "arm64",
            "node": node_version,
        })
        runtime.setdefault("pythonPackages", {})["pypdf"] = pypdf_version
        (temp_target / "runtime.json").write_text(
            json.dumps(runtime, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        shutil.rmtree(target, ignore_errors=True)
        temp_target.rename(target)
    except Exception:
        shutil.rmtree(temp_target, ignore_errors=True)
        raise
    print(f"runtime prepared: Node {node_version}, pypdf {pypdf_version}, Linux {arch}")


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser("inspect-release")
    inspect.add_argument("--resources", required=True)
    verify = commands.add_parser("verify-cache")
    verify.add_argument("--resources", required=True)
    verify.add_argument("--app-tree", required=True)
    verify.add_argument("--cache-dir", required=True)
    verify.add_argument("--arch", required=True, choices=("x64", "arm64"))
    prepare = commands.add_parser("prepare-runtime")
    prepare.add_argument("--official-primary", required=True)
    prepare.add_argument("--linux-primary", required=True)
    prepare.add_argument("--target", required=True)
    prepare.add_argument("--node-archive", required=True)
    prepare.add_argument("--app-version", required=True)
    prepare.add_argument("--arch", required=True, choices=("x64", "arm64"))
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        if args.command == "inspect-release":
            inspect_release(args.resources)
        elif args.command == "verify-cache":
            verify_native_cache(args.resources, args.app_tree, args.cache_dir, args.arch)
        elif args.command == "prepare-runtime":
            prepare_runtime(args.official_primary, args.linux_primary, args.target,
                            args.node_archive, args.app_version, args.arch)
        else:
            fail(f"unknown command {args.command}")
        return 0
    except (ValueError, OSError) as exc:
        print(f"runtime-inputs: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
