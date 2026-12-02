from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


def read(rel):
    return (ROOT / rel).read_text(encoding='utf-8')


def between(text, start, end):
    a = text.index(start)
    b = text.index(end, a + len(start))
    return text[a:b]


class RepairPipelineTests(unittest.TestCase):
    def test_upgrade_checks_final_main_after_all_mutations_and_trim(self):
        text = read('upgrade-dsh.sh')
        trim = text.rindex('"$B/trim-app-tree.sh" "$OUT_TREE"')
        lifecycle = text.find('patch-quit-lifecycle.py', trim)
        diagnostics = text.find('patch-diagnostics.py', trim)
        syntax = text.find('node --check "$MAIN_JS"', trim)
        manifest = text.find('runtime-manifest.py', trim)
        self.assertGreater(lifecycle, trim)
        self.assertGreater(diagnostics, trim)
        self.assertGreater(syntax, trim)
        self.assertGreater(manifest, trim)
        self.assertLess(lifecycle, manifest)
        self.assertLess(diagnostics, manifest)
        self.assertLess(syntax, manifest)
        self.assertIn('|| fail', text[trim:manifest])

    def test_patch_only_finishes_with_patch_syntax_and_manifest_gates(self):
        text = read('scripts/apply-patches.sh')
        required = (
            'patch-quit-lifecycle.py', 'patch-diagnostics.py',
            'node --check', 'runtime-manifest.py', '--check',
        )
        for token in required:
            with self.subTest(token=token):
                self.assertIn(token, text)
        self.assertGreater(text.rfind('runtime-manifest.py'), text.rfind('patch-mac-chrome.py'))

    def test_manual_overlay_preflights_before_payload_writes(self):
        text = read('scripts/apply-desktop-repairs.sh')
        clean = text.index('clean-runtime-shims.py')
        preflight = text.index('--preflight')
        tray = text.index('patch-main.py', preflight)
        diagnostics = text.index('patch-diagnostics.py', preflight)
        install = text.index('install -m 0644')
        self.assertLess(clean, preflight)
        self.assertLess(preflight, tray)
        self.assertLess(preflight, diagnostics)
        self.assertLess(preflight, install)

    def test_each_package_generates_manifest_after_its_resource_edits(self):
        text = read('build-packages.sh')
        sections = (
            ('deb', between(text, 'build_deb() {', '# -------------------------------------------------------------------- rpm ----')),
            ('rpm', between(text, 'build_rpm() {', '# ------------------------------------------------------------------- Arch ----')),
            ('pkgtar', between(text, 'build_pkgtar() {', '# --------------------------------------------------------------- AppImage ----')),
            ('appimage', between(text, 'build_appimage() {', 'say "构建 $ARCH')),
        )
        for name, body in sections:
            with self.subTest(package=name):
                self.assertLess(body.index('trim_tree '), body.index('manifest '))
                self.assertEqual(body.count('manifest '), 1)
        arch = sections[2][1]
        self.assertGreater(arch.index('manifest '), arch.index('chmod 755 "$CLI"'))
        appimage = sections[3][1]
        self.assertGreater(appimage.index('manifest '), appimage.index('trim_tree '))


if __name__ == '__main__':
    unittest.main()
