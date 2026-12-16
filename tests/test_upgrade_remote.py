from pathlib import Path
import json
import os
import shlex
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class UpgradeRemoteTests(unittest.TestCase):
    def run_check(self, remotes, *, requested=None, behind=0, fetch_fail=False, ref_fail=False):
        source = (ROOT / 'upgrade-dsh.sh').read_text()
        selection = source[source.index('UPSTREAM_REMOTE='):source.index('\nMODE=upgrade')]
        start = source.index('toolchain_check() {')
        function = source[start:source.index('\n}\n', start) + 3]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            git = root / 'git'
            git.write_text('#!' + sys.executable + '\n' + '''import json, os, sys
from pathlib import Path
a = sys.argv[3:]
with Path(os.environ['MOCK_TRACE']).open('a') as f:
    f.write(json.dumps(a) + '\\n')
if a[:2] == ['remote', 'get-url']:
    sys.exit(0 if a[2] in json.loads(os.environ['MOCK_REMOTES']) else 2)
if a[0] == 'rev-parse':
    sys.exit(0)
if a[0] == 'fetch':
    sys.exit(int(os.environ['MOCK_FETCH_FAIL']))
if a[0] == 'rev-list':
    if os.environ['MOCK_REF_FAIL'] == '1':
        sys.exit(128)
    print(os.environ['MOCK_BEHIND'])
    sys.exit(0)
sys.exit(90)
''')
            git.chmod(0o755)
            env = dict(os.environ)
            env.pop('DSH_UPSTREAM_REMOTE', None)
            env.pop('DSH_FALLBACK_REMOTE', None)
            env.update(PATH=str(root) + os.pathsep + env['PATH'],
                       MOCK_TRACE=str(root / 'trace'), MOCK_REMOTES=json.dumps(remotes),
                       MOCK_FETCH_FAIL=str(int(fetch_fail)), MOCK_REF_FAIL=str(int(ref_fail)),
                       MOCK_BEHIND=str(behind))
            if requested:
                env['DSH_UPSTREAM_REMOTE'] = requested
            shell = ('set -u\nB=' + shlex.quote(directory) + '\n' + selection + '\n'
                     + 'info() { printf "INFO:%s\\n" "$*"; }\n'
                     + 'ok() { printf "OK:%s\\n" "$*"; }\n' + function + '\ntoolchain_check\n')
            result = subprocess.run(['bash', '-c', shell], env=env, text=True,
                                    capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            calls = [json.loads(line) for line in (root / 'trace').read_text().splitlines()]
            return result.stdout, calls

    def test_prefers_upstream_over_fork_origin(self):
        output, calls = self.run_check(['origin', 'upstream'])
        self.assertIn(['fetch', '-q', 'upstream'], calls)
        self.assertIn(['rev-list', '--count', 'HEAD..upstream/main'], calls)
        self.assertIn('OK:', output)

    def test_old_clone_falls_back_to_origin(self):
        _, calls = self.run_check(['origin'])
        self.assertIn(['fetch', '-q', 'origin'], calls)
        self.assertIn(['rev-list', '--count', 'HEAD..origin/main'], calls)

    def test_custom_upstream_remote(self):
        _, calls = self.run_check(['origin', 'vendor'], requested='vendor')
        self.assertIn(['fetch', '-q', 'vendor'], calls)

    def test_behind_reports_matching_merge_ref(self):
        output, _ = self.run_check(['upstream'], behind=3)
        self.assertIn('3', output)
        self.assertIn('git merge upstream/main', output)
        self.assertNotIn('OK:', output)

    def test_failed_fetch_does_not_claim_success(self):
        output, calls = self.run_check(['upstream'], fetch_fail=True)
        self.assertNotIn('OK:', output)
        self.assertFalse(any(call[0] == 'rev-list' for call in calls))

    def test_missing_ref_does_not_claim_success(self):
        output, _ = self.run_check(['upstream'], ref_fail=True)
        self.assertNotIn('OK:', output)


if __name__ == '__main__':
    unittest.main()
