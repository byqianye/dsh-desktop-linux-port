# DeepSeek Harness for Linux — Porting Toolkit

[简体中文](README.zh.md) · [Validation record](docs/VALIDATION.md) · [Upgrade workflow](docs/UPGRADE-FLOW.md) · [Changelog](docs/CHANGELOG.md)

> **Unofficial community port.** DeepSeek does not provide or support this Linux build. This repository adapts the official macOS desktop payload for Linux; it is not affiliated with DeepSeek. Product code, names, and marks remain the property of their respective owners.

## Project status

| Item | Current record |
|---|---|
| Latest locally verified upstream app | `0.3.0-rc.3` |
| Latest complete Linux validation | December 16, 2026 (Asia/Shanghai) |
| Latest official DMG check | December 18, 2026; remote is `0.3.0-rc.4`, local installation remains `0.3.0-rc.3` |
| Maintained fork branch | `main` |
| Source payload | Official macOS arm64 DMG |
| Payload runtimes | Electron `44.11.5`, Node.js `24.22.3`, Python `3.12.14`, pnpm `11.28.5` |
| Verified target | Linux x86_64, including isolated startup and installation/current switch |
| Automated upgrade architecture | x86_64 only |
| Current-version release packages | No `0.3.0-rc.3` AppImage/deb/rpm/Arch package was produced in the recorded validation |
| aarch64 | Build/package scripts have an architecture path, but the current app version is **not validated** on aarch64 |

The latest complete Linux validation used the `0.3.0-rc.3` DMG, passed 94 Python regression tests, checked a 34,636-entry Linux resource manifest, and returned HTTP 200 in both build-tree and installed-tree isolated startup checks. On December 18, 2026, `./upgrade-dsh.sh --check` reported upstream `0.3.0-rc.4`, local `0.3.0-rc.3`, and a toolchain consistent with `origin/main`; this was a version check only and did not build or install rc.4. These checks do not validate the desktop UI, a real account, model requests, user plugins, or long-running stability. See the [full, dated validation record](docs/VALIDATION.md); older artifact tables may describe previous releases only.

## What this repository does

The upstream desktop application is distributed for macOS and Windows. The Linux porting pipeline starts from the official macOS arm64 DMG and prepares a Linux application tree by:

- replacing platform-specific native modules and runtime payloads with Linux builds;
- adapting Linux platform checks, window chrome, tray behavior, launch paths, and version labels;
- keeping image processing in an isolated Sharp worker and adding a bounded netlink retry guard;
- applying version-sensitive desktop fixes through checked patches, then trimming and validating the result;
- optionally packaging a prepared tree into AppImage, bundled deb, rpm, and Arch packages.

The upgrade entry point also supports an isolated build-only mode, runtime/input compatibility checks, a sanitized startup smoke test, manifest verification, and atomic switching of the `current` symlink while retaining prior installation directories. It is designed for a Linux x86_64 installation that already has a compatible DSH runtime; it is **not** a from-zero installer.

## Upgrade an existing x86_64 installation

### Prerequisites

- A working Linux x86_64 DSH installation under `~/Applications/DSH Desktop/current`, including `resources/runtime/primary-runtime`.
- Bash, Python 3.12 or newer, Node.js, Git, `curl`, `7z`, `unzip`, and the standard Linux build/runtime utilities used by the scripts.
- Version-matched Linux runtime archives and native-module caches under `dl/` (see [input checks](docs/UPGRADE-FLOW.md) and `scripts/runtime-inputs.py`). The upgrade script validates these inputs and stops on mismatches; it does not bootstrap a fresh installation.
- Network access when downloading the rolling official DMG or missing inputs.

### Prepare and run

First obtain a checkout from a source you trust and review the scripts before executing them. The following clone command retrieves source only; it does not verify that the code is safe to run:

```bash
git clone https://github.com/byqianye/dsh-desktop-linux-port.git
cd dsh-desktop-linux-port
git switch main
```

The pipeline commands below are **not read-only**. Even with `--build-only`, the build executes repository scripts, consumes a DMG, writes build/cache data, and may download missing runtime inputs. Supply a local DMG path and use a disposable, reviewed checkout when preparing a build:

```bash
DMG=/absolute/path/to/dsh-latest-macos-arm64.dmg
./upgrade-dsh.sh --rebuild --build-only --dmg "$DMG"
```

This mode stops before launching the app, installing it, or switching `current`; it is not a sandbox. A full upgrade is a separate operation that installs the result and atomically switches `current`; do not run it unless that installation change is intended. The `--check` mode contacts the upstream release endpoint and may fetch the configured Git remote. Omitting `--dmg <path>` allows the script to fetch the rolling official DMG. Use `--rebuild` when the app version is unchanged but the payload or porting toolchain needs rebuilding.

A successful full upgrade retains old version directories and prints a rollback target. `--keep` installs the verified tree but does not switch `current`.

**Workspace behavior:** the script may recreate `work/dmg/` while inspecting a DMG and recreates `out-<version>/` when it rebuilds that version. Keep personal files out of those generated directories. Review the [upgrade and rollback guide](docs/UPGRADE-FLOW.md) before running against a machine whose installation you need to preserve.

Common exit codes: `0` completed, `1` failed, `2` no update needed. A failed patch anchor, input check, runtime manifest, or smoke test is a stop condition; adapt and retest the patch rather than bypassing the gate.

## Rebuild and package

`upgrade-dsh.sh` is the tested x86_64 upgrade path. For a lower-level build, `scripts/assemble-tree.sh` assembles an `out-x64/` or `out-arm64/` tree from prepared payloads and caches. `build-packages.sh <x64|arm64>` packages a prepared tree into the supported distribution formats; packaging a tree is not evidence that the resulting packages work on that architecture or release.

```bash
# Run tests and syntax checks first.
python3 -m unittest discover -s tests -p 'test_*.py' -v
bash -n upgrade-dsh.sh build-packages.sh scripts/apply-patches.sh \
  scripts/apply-desktop-repairs.sh trim-app-tree.sh

# Optional: build packages from an already prepared tree (requires packaging tools).
./build-packages.sh x64
```

The current `0.3.0-rc.3` validation did not produce release packages. Do not treat `docs/ARTIFACTS.md` or `docs/README-安装说明.md` as current `0.3.0-rc.3` download/install instructions: their package tables are historical. See [rebuild inputs and procedure](docs/AGENT_PROMPT_REBUILD.md) before attempting a from-scratch or multi-architecture build.

## Repository map

| Path | Purpose |
|---|---|
| `upgrade-dsh.sh` | Existing-install x86_64 upgrade, build-only, smoke, install, and current-symlink switch |
| `scripts/` | Payload inspection, runtime-input checks, assembly, smoke test, resource manifest, and netlink-guard installation |
| `patches/` | Checked Linux, window, tray, lifecycle, diagnostics, version-label, and upstream-version compatibility patches |
| `diagnostics-src/` | Bounded/sanitized diagnostic helper included in the adapted application |
| `image-worker-src/`, `install-image-worker.sh` | Isolated Sharp worker and its verification tooling |
| `netlink-guard/` | Native backoff guard for repeated Chromium netlink receive failures |
| `build-packages.sh` | AppImage, bundled deb, rpm, and Arch package creation from a prepared tree |
| `tests/` | Python regression tests plus image-worker and netlink-specific checks |
| `docs/VALIDATION.md` | Dated verification evidence and explicit unverified areas |
| `docs/UPGRADE-FLOW.md` | Upgrade, input reuse, failure handling, and rollback procedure |
| `docs/AGENT_PROMPT_REBUILD.md` | Detailed rebuild inputs and procedure; verify it against the current scripts before use |
| `docs/CHANGELOG.md` | Port and maintenance history |

## Safety and scope

- Upstream bundle structure and patch anchors can change. Patches intentionally fail closed when their expected structure is absent or ambiguous.
- The smoke test uses isolated HOME/DSH_HOME/user-data paths; it does not exercise the user's real account, profile, plugins, or model traffic.
- The upgrade modifies the user's installation only after validation; it retains old version directories and changes `current` atomically. The documented checks do not replace a backup or manual GUI acceptance.
- Do not publish official DMGs, private runtime caches, user data, or credentials with this repository. The project does not include proprietary upstream payloads or current release binaries.
- No standalone repository license is declared here. Review upstream and third-party license terms before redistribution; this port does not grant rights to proprietary application assets.

## Contributing

Keep changes narrowly scoped to the port, document upstream-sensitive assumptions, add or update regression tests for patch/build behavior, and record what was actually verified. Never report a package, architecture, GUI flow, or release as validated solely because it builds.
