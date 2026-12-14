from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "patches/patch-version-label.py"
CLIENT = Path("dsh/node_modules/@deepseek-ai/dsh-client-ui-settings-general/lib/client.js")


class PatchVersionLabelTests(unittest.TestCase):
    def run_patch(self, app, build_id):
        return subprocess.run([sys.executable, str(SCRIPT), str(app), build_id],
                              capture_output=True, text=True, timeout=10)

    def make_app(self, body):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        app = Path(temp.name) / "resources" / "app"
        client = app / CLIENT
        client.parent.mkdir(parents=True)
        client.write_text(body, encoding="utf8")
        return app, client

    def test_patches_030_current_version_component_only(self):
        app, client = self.make_app(
            "function CurrentVersionRow(){const version=`0.3.0-rc.1`;return t(`general.currentVersion`,{version})}"
            "function DeveloperToolsRow(){}"
        )
        result = self.run_patch(app, "20261213T231500Z")
        self.assertEqual(result.returncode, 0, result.stderr)
        updated = client.read_text(encoding="utf8")
        self.assertIn("const version=`0.3.0-rc.1+linux.20261213T231500Z`", updated)
        self.assertIn("t(`general.currentVersion`,{version})", updated)
        self.assertIn("function DeveloperToolsRow", updated)

    def test_legacy_translation_literal_remains_supported(self):
        app, client = self.make_app(
            "const row=t(`general.currentVersion`,{version:`0.2.2-rc.5`});"
        )
        result = self.run_patch(app, "20261213")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("0.2.2-rc.5+linux.20261213", client.read_text(encoding="utf8"))

    def test_missing_anchor_fails_without_writing(self):
        app, client = self.make_app("function SettingsRoot(){return null}")
        original = client.read_text(encoding="utf8")
        result = self.run_patch(app, "20261213")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(client.read_text(encoding="utf8"), original)


if __name__ == "__main__":
    unittest.main()
