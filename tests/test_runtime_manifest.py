import hashlib
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('runtime_manifest', ROOT / 'scripts/runtime-manifest.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.dsh = self.root / 'app/dsh'
        self.dsh.mkdir(parents=True)
        self.original = {'schemaVersion':1, 'platform':'darwin', 'arch':'arm64',
                         'release':{'version':'0.2.2-rc.5','nodeVersion':'24.21.0','pnpmVersion':'11.28.5'}, 'files':[], 'sharedPackages':[]}
        for name in ('@deepseek-ai/dsh', '@deepseek-ai/dsh-desktop-host'):
            p = self.dsh / 'node_modules' / name
            p.mkdir(parents=True)
            (p / 'package.json').write_text(json.dumps({'version':'0.2.2-rc.5'}))
            self.original['sharedPackages'].append({'name':name,'version':'0.2.2-rc.5','path':'node_modules/'+name})
        (self.dsh/'desktop-runtime.json').write_text(json.dumps(self.original))
        self.baseline_bytes = (self.dsh/'desktop-runtime.json').read_bytes()
        (self.root/'tray.png').write_bytes(b'fixture')
        self.payload = self.dsh/'index.js'
        self.payload.write_text('fixture')

    def generate(self):
        m.run(self.root, 'x64', False)

    def check(self):
        m.run(self.root, 'x64', True)

    def test_roundtrip_idempotent_preserves_provenance(self):
        self.generate(); self.check()
        before = (self.root/m.NAME).read_bytes()
        self.generate(); self.check()
        self.assertEqual(before, (self.root/m.NAME).read_bytes())
        self.assertEqual(self.baseline_bytes, (self.root/m.BASELINE).read_bytes())
        descriptor = m.load(self.root/m.RUNTIME)
        self.assertEqual((descriptor['platform'],descriptor['arch']), ('linux','x64'))
        self.assertEqual(descriptor['release'], self.original['release'])
        self.assertEqual(descriptor['linuxPort']['upstreamSha256'], hashlib.sha256(self.baseline_bytes).hexdigest())
        self.assertFalse(any(p['path'] == m.NAME for p in m.load(self.root/m.NAME)['files']))

    def test_detects_add_modify_delete_mode_and_metadata(self):
        for mutation in ('add','modify','delete','mode','arch','platform','manifest','upstream','package'):
            with self.subTest(mutation=mutation):
                self.setUp(); self.generate()
                if mutation == 'add': (self.root/'extra').write_text('new')
                elif mutation == 'modify': self.payload.write_text('changed')
                elif mutation == 'delete': self.payload.unlink()
                elif mutation == 'mode': self.payload.chmod(0o755)
                elif mutation in ('arch','platform'):
                    p=self.root/m.RUNTIME; data=m.load(p); data[mutation]='wrong'; p.write_text(json.dumps(data))
                elif mutation == 'manifest': (self.root/m.NAME).write_text('{}')
                elif mutation == 'upstream':
                    data=m.load(self.root/m.BASELINE); data['platform']='changed'; (self.root/m.BASELINE).write_text(json.dumps(data))
                else: (self.dsh/'node_modules/@deepseek-ai/dsh/package.json').write_text('{"version":"9.0.0"}')
                with self.assertRaises((ValueError, FileNotFoundError)): self.check()

    def test_symlinks_are_recorded_without_following_directories(self):
        (self.root/'link').symlink_to('app', target_is_directory=True)
        (self.root/'link-file').symlink_to('tray.png')
        self.generate(); self.check()
        entries=m.load(self.root/m.NAME)['files']
        self.assertEqual(next(p for p in entries if p['path']=='link')['target'],'app')
        self.assertFalse(any(p['path'].startswith('link/') for p in entries))
        (self.root/'link-file').unlink(); (self.root/'link-file').symlink_to('app/dsh/index.js')
        with self.assertRaises(ValueError): self.check()

    def test_rejects_escape_absolute_broken_and_shared_path_traversal(self):
        for target in ('../outside', '/etc/hosts', 'absent'):
            (self.root/'evil').symlink_to(target)
            with self.assertRaises((ValueError,FileNotFoundError)): self.generate()
            (self.root/'evil').unlink()
        data=self.original.copy(); data['sharedPackages']=[{'name':'bad','path':'../escape','version':'1.0.0'}]
        (self.root/m.BASELINE).write_text(json.dumps(data))
        with self.assertRaises(ValueError): self.generate()

    def test_invalid_full_tree_leaves_descriptors_untouched(self):
        (self.root / 'bad-link').symlink_to('absent')
        with self.assertRaises((ValueError, FileNotFoundError)):
            self.generate()
        self.assertEqual(self.baseline_bytes, (self.root / m.RUNTIME).read_bytes())
        self.assertFalse((self.root / m.BASELINE).exists())
        self.assertFalse((self.root / m.NAME).exists())

    def test_preflight_validates_without_writing(self):
        m.run(self.root, 'x64', False, preflight=True)
        self.assertEqual(self.baseline_bytes, (self.root / m.RUNTIME).read_bytes())
        self.assertFalse((self.root / m.BASELINE).exists())
        self.assertFalse((self.root / m.NAME).exists())
        (self.root / 'bad-link').symlink_to('absent')
        with self.assertRaises((ValueError, FileNotFoundError)):
            m.run(self.root, 'x64', False, preflight=True)

    def test_missing_provenance_is_not_recreated_from_derived_metadata(self):
        self.generate(); (self.root/m.BASELINE).unlink()
        with self.assertRaises(ValueError): self.generate()

if __name__ == '__main__': unittest.main()
