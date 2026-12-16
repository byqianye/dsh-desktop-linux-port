#!/usr/bin/env python3
"""Add the bounded structured diagnostic sink to Electron's main entry."""
from pathlib import Path
import argparse,sys
IMPORT='import WebSocket from "ws";\n'
IMPORT_NEW=IMPORT+'const dshDiagnostics = createRequire(import.meta.url)("./dsh-diagnostics.cjs");\n'
MAIN='async function main() {\n\tconst desktopSettings = await readDesktopSettings(app.getPath("userData"));'
MAIN_NEW='async function main() {\n\tdshDiagnostics.install(join(app.getPath("userData"), "diagnostics"));\n\tconst desktopSettings = await readDesktopSettings(app.getPath("userData"));'
RAW_START='\tconst diagnosticFile = process.env.DSH_DESKTOP_DIAGNOSTIC_FILE;\n'
RAW_WRITE='\tif (diagnosticFile !== void 0) await writeFile(diagnosticFile, '
RAW_NEW='\tdshDiagnostics.record("APP_STARTUP_FATAL");'
MARKER='dshDiagnostics.record("APP_STARTUP_FATAL");'
def transform(src):
 if MARKER in src:
  if IMPORT_NEW not in src or MAIN_NEW not in src:return (_ for _ in ()).throw(ValueError('partial diagnostics patch; refusing to guess'))
  return src,'present'
 if src.count(IMPORT)!=1 or src.count(MAIN)!=1 or src.count(RAW_START)!=1 or src.count(RAW_WRITE)!=1:raise ValueError('diagnostics anchor drift; expected one import, startup and legacy writer')
 start=src.index(RAW_START); write=src.index(RAW_WRITE,start); end=src.find('\n',write)
 if end<0:raise ValueError('legacy diagnostic writer is unterminated')
 out=src.replace(IMPORT,IMPORT_NEW,1).replace(MAIN,MAIN_NEW,1)
 start=out.index(RAW_START);write=out.index(RAW_WRITE,start);end=out.find('\n',write)
 out=out[:start]+RAW_NEW+out[end:]
 return out,'applied'
def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('main_js',type=Path);ap.add_argument('--check',action='store_true');a=ap.parse_args()
 try:
  original=a.main_js.read_text(encoding='utf-8');patched,status=transform(original)
  if a.check and status!='present':raise ValueError('diagnostics patch missing')
  if not a.check and patched!=original:a.main_js.write_text(patched,encoding='utf-8')
  print(f'{status}: {a.main_js}');return 0
 except(OSError,ValueError)as e:print(f'patch-diagnostics: {e}',file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
