import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class UpgradeReleaseCheckTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='dsh-release-check-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.toolkit = self.root / 'toolkit'
        self.toolkit.mkdir()
        self.script = self.toolkit / 'upgrade-dsh.sh'
        shutil.copy2(ROOT / 'upgrade-dsh.sh', self.script)
        self.home = self.root / 'home'
        package = self.home / 'Applications/DSH Desktop/current/resources/app/dsh/package.json'
        package.parent.mkdir(parents=True)
        package.write_text(json.dumps({'version': '0.3.0-rc.3'}))
        self.bin = self.root / 'bin'
        self.bin.mkdir()
        self.trace = self.root / 'trace'
        self.env = dict(os.environ, HOME=str(self.home),
                        PATH=str(self.bin) + os.pathsep + os.environ['PATH'],
                        MOCK_TRACE=str(self.trace), MOCK_VERSION='0.3.0-rc.4',
                        MOCK_HEAD_STATUS='0', MOCK_HTTP_STATUS='200')
        for key in ('DSH_WORK_DIR', 'DSH_UPSTREAM_REMOTE', 'DSH_FALLBACK_REMOTE'):
            self.env.pop(key, None)
        self.mock('git', 'raise SystemExit(1)\n')
        self.mock('curl', '''
import json, os, pathlib, sys
args = sys.argv[1:]
with open(os.environ['MOCK_TRACE'], 'a') as stream:
    stream.write(json.dumps(['curl', *args]) + '\\n')
if '-o' in args:
    pathlib.Path(args[args.index('-o') + 1]).write_text(os.environ['MOCK_VERSION'])
    raise SystemExit(0)
newline = '\\r\\n' if os.environ.get('MOCK_CRLF') == '1' else '\\n'
print('HTTP/2 ' + os.environ['MOCK_HTTP_STATUS'], end=newline)
if os.environ['MOCK_HTTP_STATUS'] == '200':
    print('content-length: ' + str(len(os.environ['MOCK_VERSION'])), end=newline)
    if os.environ['MOCK_VERSION']:
        print('content-disposition: attachment; filename="deepseek-harness-' + os.environ['MOCK_VERSION'] + '-mac-arm64.dmg"', end=newline)
raise SystemExit(int(os.environ['MOCK_HEAD_STATUS']))
''')
        self.mock('7z', '''
import json, os, pathlib, sys
args = sys.argv[1:]
with open(os.environ['MOCK_TRACE'], 'a') as stream:
    stream.write(json.dumps(['7z', *args]) + '\\n')
version = pathlib.Path(args[-1]).read_text()
if args[0] == 'l':
    print('Path = DeepSeek Harness ' + version + '-arm64')
else:
    target = pathlib.Path(next(arg[2:] for arg in args if arg.startswith('-o')))
    (target / ('DeepSeek Harness ' + version + '-arm64') / 'DeepSeek Harness.app/Contents/Resources').mkdir(parents=True)
''')
        self.mock('python3', '''
import json, os, pathlib, subprocess, sys
if len(sys.argv) > 2 and pathlib.Path(sys.argv[1]).name == 'runtime-inputs.py' and sys.argv[2] == 'inspect-release':
    resources = pathlib.Path(sys.argv[-1])
    version = resources.parents[2].name.removeprefix('DeepSeek Harness ').removesuffix('-arm64')
    print(json.dumps(dict(desktop=version, electron='44.11.5', node='24.22.3', python='3.12.14', pnpm='11.28.5')))
else:
    raise SystemExit(subprocess.call([''' + repr(sys.executable) + ''', *sys.argv[1:]]))
''')

    def mock(self, name, body):
        path = self.bin / name
        path.write_text('#!' + sys.executable + '\n' + body)
        path.chmod(0o755)

    def cached(self, version='0.3.0-rc.3'):
        path = self.toolkit / 'others/dsh-latest-macos-arm64.dmg'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(version)
        return path

    def run_upgrade(self, *args):
        result = subprocess.run(['bash', str(self.script), *args], env=self.env,
                                capture_output=True, text=True, timeout=10)
        calls = [json.loads(line) for line in self.trace.read_text().splitlines()]
        return result, calls

    def assert_metadata_only(self, calls):
        self.assertFalse(any(call[0] == 'curl' and '-o' in call for call in calls), calls)
        self.assertFalse(any(call[0] == '7z' for call in calls), calls)

    def test_check_without_cache_uses_remote_version_without_downloading(self):
        result, calls = self.run_upgrade('--check')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('0.3.0-rc.3 → 0.3.0-rc.4', result.stdout)
        self.assert_metadata_only(calls)
        self.assertFalse((self.toolkit / 'others/dsh-latest-macos-arm64.dmg').exists())

    def test_http2_crlf_headers_use_remote_version(self):
        self.env['MOCK_CRLF'] = '1'
        result, calls = self.run_upgrade('--check')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('0.3.0-rc.3 → 0.3.0-rc.4', result.stdout)
        self.assert_metadata_only(calls)

    def test_equal_length_check_still_uses_remote_version(self):
        self.cached()
        result, calls = self.run_upgrade('--check')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('0.3.0-rc.3 → 0.3.0-rc.4', result.stdout)
        self.assert_metadata_only(calls)

    def test_check_latest_needs_no_cache_or_unpacker(self):
        self.env['MOCK_VERSION'] = '0.3.0-rc.3'
        result, calls = self.run_upgrade('--check')
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn('已是最新', result.stdout)
        self.assert_metadata_only(calls)

    def test_remote_failure_never_claims_latest_or_uses_cached_metadata(self):
        for status, http, version in (('28', '200', ''), ('22', '503', ''), ('0', '200', '')):
            with self.subTest(status=status, http=http):
                self.cached()
                self.env.update(MOCK_HEAD_STATUS=status, MOCK_HTTP_STATUS=http,
                                MOCK_VERSION=version)
                result, calls = self.run_upgrade('--check')
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertNotIn('已是最新', result.stdout)
                self.assert_metadata_only(calls)
                self.trace.unlink()

    def test_upgrade_downloads_equal_length_release_with_changed_version(self):
        cache = self.cached()
        result, calls = self.run_upgrade()
        self.assertEqual(cache.read_text(), '0.3.0-rc.4', result.stdout + result.stderr)
        self.assertTrue(any(call[0] == 'curl' and '-o' in call for call in calls), calls)

    def test_upgrade_reuses_cache_only_when_its_release_matches(self):
        cache = self.cached('0.3.0-rc.4')
        result, calls = self.run_upgrade()
        self.assertEqual(cache.read_text(), '0.3.0-rc.4')
        self.assertFalse(any(call[0] == 'curl' and '-o' in call for call in calls), calls)
        self.assertTrue(any(call[:2] == ['7z', 'l'] for call in calls), result.stdout)

    def test_explicit_local_dmg_check_remains_available_offline(self):
        cache = self.cached()
        self.env['MOCK_HEAD_STATUS'] = '28'
        result, calls = self.run_upgrade('--check', '--dmg', str(cache))
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn('未检查远端更新状态', result.stdout)
        self.assertNotIn('已是最新', result.stdout)
        self.assertFalse(any(call[0] == 'curl' for call in calls), calls)


if __name__ == '__main__':
    unittest.main()
