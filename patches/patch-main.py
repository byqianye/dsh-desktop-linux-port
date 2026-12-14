#!/usr/bin/env python3
"""Apply Linux-adaptation patches to one extracted dsh-desktop app tree.

Usage: patch-main.py <path-to-resources/app/lib/main.js>

Patches (originally written against 0.2.0-rc.2; verified against 0.2.1-rc.5
and 0.2.2-rc.1):
  1. platform allowlist: accept linux (was win32/darwin only -> threw on Linux)
  2. x-client-platform: report desktop-linux instead of falling through to mac
  3. DesktopPlatformView platform argument: pass linux through
  4. resources root: allow DSH_DESKTOP_RESOURCES_DIR override (system Electron)
  5. packaged detection: allow DSH_DESKTOP_FORCE_PACKAGED=1
  6. tray: create on Linux too, and use a PNG icon there
  7. window close: quit (not hide) when no tray can bring the app back
  8. command manager: keep the CLI installer on the overridden resources root
  9. tray restart entry: `app.relaunch()` beside the quit entry, so a config or
     plugin change no longer needs quit-then-open by hand
"""
import os
import sys

# 9) tray restart entry -------------------------------------------------------
# 为什么放在补丁里而不是插件里：托盘菜单由 Electron 主进程的 `DesktopTray` 构造，
# 插件（profile 层）够不到它；唯一能改的是 main.js 本体。会话内重启按钮的插件
# (@czy1326/dsh-restart-button) 自带一份 patch-asar 脚本做同一件事，但它只认
# 0.2.1-rc.2/rc.3 的 main.js 指纹，且要按字节长度原地改写 asar —— 每升一次上游
# 就得重做一次，失败还是静默的。这里走构建期补丁：锚点漂移会被
# upgrade-dsh.sh 的 5b 核验抓到，不会静默丢失。
TRAY_MARKER = 'dsh-tray-restart'
TRAY_MENU_OLD = (
    '\t\t\t{ type: "separator" },\n'
    '\t\t\t{\n'
    '\t\t\t\tlabel: messages.quitApplication,\n'
    '\t\t\t\tclick: () => {\n'
    '\t\t\t\t\tthis.options.quit();\n'
    '\t\t\t\t}\n'
    '\t\t\t}\n'
    '\t\t]));'
)
TRAY_MENU_NEW = (
    '\t\t\t{ type: "separator" },\n'
    '\t\t\t// dsh-tray-restart: quit-and-open becomes one click. No quit\n'
    '\t\t\t// confirmation here: the user already said they want it back.\n'
    '\t\t\t{\n'
    '\t\t\t\tlabel: `${messages.restartApplication} ${messages.aboutProduct}`,\n'
    '\t\t\t\tclick: () => {\n'
    '\t\t\t\t\tthis.options.restart();\n'
    '\t\t\t\t}\n'
    '\t\t\t},\n'
    '\t\t\t{\n'
    '\t\t\t\tlabel: messages.quitApplication,\n'
    '\t\t\t\tclick: () => {\n'
    '\t\t\t\t\tthis.options.quit();\n'
    '\t\t\t\t}\n'
    '\t\t\t}\n'
    '\t\t]));'
)
TRAY_OPTIONS_OLD = (
    '\t\t\tquit: () => {\n'
    '\t\t\t\tapp.quit();\n'
    '\t\t\t}\n'
    '\t\t});'
)
TRAY_OPTIONS_NEW = (
    '\t\t\tquit: () => {\n'
    '\t\t\t\tapp.quit();\n'
    '\t\t\t},\n'
    '\t\t\t// dsh-tray-restart: the same relaunch route upstream uses for\n'
    '\t\t\t// crash recovery, so the drain in finishQuit still runs and a\n'
    '\t\t\t// running task is not cut off mid-write.\n'
    '\t\t\trestart: () => {\n'
    '\t\t\t\tif (quitting) return;\n'
    '\t\t\t\tapp.relaunch();\n'
    '\t\t\t\tquitWithoutConfirmation();\n'
    '\t\t\t}\n'
    '\t\t});'
)


def _apply_legacy_tray_restart(src):
    """Add the restart entry to the tray menu.

    Returns (text, status): 'applied', 'present' (already patched, so a re-run
    against an install tree is a no-op), or 'missing: <diagnosis>'.
    """
    if TRAY_MARKER in src:
        return src, 'present'
    menu_hits = src.count(TRAY_MENU_OLD)
    options_hits = src.count(TRAY_OPTIONS_OLD)
    if menu_hits != 1 or options_hits != 1:
        return src, 'missing: 托盘锚点命中 %d 处菜单 / %d 处构造参数（各需 1 处）' % (menu_hits, options_hits)
    return src.replace(TRAY_MENU_OLD, TRAY_MENU_NEW).replace(TRAY_OPTIONS_OLD, TRAY_OPTIONS_NEW), 'applied'



def apply_no_tray_close(src):
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location('quit_lifecycle', Path(__file__).with_name('patch-quit-lifecycle.py'))
    lifecycle = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lifecycle)
    old, new = lifecycle.OLD_CLOSE, lifecycle.NEW_CLOSE
    if src.count(new) == 1:
        return src, 'present'
    if src.count(old) != 1:
        return src, 'missing: no-tray close anchor drift'
    return src.replace(old, new), 'applied'


def apply_tray_restart(src):
    import importlib.util
    from pathlib import Path
    patched, status = _apply_legacy_tray_restart(src)
    if status.startswith('missing'):
        return src, status
    spec = importlib.util.spec_from_file_location('quit_lifecycle', Path(__file__).with_name('patch-quit-lifecycle.py'))
    lifecycle = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lifecycle)
    try:
        patched, lifecycle_status = lifecycle.transform(patched)
    except ValueError as error:
        return src, 'missing: ' + str(error)
    return patched, 'present' if patched == src else 'applied'


def apply_linux_platform_support(src):
    """Add Linux to older payloads; accept only explicit upstream Linux support."""
    done = []
    missing = []

    old_policy = 'if (!["win32", "darwin"].includes(process.platform)'
    new_policy = 'if (!["win32", "darwin", "linux"].includes(process.platform)'
    policy_hits = src.count(old_policy)
    if policy_hits == 1:
        src = src.replace(old_policy, new_policy, 1)
        done.append('平台准入：允许 linux')
    elif policy_hits > 1:
        missing.append(f'平台准入：允许 linux (legacy anchor found {policy_hits} times)')
    elif 'process.platform !== "win32" && process.platform !== "darwin" && process.platform !== "linux"' in src and 'desktop policy: unsupported platform' in src:
        done.append('平台准入：允许 linux（上游已支持）')
    elif new_policy in src:
        done.append('平台准入：允许 linux（上游已支持）')
    else:
        missing.append('平台准入：未找到可验证的 Linux allowlist')

    old_header = 'return { "x-client-platform": platform === "win32" ? "desktop-win" : "desktop-mac" };'
    new_header = 'return { "x-client-platform": platform === "win32" ? "desktop-win" : platform === "linux" ? "desktop-linux" : "desktop-mac" };'
    header_hits = src.count(old_header)
    if header_hits == 1:
        src = src.replace(old_header, new_header, 1)
        done.append('平台上报：desktop-linux')
    elif header_hits > 1:
        missing.append(f'平台上报：desktop-linux (legacy anchor found {header_hits} times)')
    else:
        start = src.find('function desktopClientHeaders(platform) {')
        end = src.find('\n}', start) if start >= 0 else -1
        block = src[start:end + 2] if start >= 0 and end >= 0 else ''
        has_linux_header = ('linux: "desktop-linux"' in block or
                            'platform === "linux" ? "desktop-linux"' in block)
        if has_linux_header:
            done.append('平台上报：desktop-linux（上游已支持）')
        else:
            missing.append('平台上报：未找到可验证的 desktop-linux header')

    pv_call_start = src.find('new DesktopPlatformView(')
    pv_call_end = src.find(');', pv_call_start) if pv_call_start >= 0 else -1
    pv_call = src[pv_call_start:pv_call_end + 2] if pv_call_start >= 0 and pv_call_end >= 0 else ''
    pv_old = 'process.platform === "win32" ? "win32" : "darwin"'
    pv_new = 'process.platform === "win32" ? "win32" : process.platform === "linux" ? "linux" : "darwin"'
    pv_current = 'process.platform === "win32" || process.platform === "linux" ? process.platform : "darwin"'
    if pv_call.count(pv_old) == 1:
        pv_call = pv_call.replace(pv_old, pv_new, 1)
        src = src[:pv_call_start] + pv_call + src[pv_call_end + 2:]
        done.append('PlatformView 平台参数透传')
    elif pv_current in pv_call:
        done.append('PlatformView 平台参数透传（上游已支持）')
    else:
        missing.append('PlatformView 平台参数透传（未找到可验证的 Linux 参数）')

    return src, done, missing


def main() -> int:
    # --tray-restart-only 只打第 9 项，给已装好的树补一条托盘项时用：其余 8 项
    # 在安装树上早就打过了，整套重跑会因为锚点已被改写而报一堆假"未应用"。
    tray_only = '--tray-restart-only' in sys.argv[1:]
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if not args:
        print('usage: patch-main.py <path-to-resources/app/lib/main.js> [--tray-restart-only]', file=sys.stderr)
        return 2
    path = args[0]
    if not os.path.isfile(path):
        print(f'error: 文件不存在：{path}', file=sys.stderr)
        return 2
    if tray_only:
        src = open(path, encoding='utf8').read()
        next_src, tray_status = apply_tray_restart(src)
        if next_src != src:
            open(path, 'w', encoding='utf8').write(next_src)
        print(f'== {path}')
        if tray_status.startswith('missing'):
            print(f'  ✗ 未应用：托盘重启项 {tray_status[len("missing: "):]}')
            return 1
        print(f'  ✓ 托盘重启项（重启 / Relaunch）{"（已存在，跳过）" if tray_status == "present" else ""}')
        print(f'  字节 {len(src)} -> {len(next_src)}')
        return 0
    src = open(path, encoding='utf8').read()
    orig = src
    done = []
    missing = []

    def sub(old, new, label, count=1):
        nonlocal src
        if src.count(old) != count:
            missing.append(f'{label} (found {src.count(old)}, expected {count})')
            return
        src = src.replace(old, new)
        done.append(label)

    def sub_optional(old, new, label):
        """Rewrite an anchor that exists in only some releases.

        Paths move between versions (pnpm did in 0.2.1), so exactly one variant
        matches. Absence is not an error; a match must still be applied.
        """
        nonlocal src
        n = src.count(old)
        if n == 0:
            return False
        if n > 1:
            missing.append(f'{label} (found {n}, expected 1)')
            return False
        src = src.replace(old, new)
        done.append(label)
        return True

    # 1-3) platform support ---------------------------------------------------
    src, platform_done, platform_missing = apply_linux_platform_support(src)
    done.extend(platform_done)
    missing.extend(platform_missing)

    # 4) + 5) helpers --------------------------------------------------------
    anchor = None
    for candidate in (
        'function runtimeResources() {\n\tconst development = !app.isPackaged;',
        'function desktopResourcesRoot',
    ):
        if candidate in src:
            anchor = candidate
            break
    if anchor is None:
        missing.append('资源根/打包态 helper 插入点')
    else:
        helpers = (
            '/** Package-state override so a system-wide Electron build is not treated as development. */\n'
            'function desktopIsPackaged() {\n'
            '\treturn app.isPackaged || process.env.DSH_DESKTOP_FORCE_PACKAGED === "1";\n'
            '}\n'
            '/** Resources root override for builds launched by a distribution Electron. */\n'
            'function desktopResourcesRoot() {\n'
            '\tconst override = process.env.DSH_DESKTOP_RESOURCES_DIR;\n'
            '\treturn override === void 0 || override === "" ? process.resourcesPath : override;\n'
            '}\n'
        )
        if anchor.startswith('function runtimeResources'):
            src = src.replace(anchor, helpers + anchor, 1)
            done.append('注入 helper：desktopResourcesRoot / desktopIsPackaged')
        else:
            missing.append('helper 已存在但布局陌生，跳过')

    # 4b) route resourcesPath users through the override ---------------------
    for old, new, label in (
        ('existsSync(join(process.resourcesPath, "app-update.yml"))',
         'existsSync(join(desktopResourcesRoot(), "app-update.yml"))',
         '更新器探测改走 resources 根'),
        ('join(process.resourcesPath, "runtime", "bin")',
         'join(desktopResourcesRoot(), "runtime", "bin")',
         'nodeBin 路径改走 resources 根'),
        ('join(process.resourcesPath, "runtime", "primary-runtime")',
         'join(desktopResourcesRoot(), "runtime", "primary-runtime")',
         'primaryRuntime 路径改走 resources 根'),
        ('join(process.resourcesPath, "icon.png")',
         'join(desktopResourcesRoot(), "icon.png")',
         '应用图标路径改走 resources 根'),
        ('resources: process.resourcesPath,',
         'resources: desktopResourcesRoot(),',
         'CLI 命令管理器 resources 改走 resources 根'),
    ):
        sub(old, new, label)

    # pnpm moved in 0.2.1: it used to live at runtime/pnpm and is now nested
    # under runtime/primary-runtime/dependencies/pnpm. Rewrite whichever layout
    # this bundle ships; the other variant simply will not match.
    if not sub_optional(
        'join(process.resourcesPath, "runtime", "primary-runtime", "dependencies", "pnpm", "bin", "pnpm.mjs")',
        'join(desktopResourcesRoot(), "runtime", "primary-runtime", "dependencies", "pnpm", "bin", "pnpm.mjs")',
        'pnpm 路径改走 resources 根（0.2.1 布局）',
    ):
        sub_optional(
            'join(process.resourcesPath, "runtime", "pnpm", "bin", "pnpm.mjs")',
            'join(desktopResourcesRoot(), "runtime", "pnpm", "bin", "pnpm.mjs")',
            'pnpm 路径改走 resources 根（0.2.0 布局）',
        )

    # 5b) packaged-state users ----------------------------------------------
    occurrences = src.count('app.isPackaged')
    if occurrences:
        src = src.replace('app.isPackaged', 'desktopIsPackaged()')
        # restore inside the helper itself
        src = src.replace(
            'return desktopIsPackaged() || process.env.DSH_DESKTOP_FORCE_PACKAGED === "1";',
            'return app.isPackaged || process.env.DSH_DESKTOP_FORCE_PACKAGED === "1";',
        )
        done.append(f'打包态判定改走 desktopIsPackaged()（{occurrences} 处）')
    else:
        missing.append('app.isPackaged 未找到')

    # 6) tray icon + creation ------------------------------------------------
    # Tray icon on Linux.
    #
    # The upstream path points at files that do not exist in the Linux payload:
    #   - the packaged branch reads `tray.ico` from the resources root, and the
    #     upstream dmg ships no such file (it has `icon.png` / `icon.icns` only);
    #   - `nativeImage.createFromPath()` on a missing file yields an EMPTY image
    #     (0x0) instead of throwing, so `new Tray(...)` succeeds and the tray
    #     exists but renders nothing — the icon silently disappears.
    # The Linux build therefore ships a real 32x32 PNG as `tray.png` beside the
    # application tree and resolves it with a fallback chain, so a missing file
    # degrades to the application icon instead of an invisible tray.
    sub(
        'const trayIconPath = development ? join(app.getAppPath(), "resources", "tray-windows.ico") : join(process.resourcesPath, "tray.ico");',
        'const trayIconPath = process.platform === "linux" ? '
        '[join(desktopResourcesRoot(), "tray.png"), join(desktopResourcesRoot(), "icon.png"), '
        'join(app.getAppPath(), "resources", "tray.png"), join(app.getAppPath(), "resources", "icon.png")].find((p) => existsSync(p)) '
        '?? join(desktopResourcesRoot(), "tray.png") '
        ': development ? join(app.getAppPath(), "resources", "tray-windows.ico") : join(desktopResourcesRoot(), "tray.ico");',
        '托盘图标：Linux 使用真实存在的 PNG（带回退链）',
    )
    sub(
        'if (process.platform === "win32") try {\n\t\ttray = new DesktopTray({',
        'if (process.platform === "win32" || process.platform === "linux") try {\n\t\ttray = new DesktopTray({',
        '托盘创建：放行 Linux',
    )

    # 7) close-to-tray fallback ---------------------------------------------
    sub(
        '\t\t\tif (backgroundNotice === void 0) hide();\n\t\t\telse backgroundNotice.close(hide);',
        '\t\t\t// 没有托盘可召回时不能隐藏窗口，否则应用会成为不可见的孤岛。\n'
        '\t\t\tif (tray === void 0) {\n'
        '\t\t\t\tquitting = true;\n'
        '\t\t\t\tapp.quit();\n'
        '\t\t\t\treturn;\n'
        '\t\t\t}\n'
        '\t\t\tif (backgroundNotice === void 0) hide();\n'
        '\t\t\telse backgroundNotice.close(hide);',
        '关窗：无托盘时退出而非隐藏',
    )

    # 9) tray restart entry --------------------------------------------------
    status_src, tray_status = apply_tray_restart(src)
    src = status_src
    if tray_status.startswith('missing'):
        missing.append('托盘重启项 ' + tray_status[len('missing: '):])
    else:
        done.append('托盘重启项（重启 / Relaunch）' + ('（已存在，跳过）' if tray_status == 'present' else ''))

    if src != orig and not missing:
        open(path, 'w', encoding='utf8').write(src)

    print(f'== {path}')
    for item in done:
        print(f'  ✓ {item}')
    for item in missing:
        print(f'  ✗ 未应用：{item}')
    print(f'  字节 {len(orig)} -> {len(src)}')
    return 1 if missing else 0


if __name__ == '__main__':
    raise SystemExit(main())
