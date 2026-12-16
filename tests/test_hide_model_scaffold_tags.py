import importlib.util
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / 'patches/patch-hide-model-scaffold-tags.py'
SPEC = importlib.util.spec_from_file_location('hide_model_scaffold_tags', PATCH)
ADAPTER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ADAPTER)


class HideModelScaffoldTagsTests(unittest.TestCase):
    def fixture(self):
        return '\n'.join(old for old, _, _ in ADAPTER.REPLACEMENTS)

    def test_adapts_all_release_sites_and_is_idempotent(self):
        version = '0.3.0-rc.3'
        marker = ADAPTER.MARKER_TEMPLATE.replace('__DSH_VERSION__', version)
        patched, changed = ADAPTER.apply_text(self.fixture(), version)
        self.assertTrue(changed)
        self.assertIn(marker, patched)
        for _, new, _ in ADAPTER.REPLACEMENTS:
            self.assertEqual(patched.count(new), 1)
        again, changed_again = ADAPTER.apply_text(patched, version)
        self.assertFalse(changed_again)
        self.assertEqual(again, patched)

    def test_anchor_drift_does_not_return_or_write_partial_output(self):
        original = self.fixture().replace(ADAPTER.BLOCK_VISIBLE_OLD, 'changed upstream code')
        with self.assertRaisesRegex(ValueError, 'anchor drift'):
            ADAPTER.apply_text(original, '0.3.0-rc.3')
        self.assertNotIn('dsh-hide-model-scaffold-tags:', original)
        self.assertIn(ADAPTER.HAS_ASSISTANT_REPLY_OLD, original)

    def test_marker_tracks_target_release_and_rejects_other_majors(self):
        patched, changed = ADAPTER.apply_text(self.fixture(), '0.3.0-rc.4')
        self.assertTrue(changed)
        self.assertIn('/* dsh-hide-model-scaffold-tags: 0.3.0-rc.4 */', patched)
        with self.assertRaisesRegex(ValueError, 'unsupported chat bundle version'):
            ADAPTER.apply_text(self.fixture(), '0.4.0-rc.1')

    def test_partial_adaptation_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'partial scaffold adaptation'):
            ADAPTER.apply_text('withoutScaffolding(text)')

    def test_scaffold_filter_preserves_fenced_code_and_keeps_user_answer(self):
        cases = [
            '<analysis>scratch</analysis>Answer',
            'Answer<summary>short</summary>',
            '```xml\n<analysis>example</analysis>\n```',
            '<analysis>unfinished',
            'Before <analysis>scratch',
        ]
        source = ADAPTER.HELPERS + '\nconsole.log(JSON.stringify(' + repr(cases) + '.map(withoutScaffolding)));'
        result = subprocess.run(['node', '-e', source], text=True, capture_output=True, check=True)
        import json
        self.assertEqual(json.loads(result.stdout), [
            'Answer',
            'Answer',
            '```xml\n<analysis>example</analysis>\n```',
            '',
            'Before <analysis>scratch',
        ])


if __name__ == '__main__':
    unittest.main()
