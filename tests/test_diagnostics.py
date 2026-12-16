import importlib.util,os,subprocess,tempfile
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('patch_diagnostics',ROOT/'patches/patch-diagnostics.py');p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(c):c.source=Path(os.environ.get('DSH_TEST_MAIN',str(Path.home()/'Applications/DSH Desktop/current/resources/app/lib/main.js'))).read_text(encoding='utf-8')
 def test_patch_idempotent(self):
  out,s=p.transform(self.source);self.assertEqual(s,'present' if p.MARKER in self.source else 'applied');self.assertIn('dshDiagnostics.install(join(app.getPath("userData"), "diagnostics"))',out);self.assertNotIn('await writeFile(diagnosticFile',out);again,s=p.transform(out);self.assertEqual(s,'present');self.assertEqual(out,again)
  with tempfile.TemporaryDirectory()as d:
   f=Path(d)/'main.js';f.write_text(out);self.assertEqual(subprocess.run(['python3',str(ROOT/'patches/patch-diagnostics.py'),str(f),'--check']).returncode,0)
 def test_drift_fails_without_partial_result(self):
  for src in ('import WebSocket from "ws";\n',self.source.replace('async function main() {','async function renamedMain() {',1)):
   with self.assertRaises(ValueError):p.transform(src)
 def test_runtime(self):
  r=subprocess.run(['node',str(ROOT/'tests/diagnostics-runtime.cjs')],capture_output=True,text=True);self.assertEqual(r.returncode,0,r.stdout+r.stderr);self.assertIn('privacy, modes, rotation, cap and I/O failure passed',r.stdout)
if __name__=='__main__':unittest.main()
