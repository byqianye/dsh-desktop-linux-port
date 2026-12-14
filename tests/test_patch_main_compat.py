import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("patch_main", ROOT / "patches/patch-main.py")
patch_main = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(patch_main)


class LinuxPlatformPatchTests(unittest.TestCase):
    def test_accepts_explicit_linux_support_in_030_release(self):
        source = '''
if (process.platform !== "win32" && process.platform !== "darwin" && process.platform !== "linux" || process.arch !== "x64" && process.arch !== "arm64") throw new Error("desktop policy: unsupported platform");
function desktopClientHeaders(platform) {
  return { "x-client-platform": {
    darwin: "desktop-mac",
    win32: "desktop-win",
    linux: "desktop-linux"
  }[platform] };
}
const platformView = new DesktopPlatformView(a, b, process.platform === "win32" || process.platform === "linux" ? process.platform : "darwin", blocked);
'''
        updated, done, missing = patch_main.apply_linux_platform_support(source)
        self.assertEqual(updated, source)
        self.assertEqual(missing, [])
        self.assertEqual(len(done), 3)
        self.assertTrue(all("上游已支持" in item for item in done))

    def test_patches_legacy_platform_guards_narrowly(self):
        source = '''
if (!["win32", "darwin"].includes(process.platform)) throw new Error("desktop policy: unsupported platform");
function desktopClientHeaders(platform) {
  return { "x-client-platform": platform === "win32" ? "desktop-win" : "desktop-mac" };
}
const platformView = new DesktopPlatformView(a, b, process.platform === "win32" ? "win32" : "darwin", blocked);
'''
        updated, done, missing = patch_main.apply_linux_platform_support(source)
        self.assertEqual(missing, [])
        self.assertIn("[\"win32\", \"darwin\", \"linux\"]", updated)
        self.assertIn('platform === "linux" ? "desktop-linux"', updated)
        self.assertIn('process.platform === "linux" ? "linux"', updated)
        self.assertEqual(len(done), 3)

    def test_rejects_unrecognized_platform_shapes(self):
        source = '''
function desktopClientHeaders(platform) { return {}; }
const platformView = new DesktopPlatformView(a, b, pickHostPlatform(), blocked);
'''
        _, _, missing = patch_main.apply_linux_platform_support(source)
        self.assertEqual(len(missing), 3)


if __name__ == "__main__":
    unittest.main()
