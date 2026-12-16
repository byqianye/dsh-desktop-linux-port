import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "clean_runtime_shims", ROOT / "scripts/clean-runtime-shims.py")
cleaner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cleaner)


class RuntimeTrimTests(unittest.TestCase):
    def test_only_exact_known_broken_shims_are_removed(self):
        with tempfile.TemporaryDirectory() as tmp:
            resources = Path(tmp)
            bin_dir = resources / "runtime/primary-runtime/dependencies/node/bin"
            bin_dir.mkdir(parents=True)
            for name, target in cleaner.TARGETS.items():
                (bin_dir / name).symlink_to(target)
            (bin_dir / "custom").symlink_to("missing-custom-target")
            (bin_dir / "npm-custom").symlink_to("custom")
            removed = cleaner.clean(resources)
            self.assertEqual(len(removed), 3)
            for name in cleaner.TARGETS:
                self.assertFalse(os.path.lexists(bin_dir / name))
            self.assertEqual(os.readlink(bin_dir / "custom"), "missing-custom-target")
            self.assertEqual(os.readlink(bin_dir / "npm-custom"), "custom")

    def test_removes_only_known_package_shims_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = Path(tmp)
            (app / 'resources/app/dsh/node_modules').mkdir(parents=True)
            node = app / 'resources/runtime/primary-runtime/dependencies/node'
            (node / 'bin').mkdir(parents=True)
            targets = {'corepack': 'corepack/dist/corepack.js',
                       'npm': 'npm/bin/npm-cli.js', 'npx': 'npm/bin/npx-cli.js'}
            for name, target in targets.items():
                file = node / 'lib/node_modules' / target
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text('fixture')
                (node / 'bin' / name).symlink_to('../lib/node_modules/' + target)
            (node / 'bin/node').write_text('keep node')
            (node / 'bin/custom').symlink_to('node')
            for _ in range(2):
                proc = subprocess.run(['bash', str(ROOT / 'trim-app-tree.sh'), str(app)],
                                      text=True, capture_output=True)
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                for name in targets:
                    self.assertFalse(os.path.lexists(node / 'bin' / name), name)
                self.assertEqual((node / 'bin/node').read_text(), 'keep node')
                self.assertEqual(os.readlink(node / 'bin/custom'), 'node')
            (node / 'bin/npm').symlink_to('custom')
            proc = subprocess.run(['bash', str(ROOT / 'trim-app-tree.sh'), str(app)],
                                  text=True, capture_output=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(os.readlink(node / 'bin/npm'), 'custom')


if __name__ == '__main__':
    unittest.main()
