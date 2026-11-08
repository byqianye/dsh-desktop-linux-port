from pathlib import Path
import os
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'refresh-desktop-entry.sh'

DESKTOP = """[Desktop Entry]
Name=DeepSeek Harness
Name[zh_CN]=DeepSeek Harness 桌面客户端
Exec={launcher} %U
Terminal=false
Type=Application
Icon=dsh-desktop
StartupWMClass=deepseek-ai-dsh-desktop
Comment=官方 DeepSeek Harness {old} 的 Linux 重打包版
Categories=Development;
StartupNotify=true
"""

LAUNCHER = """#!/bin/sh
# DSH Desktop launcher (user-local install)
# {old}-official 起使用官方 deepseek-harness 可执行文件
APP_ROOT="$HOME/Applications/DSH Desktop/current"
exec "$APP_ROOT/deepseek-harness" "$@"
"""


class RefreshDesktopEntryTests(unittest.TestCase):
    """桌面项/启动器里那句版本号描述，必须能跟上 current。

    它不跟软链走：Exec 指 launcher，launcher 指 current/，升级后启动路径自动正确，
    但 Comment 里那句「官方 ... <版本> 的 Linux 重打包版」是死文本。不刷新的症状
    是任务栏/跳转列表一直自称旧版本，看起来像升级没成功。
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.apps = root / 'apps'
        prof = self.apps / 'current' / 'resources' / 'app' / 'dsh'
        prof.mkdir(parents=True)
        (prof / 'package.json').write_text('{"version": "0.2.2-rc.1"}', encoding='utf8')
        self.desktop = root / 'dsh-desktop.desktop'
        self.launcher = root / 'dsh-desktop'
        self.desktop.write_text(DESKTOP.format(launcher=self.launcher, old='0.2.1-rc.5'), encoding='utf8')
        self.launcher.write_text(LAUNCHER.format(old='0.2.1-rc.5'), encoding='utf8')

    def tearDown(self):
        self.tmp.cleanup()

    def run_script(self, *args):
        env = dict(os.environ)
        env.update({
            'DSH_APPS_DIR': str(self.apps),
            'DSH_DESKTOP_FILE': str(self.desktop),
            'DSH_LAUNCHER': str(self.launcher),
        })
        return subprocess.run(['bash', str(SCRIPT), *args], env=env,
                              text=True, capture_output=True)

    def test_check_reports_drift_without_writing(self):
        before = (self.desktop.read_text(encoding='utf8'), self.launcher.read_text(encoding='utf8'))
        r = self.run_script('--check')
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('DRIFT 桌面项 Comment', r.stdout)
        self.assertIn('DRIFT 启动器注释', r.stdout)
        self.assertEqual(before, (self.desktop.read_text(encoding='utf8'),
                                  self.launcher.read_text(encoding='utf8')))

    def test_refresh_takes_version_from_current(self):
        r = self.run_script()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        desktop = self.desktop.read_text(encoding='utf8')
        launcher = self.launcher.read_text(encoding='utf8')
        self.assertIn('Comment=官方 DeepSeek Harness 0.2.2-rc.1 的 Linux 重打包版', desktop)
        self.assertNotIn('0.2.1-rc.5', desktop)
        self.assertIn('# 0.2.2-rc.1-official 起使用官方', launcher)
        self.assertNotIn('0.2.1-rc.5', launcher)

    def test_other_keys_are_untouched(self):
        # Exec/Icon/分类属于用户环境，不是构建产物，刷新时一个字节都不能动。
        before = DESKTOP.format(launcher=self.launcher, old='0.2.1-rc.5').splitlines()
        self.run_script()
        after = self.desktop.read_text(encoding='utf8').splitlines()
        self.assertEqual(len(before), len(after))
        changed = [(a, b) for a, b in zip(before, after) if a != b]
        self.assertEqual(len(changed), 1, changed)
        self.assertTrue(changed[0][1].startswith('Comment='), changed)

    def test_idempotent_and_check_goes_green(self):
        self.run_script()
        once = self.desktop.read_text(encoding='utf8')
        r = self.run_script()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(once, self.desktop.read_text(encoding='utf8'))
        r = self.run_script('--check')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('结论：版本号与 0.2.2-rc.1 一致', r.stdout)

    def test_explicit_version_wins(self):
        r = self.run_script('9.9.9')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('Comment=官方 DeepSeek Harness 9.9.9 的 Linux 重打包版',
                      self.desktop.read_text(encoding='utf8'))

    def test_missing_target_fails_instead_of_passing_quietly(self):
        # 文件不存在是"没做成"，不是"无需做"——静默 exit 0 正是本仓库反复防的坑。
        self.launcher.unlink()
        r = self.run_script()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn('skip  启动器注释', r.stdout)

    def test_hostile_version_is_rejected(self):
        r = self.run_script('0.1|x')
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn('版本号含非预期字符', r.stderr)


if __name__ == '__main__':
    unittest.main()
