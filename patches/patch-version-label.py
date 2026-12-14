#!/usr/bin/env python3
"""Mark the About page with the Linux rebuild identity.

Why: every Linux rebuild carries the upstream bundle verbatim, so
settings-general renders the build version in the About row. Two installs built weeks
apart show the same string in Settings, which makes it impossible to tell
whether the running app is the current rebuild or a stale one. The upgrade flow
already ranks directories by build stamp; only the visible label was missing.

What: append semver build metadata (a plus-sign suffix) to that one literal.
Build metadata is explicitly ignored by semver precedence, and the desktop
update policy keeps reading the upstream version from desktop-runtime.json,
so the display marker cannot influence update decisions or compatibility checks.

Scope: only the About row literal is touched. package.json, desktop-runtime.json
and every shared-package record keep the upstream version, because
readDesktopRuntime() cross-checks those against each other at startup.

Usage: patch-version-label.py <resources/app> [<build-id>]
"""
import argparse
import os
import re
import sys
from pathlib import Path

CLIENT = 'dsh/node_modules/@deepseek-ai/dsh-client-ui-settings-general/lib/client.js'
BACKTICK = chr(96)  # backtick: the bundle is template-literal heavy

# t(BACKTICK general.currentVersion BACKTICK ,{version:BACKTICK X BACKTICK}) -- the rendered About row.
PREFIX = 't(' + BACKTICK + 'general.currentVersion' + BACKTICK + ',{version:' + BACKTICK
SUFFIX = BACKTICK + '})'
LITERAL = re.compile(
    r'(' + re.escape(PREFIX) + r')'      # 1: opening scaffold
    r'([^' + BACKTICK + r']*)'                 # 2: current version literal
    r'(' + re.escape(SUFFIX) + r')'      # 3: closing scaffold
)


def build_id(app_dir):
    """Prefer an explicit build stamp; fall back to the rebuild directory date."""
    for candidate in (os.environ.get('DSH_BUILD_ID'), os.environ.get('REBUILD_ID')):
        if candidate and candidate.strip():
            return candidate.strip()
    name = Path(app_dir).resolve().parent.parent.name
    match = re.search(r'rebuild-(\d{8})', name)
    if match:
        return match.group(1)
    raise SystemExit('patch-version-label: cannot determine build id '
                     '(set DSH_BUILD_ID, or install under a *-rebuild-<YYYYMMDD> directory)')


def main(argv):
    parser = argparse.ArgumentParser(description='Append the Linux rebuild stamp to the About page version.')
    parser.add_argument('app_dir', help='path to resources/app')
    parser.add_argument('build_id', nargs='?', help='build stamp, e.g. 20261208')
    args = parser.parse_args(argv[1:])

    client = Path(args.app_dir) / CLIENT
    if not client.is_file():
        raise SystemExit('patch-version-label: missing %s' % client)

    text = client.read_text(encoding='utf8')
    stamp = args.build_id or build_id(args.app_dir)

    # Older bundles keep the version literal directly in the translation call.
    matches = LITERAL.findall(text)
    if len(matches) == 1:
        current = matches[0][1]
        base = current.split('+', 1)[0]
        wanted = '%s+linux.%s' % (base, stamp)
        if current == wanted:
            print('patch-version-label: already %s' % wanted)
            return 0
        updated = LITERAL.sub(lambda m: m.group(1) + wanted + m.group(3), text, count=1)
    elif len(matches) > 1:
        raise SystemExit('patch-version-label: expected one legacy version literal, found %d' % len(matches))
    else:
        # 0.3.0 builds the About row as CurrentVersionRow with a const version
        # initialized from the release at bundle time. Restrict the edit to that
        # component so update cards, release metadata, and other version displays
        # keep the original upstream version.
        component_start = text.find('function CurrentVersionRow(')
        component_end = text.find('function DeveloperToolsRow', component_start)
        if component_start < 0:
            raise SystemExit('patch-version-label: CurrentVersionRow component not found')
        if component_end < 0:
            component_end = len(text)
        component = text[component_start:component_end]
        version_decl = re.compile(r'(const version=)`([^`]+)`;')
        declarations = list(version_decl.finditer(component))
        if len(declarations) != 1:
            raise SystemExit('patch-version-label: expected one CurrentVersionRow version, found %d' % len(declarations))
        current = declarations[0].group(2)
        base = current.split('+', 1)[0]
        wanted = '%s+linux.%s' % (base, stamp)
        if current == wanted:
            print('patch-version-label: already %s' % wanted)
            return 0
        updated_component = version_decl.sub(lambda m: m.group(1) + '`' + wanted + '`;', component, count=1)
        updated = text[:component_start] + updated_component + text[component_end:]

    if updated == text:
        raise SystemExit('patch-version-label: substitution had no effect')

    client.write_text(updated, encoding='utf8')
    print('patch-version-label: %s -> %s' % (current, wanted))
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
