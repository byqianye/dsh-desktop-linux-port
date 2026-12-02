import importlib.util
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('patch_main', ROOT / 'patches/patch-main.py')
main_patch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(main_patch)


def upstream_main():
    """取一份未打托盘补丁的 main.js 原文。

    优先用构建树（out-*/resources/app/lib/main.js），它已经打过 1-8 项补丁，
    正是本补丁将来要落到的形态；构建树不在时退回安装树。
    """
    import os
    explicit = os.environ.get('DSH_TEST_MAIN')
    candidates = [Path(explicit)] if explicit else sorted(ROOT.glob('out-*/resources/app/lib/main.js'))
    if not candidates:
        candidates = [Path.home() / 'Applications/DSH Desktop/current/resources/app/lib/main.js']
    for path in candidates:
        if not path.is_file():
            continue
        text = path.read_text(encoding='utf8')
        lifecycle_spec = importlib.util.spec_from_file_location('lifecycle_fixture', ROOT / 'patches/patch-quit-lifecycle.py')
        lifecycle = importlib.util.module_from_spec(lifecycle_spec)
        lifecycle_spec.loader.exec_module(lifecycle)
        for old, new, _ in reversed(lifecycle.ANCHORS):
            text = text.replace(new, old)
        text = text.replace(
            '// dsh-tray-restart: uses the normal cancelable quit decision.',
            '// dsh-tray-restart: quit-and-open becomes one click. No quit\n\t\t\t// confirmation here: the user already said they want it back.',
        ).replace(
            '// dsh-tray-restart: defer relaunch until confirmation and cleanup.',
            '// dsh-tray-restart: the same relaunch route upstream uses for\n\t\t\t// crash recovery, so the drain in finishQuit still runs and a\n\t\t\t// running task is not cut off mid-write.',
        )
        if main_patch.TRAY_MARKER in text:
            # 已打过：还原成打之前的样子，保证用例仍然测的是"从无到有"
            text = text.replace(main_patch.TRAY_MENU_NEW, main_patch.TRAY_MENU_OLD)
            text = text.replace(main_patch.TRAY_OPTIONS_NEW, main_patch.TRAY_OPTIONS_OLD)
        return text
    raise SystemExit('找不到 main.js 样本')


class TrayRestartTests(unittest.TestCase):
    def setUp(self):
        self.src = upstream_main()

    def test_anchor_matches_exactly_once(self):
        self.assertEqual(self.src.count(main_patch.TRAY_MENU_OLD), 1)
        self.assertEqual(self.src.count(main_patch.TRAY_OPTIONS_OLD), 1)

    def test_no_tray_close_uses_the_normal_quit_gate(self):
        patched, status = main_patch.apply_no_tray_close(self.src)
        self.assertEqual(status, 'applied')
        start = patched.index('if (tray === void 0) {')
        end = patched.index('\n\t\t\t}', start)
        branch = patched[start:end]
        self.assertNotIn('quitting = true', branch)
        self.assertIn('app.quit()', branch)

    def test_inserts_restart_between_open_and_quit(self):
        patched, status = main_patch.apply_tray_restart(self.src)
        self.assertEqual(status, 'applied')
        self.assertIn(main_patch.TRAY_MARKER, patched)
        # 顺序：打开 → 分隔符 → 重启 → 退出
        open_at = patched.index('label: messages.openApplication')
        restart_at = patched.index(main_patch.TRAY_MARKER)
        quit_at = patched.index('label: messages.quitApplication')
        self.assertLess(open_at, restart_at)
        self.assertLess(restart_at, quit_at)
        self.assertIn('restartAfterQuit = true', patched)
        self.assertIn('if (relaunch) app.relaunch()', patched)
        self.assertGreater(len(patched), len(self.src))

    def test_idempotent(self):
        once, _ = main_patch.apply_tray_restart(self.src)
        twice, status = main_patch.apply_tray_restart(once)
        self.assertEqual(status, 'present')
        self.assertEqual(once, twice)

    def test_unknown_payload_is_not_written(self):
        payload = 'var DesktopTray = class { relabel() { return 1; } };'
        out, status = main_patch.apply_tray_restart(payload)
        self.assertEqual(out, payload)
        self.assertTrue(status.startswith('missing'), status)

    def test_full_run_reports_drift_instead_of_success(self):
        # 曾经 `tray_status == 'missing'` 与 `'missing: ...'` 比较恒假，
        # 于是锚点漂移时这一项被记进 done、整套补丁仍打印成功 —— 正是本仓库
        # 反复防的那类"检查没跑却报通过"。
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / 'main.js'
            target.write_text('var DesktopTray = class { relabel() { return 1; } };', encoding='utf8')
            r = subprocess.run([sys.executable, str(ROOT / 'patches/patch-main.py'), str(target)],
                               text=True, capture_output=True)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn('托盘重启项', r.stdout)
            self.assertNotIn('✓ 托盘重启项', r.stdout)

    def test_patched_output_parses(self):
        # main.js 是 ESM（顶部有 import），stdin 检查必须显式声明模块类型。
        patched, _ = main_patch.apply_tray_restart(self.src)
        r = subprocess.run(['node', '--input-type=module', '--check'],
                           input=patched, text=True, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_confirmation_and_cleanup_at_runtime(self):
        patched, status = main_patch.apply_tray_restart(self.src)
        self.assertEqual(status, 'applied')
        r = subprocess.run(['node', str(ROOT / 'tests/quit-lifecycle-runtime.cjs')],
                           input=json.dumps({'main': patched}), text=True, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_every_locale_carries_the_restart_label(self):
        # 菜单文案是 `${messages.restartApplication} ${messages.aboutProduct}`：
        # 上游若给某些语言删掉这个键，标签会变成 "undefined DeepSeek Harness"。
        # 用"与 quitApplication 出现次数相同"当判据——两者每个 locale 各一次。
        self.assertEqual(self.src.count('restartApplication:'),
                         self.src.count('quitApplication:'))

    def test_menu_behaviour_at_runtime(self):
        patched, _ = main_patch.apply_tray_restart(self.src)
        r = subprocess.run(
            ['node', str(ROOT / 'tests/tray-restart-runtime.cjs')],
            input=json.dumps({'main': patched}), text=True, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
