import importlib.util
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/smoke-tree.py'
spec = importlib.util.spec_from_file_location('smoke_tree', SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class SmokeTreeTests(unittest.TestCase):
    def test_environment_drops_live_installation_and_profile(self):
        with patch.dict(os.environ, {'DSH_PROFILE_DIR': '/live/profile',
                                    'DSH_INSTALL_DIR': '/live/app',
                                    'ELECTRON_RUN_AS_NODE': '1'}):
            env = module.isolated_env(Path('/owned/test'))
        self.assertNotIn('DSH_PROFILE_DIR', env)
        self.assertNotIn('DSH_INSTALL_DIR', env)
        self.assertNotIn('ELECTRON_RUN_AS_NODE', env)
        self.assertEqual(env['HOME'], '/owned/test')
        self.assertEqual(env['DSH_HOME'], '/owned/test/.dsh')
        self.assertEqual(env['XDG_CONFIG_HOME'], '/owned/test/.config')

    def fixture(self, root, body):
        tree = root / 'tree'
        tree.mkdir()
        entry = tree / 'deepseek-harness'
        entry.write_text('#!' + sys.executable + '\n' + body)
        entry.chmod(0o755)
        return tree

    def test_cookie_redirect_and_success_cleanup(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tree = self.fixture(root, """
from http.server import HTTPServer, BaseHTTPRequestHandler
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if '?token=' in self.path:
            self.send_response(303)
            self.send_header('Location', '/')
            self.send_header('Set-Cookie', 'test=1; Path=/')
            self.end_headers()
        else:
            assert self.headers.get('Cookie') == 'test=1'
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'<html>ready</html>')
server = HTTPServer(('127.0.0.1', 0), Handler)
print('dsh web: http://127.0.0.1:%d/?token=temporary-secret' % server.server_port, flush=True)
server.serve_forever()
""")
            work = root / 'work'
            module.smoke(tree, work, timeout=5)
            self.assertEqual([x.name for x in work.iterdir()], ['smoke.log'])
            self.assertNotIn('temporary-secret', (work / 'smoke.log').read_text())
            self.assertIn('<redacted>', (work / 'smoke.log').read_text())

    def test_early_exit_fails_and_cleans_up(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tree = self.fixture(root, 'raise SystemExit(4)\n')
            work = root / 'work'
            with self.assertRaisesRegex(RuntimeError, 'no dsh web URL'):
                module.smoke(tree, work, timeout=5)
            self.assertEqual([x.name for x in work.iterdir()], ['smoke.log'])


if __name__ == '__main__':
    unittest.main()
