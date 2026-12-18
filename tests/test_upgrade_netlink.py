import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / 'scripts/install-netlink-guard.sh'


class UpgradeNetlinkTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='dsh launcher with spaces-')
        self.addCleanup(self.temp.cleanup)
        self.tree = Path(self.temp.name) / 'application tree'
        (self.tree / 'resources').mkdir(parents=True)
        self.entry = self.tree / 'deepseek-harness'
        self.original = '#!' + sys.executable + '\n' + '''
import json, os, pathlib, subprocess, sys
loaded = 'libdsh-netlink-guard.so' in pathlib.Path('/proc/self/maps').read_text()
child = subprocess.run([sys.executable, '-c', "import json,os,pathlib; print(json.dumps(dict(guard_loaded='libdsh-netlink-guard.so' in pathlib.Path('/proc/self/maps').read_text(), preload=os.environ.get('LD_PRELOAD',''), node_mode=os.environ.get('ELECTRON_RUN_AS_NODE'))))"], capture_output=True, text=True, check=True)
print(json.dumps(dict(args=sys.argv[1:], node_mode=os.environ.get('ELECTRON_RUN_AS_NODE'),
    preload=os.environ.get('LD_PRELOAD', ''), library_path=os.environ.get('LD_LIBRARY_PATH', ''),
    guard_loaded=loaded, child=json.loads(child.stdout), child_stderr=child.stderr)))
'''
        self.entry.write_text(self.original)
        self.entry.chmod(0o755)
        self.runtime_temp = tempfile.TemporaryDirectory(prefix='dsh-runtime-')
        self.addCleanup(self.runtime_temp.cleanup)
        self.runtime = Path(self.runtime_temp.name)
        self.runtime.chmod(0o700)
        self.env = dict(os.environ, XDG_RUNTIME_DIR=str(self.runtime))
        for key in ('LD_PRELOAD', 'LD_LIBRARY_PATH', 'DSH_NETLINK_GUARD', 'ELECTRON_RUN_AS_NODE'):
            self.env.pop(key, None)

    def install(self):
        return subprocess.run(['bash', str(INSTALLER), str(self.tree), 'x64', '--launcher'],
                              env=self.env, capture_output=True, text=True, timeout=30)

    def launch(self, *args, **overrides):
        result = subprocess.run([str(self.entry), *args], env=dict(self.env, **overrides),
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn('cannot be preloaded', result.stderr)
        state = json.loads(result.stdout)
        self.assertNotIn('cannot be preloaded', state['child_stderr'])
        return state

    def test_launcher_loads_guard_from_space_path_and_preserves_node_mode_and_arguments(self):
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for mode in ('', '1'):
            with self.subTest(node_mode=mode):
                state = self.launch('image worker.cjs', '--example', ELECTRON_RUN_AS_NODE=mode)
                self.assertTrue(state['guard_loaded'], state)
                self.assertEqual(state['args'], ['image worker.cjs', '--example'])
                self.assertEqual(state['node_mode'], mode)
                self.assertNotIn(' ', state['preload'])
                self.assertTrue(state['child']['guard_loaded'], state)
                self.assertEqual(state['child']['preload'], state['preload'])
                self.assertEqual(state['child']['node_mode'], mode)

    def test_launcher_reentry_does_not_duplicate_existing_preload_or_library_path(self):
        self.assertEqual(self.install().returncode, 0)
        first = self.launch()
        second = self.launch(LD_PRELOAD=first['preload'], LD_LIBRARY_PATH=first['library_path'])
        self.assertTrue(second['guard_loaded'], second)
        self.assertEqual(second['preload'], first['preload'])
        self.assertEqual(second['library_path'], first['library_path'])

    def test_launcher_preserves_existing_library_path(self):
        self.assertEqual(self.install().returncode, 0)
        state = self.launch(LD_LIBRARY_PATH='/existing/library/path')
        self.assertTrue(state['guard_loaded'], state)
        self.assertIn('/existing/library/path', state['library_path'].split(':'))

    def test_launcher_preserves_other_preloads(self):
        self.assertEqual(self.install().returncode, 0)
        state = self.launch(LD_PRELOAD='libm.so.6')
        self.assertTrue(state['guard_loaded'], state)
        self.assertIn('libm.so.6', state['preload'])
        self.assertNotIn(' ', state['preload'])

    def test_invalid_runtime_cache_path_fails_closed(self):
        self.assertEqual(self.install().returncode, 0)
        (self.runtime / 'dsh-netlink-guard').write_text('not a directory')
        result = subprocess.run([str(self.entry)], env=self.env,
                                capture_output=True, text=True, timeout=10)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn('cannot be preloaded', result.stderr)

    def test_unsafe_runtime_permissions_fail_closed(self):
        self.assertEqual(self.install().returncode, 0)
        self.runtime.chmod(0o777)
        result = subprocess.run([str(self.entry)], env=self.env,
                                capture_output=True, text=True, timeout=10)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((self.runtime / 'dsh-netlink-guard').exists())

    def test_concurrent_launches_share_the_runtime_alias_without_failure(self):
        self.assertEqual(self.install().returncode, 0)
        processes = [subprocess.Popen([str(self.entry)], env=self.env,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                      text=True) for _ in range(8)]
        results = [(process, *process.communicate(timeout=15)) for process in processes]
        for process, output, error in results:
            self.assertEqual(process.returncode, 0, output + error)
            self.assertNotIn('cannot be preloaded', error)
            self.assertTrue(json.loads(output)['guard_loaded'])

    def test_distinct_installations_keep_independent_aliases_after_temporary_tree_is_removed(self):
        self.assertEqual(self.install().returncode, 0)
        first = self.launch()
        with tempfile.TemporaryDirectory(prefix='dsh-other-installation-') as directory:
            other = Path(directory) / 'temporary tree'
            shutil.copytree(self.tree, other)
            result = subprocess.run([str(other / 'deepseek-harness')], env=self.env,
                                    capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            second = json.loads(result.stdout)
            self.assertNotEqual(first['preload'], second['preload'])
        inherited = self.launch(LD_PRELOAD=first['preload'])
        self.assertTrue(inherited['guard_loaded'])
        self.assertTrue(inherited['child']['guard_loaded'])
        self.assertEqual(inherited['preload'], first['preload'])

    def test_explicit_disable_does_not_load_guard(self):
        self.assertEqual(self.install().returncode, 0)
        state = self.launch(DSH_NETLINK_GUARD='0')
        self.assertFalse(state['guard_loaded'], state)
        self.assertEqual(state['preload'], '')

    def test_launcher_install_is_idempotent_and_preserves_original_binary(self):
        self.assertEqual(self.install().returncode, 0)
        first = self.entry.read_bytes()
        self.assertEqual(self.install().returncode, 0)
        self.assertEqual(self.entry.read_bytes(), first)
        binary = self.tree / 'deepseek-harness.bin'
        self.assertTrue(binary.is_file())
        self.assertEqual(binary.read_text(), self.original)
        self.assertTrue(self.launch()['guard_loaded'])

    def test_launcher_install_refuses_a_missing_executable(self):
        self.entry.unlink()
        result = self.install()
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((self.tree / 'resources/netlink-guard').exists())

    def test_launcher_fails_closed_if_guard_disappears(self):
        self.assertEqual(self.install().returncode, 0)
        (self.tree / 'resources/netlink-guard/libdsh-netlink-guard.so').unlink()
        result = subprocess.run([str(self.entry)], env=self.env,
                                capture_output=True, text=True, timeout=10)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_upgrade_installs_launch_guard_before_image_smoke_and_resource_manifest(self):
        source = (ROOT / 'upgrade-dsh.sh').read_text()
        call = '"$B/scripts/install-netlink-guard.sh" "$OUT_TREE" x64 --launcher'
        self.assertIn(call, source)
        start = source.index(call)
        self.assertLess(start, source.index('"$B/image-worker-src/verify-image-worker.cjs"'))
        self.assertLess(start, source.index('"$B/scripts/runtime-manifest.py"'))


if __name__ == '__main__':
    unittest.main()
