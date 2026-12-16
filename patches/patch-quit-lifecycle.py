#!/usr/bin/env python3
"""Replay the rc.5 Linux quit coordinator repairs, or verify without writing."""
import argparse
from pathlib import Path
import sys

OLD_CLOSE = '\t\t\tif (tray === void 0) {\n\t\t\t\tquitting = true;\n\t\t\t\tapp.quit();\n\t\t\t\treturn;\n\t\t\t}'
NEW_CLOSE = OLD_CLOSE.replace('\n\t\t\t\tquitting = true;', '')
OLD_RESTART = '\t\t\trestart: () => {\n\t\t\t\tif (quitting) return;\n\t\t\t\tapp.relaunch();\n\t\t\t\tquitWithoutConfirmation();\n\t\t\t}'
NEW_RESTART = OLD_RESTART.replace('app.relaunch();\n\t\t\t\tquitWithoutConfirmation();', 'restartAfterQuit = true;\n\t\t\t\tapp.quit();')
ANCHORS = [
    (OLD_CLOSE, NEW_CLOSE, 'no-tray close'),
    (OLD_RESTART, NEW_RESTART, 'cancelable restart'),
    ('\tlet quitting = false;', '\tlet quitting = false;\n\t// dsh-quit-lifecycle/1: confirmation, then cleanup, then relaunch.\n\tlet restartAfterQuit = false;\n\tlet quitCleanupComplete = false;', 'lifecycle state'),
    ('\tconst finishQuit = () => {', '\tconst finishQuit = (relaunch = false) => {\n\t\tif (quitting) return;', 'cleanup guard'),
    ('\t\t}))).then(() => {\n\t\t\tapp.quit();\n\t\t});\n\t};\n\tapp.on("before-quit"', '\t\t}))).then(() => {\n\t\t\tif (relaunch) app.relaunch();\n\t\t\tquitCleanupComplete = true;\n\t\t\tapp.quit();\n\t\t});\n\t};\n\tapp.on("before-quit"', 'relaunch after cleanup'),
    ('\t\tif (quitting) return;\n\t\tevent.preventDefault();', '\t\tif (quitting) {\n\t\t\tif (!quitCleanupComplete) event.preventDefault();\n\t\t\treturn;\n\t\t}\n\t\tevent.preventDefault();', 'cleanup reentry'),
    ('\t\tif (skipQuitConfirmation || sessionEnding) {\n\t\t\tfinishQuit();', '\t\tif (skipQuitConfirmation || sessionEnding) {\n\t\t\trestartAfterQuit = false;\n\t\t\tfinishQuit();', 'system quit'),
    ('\t\t\tif (approved) {\n\t\t\t\tfinishQuit();\n\t\t\t\treturn;\n\t\t\t}\n\t\t\tif (!enteredWorkspace', '\t\t\tif (approved) {\n\t\t\t\tconst relaunch = restartAfterQuit && !sessionEnding;\n\t\t\t\trestartAfterQuit = false;\n\t\t\t\tfinishQuit(relaunch);\n\t\t\t\treturn;\n\t\t\t}\n\t\t\trestartAfterQuit = false;\n\t\t\tif (!enteredWorkspace', 'approval and cancel'),
    ('\t\t}).catch((error) => {\n\t\t\tconsole.error(error);\n\t\t\tif (!quitting && !shellInstallerOwnsQuit) finishQuit();', '\t\t}).catch((error) => {\n\t\t\tconsole.error(error);\n\t\t\trestartAfterQuit = false;\n\t\t\tif (!quitting && !shellInstallerOwnsQuit) finishQuit();', 'dialog failure'),
]


def transform(src):
    original = src
    for old, new, label in ANCHORS:
        if src.count(new) == 1:
            continue
        if src.count(old) != 1:
            raise ValueError(f'{label}: anchor drift ({src.count(old)} matches, expected one)')
        src = src.replace(old, new)
    # The old comments promised to skip confirmation and are no longer true.
    src = src.replace('// dsh-tray-restart: quit-and-open becomes one click. No quit\n\t\t\t// confirmation here: the user already said they want it back.', '// dsh-tray-restart: uses the normal cancelable quit decision.')
    src = src.replace('// dsh-tray-restart: the same relaunch route upstream uses for\n\t\t\t// crash recovery, so the drain in finishQuit still runs and a\n\t\t\t// running task is not cut off mid-write.', '// dsh-tray-restart: defer relaunch until confirmation and cleanup.')
    return src, 'present' if src == original else 'applied'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('main', type=Path)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    try:
        original = args.main.read_text(encoding='utf-8')
        patched, status = transform(original)
        if args.check and patched != original:
            raise ValueError('lifecycle repair has not been applied')
        if patched != original:
            args.main.write_text(patched, encoding='utf-8')
        print(f'quit-lifecycle: {status}')
        return 0
    except (OSError, ValueError) as error:
        print(f'quit-lifecycle: {error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
