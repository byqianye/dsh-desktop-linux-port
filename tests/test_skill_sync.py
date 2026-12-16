import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('skill_sync', ROOT / 'scripts/sync-repair-skill.py')
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)


class SkillSyncTests(unittest.TestCase):
    def test_metadata_paths_resolve_from_installed_overlay(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dest = sync.destination(root)
            upstream = root / "modules/port-macos-to-linux/UPSTREAM.json"
            upstream.parent.mkdir(parents=True)
            upstream.write_text("original provenance")
            sync.apply(ROOT, dest, root)
            data = sync.metadata(ROOT)
            self.assertEqual((dest / data["upstream_provenance"]).resolve(), upstream)
            self.assertTrue((dest / data["overlay"]["replay"]).is_file())
            self.assertEqual(upstream.read_text(), "original provenance")
            self.assertEqual((dest / data["overlay"]["rollback"]).resolve(),
                             dest.parent / "dsh-desktop-linux-backups/backup-1")

    def test_rollback_restores_selected_generation_before_rotating_backups(self):
        for generation in (1, 2):
            with self.subTest(generation=generation), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                dest = sync.destination(root)
                backups = dest.parent / 'dsh-desktop-linux-backups'
                for path, text in ((dest, 'current'), (backups / 'backup-1', 'first'),
                                   (backups / 'backup-2', 'second')):
                    path.mkdir(parents=True)
                    (path / 'payload').write_text(text)
                sync.rollback(dest, backups, generation, root)
                self.assertEqual((dest / 'payload').read_text(),
                                 'first' if generation == 1 else 'second')
                self.assertEqual((backups / 'backup-1/payload').read_text(), 'current')
                self.assertEqual(len(list(backups.iterdir())), 2)

    def test_sync_check_detects_content_and_mode_drift_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dest = sync.destination(root)
            sync.apply(ROOT, dest, root)
            self.assertEqual(sync.compare(ROOT, dest), [])
            sync.apply(ROOT, dest, root)
            backups = dest.parent / 'dsh-desktop-linux-backups'
            self.assertFalse(backups.exists())
            item = next(iter(sync.FILES.values()))
            payload = dest / item
            payload.write_text('changed')
            self.assertTrue(sync.compare(ROOT, dest))
            sync.apply(ROOT, dest, root)
            self.assertEqual(sync.compare(ROOT, dest), [])
            payload.chmod(payload.stat().st_mode ^ 0o100)
            self.assertTrue(sync.compare(ROOT, dest))


if __name__ == '__main__':
    unittest.main()
