import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'upgrade-dsh.sh'


class UpgradeFlowTests(unittest.TestCase):
    def run_script(self, *args):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            env = dict(os.environ, HOME=str(home))
            result = subprocess.run(['bash', str(SCRIPT), *args], env=env,
                                    text=True, capture_output=True, timeout=10)
            self.assertEqual(list(home.iterdir()), [])
            return result

    def test_help_documents_rebuild_and_build_only(self):
        result = self.run_script('--help')
        self.assertEqual(result.returncode, 0)
        self.assertIn('--rebuild', result.stdout)
        self.assertIn('--build-only', result.stdout)

    def test_check_rejects_build_modes_before_fetch_or_disk_writes(self):
        for option in ('--rebuild', '--build-only'):
            with self.subTest(option=option):
                result = self.run_script('--check', option)
                self.assertEqual(result.returncode, 1)
                self.assertIn('--check', result.stderr)
                self.assertIn('冲突', result.stderr)
                self.assertNotIn('获取官方', result.stdout)

    def test_extractor_exists_and_receives_asar_file(self):
        source = SCRIPT.read_text()
        self.assertIn('python3 "$B/scripts/extract-asar.py" "$RES/app.asar"', source)
        self.assertTrue((ROOT / 'scripts/extract-asar.py').is_file())
        self.assertNotIn('tools/unpack-asar.py', source)

    def test_same_version_default_is_preserved_and_rebuild_is_explicit(self):
        source = SCRIPT.read_text()
        guard = source[source.index('if [ "$NEW_VER" = "$CUR_VER" ]'):source.index('say "2/8')]
        self.assertIn('[ "$REBUILD" = 0 ]', guard)
        self.assertIn('exit 2', guard)

    def test_same_version_install_preserves_running_directory(self):
        source = SCRIPT.read_text()
        block = source[source.index('TARGET="$APPS/'):source.index('# 桌面项/启动器')]
        for switch in ('0', '1'):
            with self.subTest(switch=switch), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                apps, out = root / 'apps', root / 'out'
                old = apps / '1.0-official'
                old.mkdir(parents=True)
                (old / 'running').write_text('old')
                (apps / 'current').symlink_to(old.name)
                out.mkdir()
                (out / 'new').write_text('new')
                env = dict(os.environ, APPS=str(apps), OUT_TREE=str(out),
                           NEW_VER='1.0', SWITCH=switch, B=str(ROOT))
                helpers = 'fail(){ exit 1; }; ok(){ :; }; info(){ :; }; python3(){ :; };\n'
                result = subprocess.run(['bash', '-c', helpers + block], env=env,
                                        capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual((old / 'running').read_text(), 'old')
                new = list(apps.glob('1.0-official.rebuild-*'))
                self.assertEqual(len(new), 1)
                self.assertEqual((new[0] / 'new').read_text(), 'new')
                expected = new[0] if switch == '1' else old
                self.assertEqual((apps / 'current').resolve(), expected)
                self.assertEqual(list(apps.glob('current.new.*')), [])

    def test_build_only_stops_after_integrity_checks_before_profile_or_install(self):
        source = SCRIPT.read_text()
        start = source.index('if [ "$BUILD_ONLY" = 1 ]; then')
        end = source.index('fi', start)
        self.assertIn('exit 0', source[start:end])
        self.assertLess(source.index('--arch x64 --check || fail'), start)
        self.assertLess(start, source.index('python3 "$B/scripts/smoke-tree.py"'))
        self.assertLess(start, source.index('TARGET="$APPS/'))


if __name__ == '__main__':
    unittest.main()
