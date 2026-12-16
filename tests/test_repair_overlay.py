import os
from pathlib import Path
import subprocess
import unittest

import test_runtime_manifest as manifest_fixture
from test_tray_restart import upstream_main

ROOT = Path(__file__).resolve().parents[1]


class RepairOverlayTests(unittest.TestCase):
    def setUp(self):
        fixture = manifest_fixture.ManifestTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.resources = fixture.root
        self.baseline = fixture.baseline_bytes
        self.main = self.resources / 'app/lib/main.js'
        self.main.parent.mkdir(parents=True)
        self.main.write_text(upstream_main(), encoding='utf-8')
        (self.resources / 'app/package.json').write_text('{"type":"module"}')
        self.overlay = ROOT / 'apply-repairs.sh'
        if not self.overlay.exists():
            self.overlay = ROOT / 'scripts/apply-desktop-repairs.sh'

    def snapshot(self):
        result = {}
        for path in self.resources.rglob('*'):
            if path.is_symlink():
                result[str(path.relative_to(self.resources))] = ('link', os.readlink(path))
            elif path.is_file():
                result[str(path.relative_to(self.resources))] = (path.read_bytes(), path.stat().st_mode)
        return result

    def run_overlay(self):
        return subprocess.run(['bash', str(self.overlay), str(self.resources), 'x64'],
                              capture_output=True, text=True, timeout=30)

    def test_replay_preserves_upstream_bytes_and_is_idempotent(self):
        first = self.run_overlay()
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        self.assertIn('GENERATE Linux resources:', first.stdout)
        self.assertEqual((self.resources / manifest_fixture.m.BASELINE).read_bytes(), self.baseline)
        diagnostic = self.resources / 'app/lib/dsh-diagnostics.cjs'
        self.assertEqual(diagnostic.read_bytes(), (ROOT / 'diagnostics-src/dsh-diagnostics.cjs').read_bytes())
        before = self.snapshot()
        second = self.run_overlay()
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        self.assertEqual(self.snapshot(), before)

    def test_anchor_drift_stops_before_payload_writes(self):
        source = self.main.read_text()
        changed = source.replace('async function main() {', 'async function renamedMain() {', 1)
        self.assertNotEqual(source, changed)
        self.main.write_text(changed)
        before = self.snapshot()
        result = self.run_overlay()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse((self.resources / manifest_fixture.m.BASELINE).exists())

    def test_unknown_broken_link_stops_before_payload_writes(self):
        (self.resources / 'unknown-link').symlink_to('absent')
        before = self.snapshot()
        result = self.run_overlay()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('unknown-link', result.stderr)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse((self.resources / manifest_fixture.m.BASELINE).exists())


if __name__ == '__main__':
    unittest.main()
