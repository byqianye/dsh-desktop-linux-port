#!/usr/bin/env python3
"""Smoke-test one application tree without opening the user's DSH profile."""
import argparse
import http.cookiejar
import os
from pathlib import Path
import re
import selectors
import signal
import subprocess
import tempfile
import time
import urllib.request


def isolated_env(home):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith('DSH_') and k != 'ELECTRON_RUN_AS_NODE'}
    env.update(HOME=str(home), DSH_HOME=str(home / '.dsh'),
               XDG_CONFIG_HOME=str(home / '.config'),
               XDG_CACHE_HOME=str(home / '.cache'),
               XDG_DATA_HOME=str(home / '.local/share'),
               XDG_STATE_HOME=str(home / '.local/state'))
    return env


def stop_group(process):
    # The Host may outlive Electron; always signal the owned group as well.
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(process.pid, sig)
        except ProcessLookupError:
            break
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            continue
    process.wait()


def smoke(tree, work, timeout=90):
    tree, work = Path(tree).resolve(), Path(work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='smoke-', dir=work) as directory:
        home = Path(directory)
        process = subprocess.Popen([str(tree / 'deepseek-harness'),
                                    '--user-data-dir=' + str(home / 'electron')],
                                   env=isolated_env(home), cwd=tree,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   start_new_session=True)
        log = b''
        try:
            deadline = time.monotonic() + timeout
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ)
                url = None
                while time.monotonic() < deadline:
                    events = selector.select(max(0, deadline - time.monotonic()))
                    if not events:
                        break
                    data = os.read(process.stdout.fileno(), 65536)
                    if not data:
                        break
                    log = (log + data)[-1048576:]
                    match = re.search(rb'dsh web:\s*(https?://[^\s]+)', log)
                    if match:
                        url = match[1].decode()
                        break
                if url is None:
                    raise RuntimeError('no dsh web URL before exit/deadline')
            # Local token exchange redirects once and establishes a session cookie.
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),
                urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
            with opener.open(url, timeout=15) as response:
                body = response.read(1048576)
                if response.status != 200 or not body:
                    raise RuntimeError('empty page or unexpected HTTP status')
                print(f'SMOKE HTTP {response.status}, {len(body)} bytes; isolated HOME/profile')
        finally:
            stop_group(process)
            process.stdout.close()
            text = log.decode(errors='replace')
            text = re.sub(r'([?&]token=)[^\s]+', r'\1<redacted>', text)
            (work / 'smoke.log').write_text(text)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tree')
    parser.add_argument('--work', required=True)
    parser.add_argument('--timeout', type=float, default=90)
    args = parser.parse_args()
    smoke(args.tree, args.work, args.timeout)
