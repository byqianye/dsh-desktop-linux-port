import io
import runpy
import json
import plistlib
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / 'scripts/runtime-inputs.py'
RUNTIME_INPUTS = runpy.run_path(str(HELPER))
NATIVE_SPECS = (
    ('sharp-linux-{arch}.tgz', 'sharp', '@img/sharp-linux-{arch}', '0.35.5'),
    ('sharp-libvips-linux-{arch}.tgz', 'sharp', '@img/sharp-libvips-linux-{arch}', '1.3.4'),
    ('koffi-linux-{arch}.tgz', 'koffi', '@koromix/koffi-linux-{arch}', '3.1.1'),
    ('sherpa-onnx-linux-{arch}.tgz', 'sherpa-onnx-node', 'sherpa-onnx-linux-{arch}', '1.13.8'),
    ('ARB-linux-{arch}.tgz', 'node-addon-require-builtin', 'node-addon-require-builtin-linux-{arch}-gnu', '0.1.10'),
    ('ripgrep-linux-{arch}.tgz', '@vscode/ripgrep', '@vscode/ripgrep-linux-{arch}', '1.18.0'),
    ('nas-linux-{arch}.tgz', '@deepseek-ai/node-addon-system', '@deepseek-ai/node-addon-system-linux-{arch}', '0.1.2'),
    ('libreoffice-kit-linux-{arch}-glibc.tgz', '@deepseek-ai/libreoffice-kit', '@deepseek-ai/libreoffice-kit-linux-{arch}-glibc', '0.2.4'),
    ('node-pty.tgz', 'node-pty', None, '1.2.0-beta.15'),
)

def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))

def tar_package(path, name, version, include_pty=True):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps({'name': name, 'version': version}).encode()
    info = tarfile.TarInfo('package/package.json')
    info.size = len(data)
    with tarfile.open(path, 'w:gz') as archive:
        archive.addfile(info, io.BytesIO(data))
        if name == 'node-pty' and include_pty:
            payload = b'fixture'
            info = tarfile.TarInfo('package/prebuilds/linux-x64/pty.node')
            info.size = len(payload)
            archive.addfile(info, io.BytesIO(payload))

def node_archive(path, version='24.22.3', arch='x64'):
    path.parent.mkdir(parents=True, exist_ok=True)
    script = f"#!/bin/sh\nprintf 'v{version}\\n'\n".encode()
    info = tarfile.TarInfo(f'node-v{version}-linux-{arch}/bin/node')
    info.mode = 0o755
    info.size = len(script)
    with tarfile.open(path, 'w:xz') as archive:
        archive.addfile(info, io.BytesIO(script))

class RuntimeInputsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.resources = self.root / 'DeepSeek Harness.app/Contents/Resources'
        self.official_primary = self.resources / 'runtime/primary-runtime'
        self.runtime = {
            'desktopVersion': '0.3.0-rc.1', 'platform': 'darwin', 'arch': 'arm64',
            'python': '3.12.14', 'node': '24.22.3', 'pnpm': '11.28.5',
            'pythonPackages': {'pypdf': '6.21.4'},
        }
        write_json(self.official_primary / 'runtime.json', self.runtime)
        plist = self.resources.parent / 'Frameworks/Electron Framework.framework/Versions/A/Resources/Info.plist'
        plist.parent.mkdir(parents=True)
        plist.write_bytes(plistlib.dumps({'CFBundleVersion': '44.11.5'}))

    def tearDown(self):
        self.temp.cleanup()

    def run_cli(self, *args):
        return subprocess.run(['python3', str(HELPER), *map(str, args)],
                              text=True, capture_output=True, timeout=20)

    def test_semver_prerelease_numeric_identifiers_use_numeric_order(self):
        satisfies = RUNTIME_INPUTS['satisfies']

        self.assertTrue(satisfies('1.0.0-rc.10', '>=1.0.0-rc.2 <1.0.0'))
        self.assertFalse(satisfies('1.0.0-rc.2', '>=1.0.0-rc.10 <1.0.0'))

    def make_cache(self, arb_version='0.1.10', electron_version='44.11.5', node_version='24.22.3', node_pty_prebuild=True):
        cache = self.root / 'dl'
        native = cache / 'linux-x64'
        native.mkdir(parents=True)
        with zipfile.ZipFile(cache / 'electron-44.11.5-linux-x64.zip', 'w') as archive:
            archive.writestr('version', electron_version)
        node_archive(cache / 'node-v24.22.3-linux-x64.tar.xz', version=node_version)
        app = self.root / 'app'
        app_manifests = {}
        for filename, requester, dependency, version in NATIVE_SPECS:
            package_version = arb_version if filename.startswith('ARB-') else version
            if dependency is None:
                manifest = {'name': requester, 'version': version}
                package_name = requester
            else:
                package_name = dependency.format(arch='x64')
                manifest = {'name': requester, 'optionalDependencies': {package_name: version}}
            if dependency is not None:
                existing = app_manifests.setdefault(requester, {
                    'name': requester, 'optionalDependencies': {},
                })
                existing['optionalDependencies'][package_name] = version
            else:
                app_manifests[requester] = manifest
            tar_package(native / filename.format(arch='x64'), package_name, package_version,
                        include_pty=node_pty_prebuild)
        for requester, manifest in app_manifests.items():
            write_json(app / 'dsh/node_modules' / Path(*requester.split('/')) / 'package.json', manifest)
        return cache, app

    def test_inspect_release_reads_electron_bundle_and_runtime_manifest(self):
        result = self.run_cli('inspect-release', '--resources', self.resources)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {
            'desktop': '0.3.0-rc.1', 'electron': '44.11.5', 'node': '24.22.3',
            'python': '3.12.14', 'pnpm': '11.28.5',
        })

    def test_verify_cache_rejects_electron_zip_version_mismatch(self):
        cache, app = self.make_cache(electron_version='44.10.0')
        result = self.run_cli('verify-cache', '--resources', self.resources,
                              '--app-tree', app, '--cache-dir', cache, '--arch', 'x64')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Electron version mismatch', result.stderr)
        self.assertIn('44.11.5', result.stderr)
        self.assertIn('44.10.0', result.stderr)

    def test_verify_cache_rejects_node_archive_version_mismatch(self):
        cache, app = self.make_cache(node_version='24.21.0')
        result = self.run_cli('verify-cache', '--resources', self.resources,
                              '--app-tree', app, '--cache-dir', cache, '--arch', 'x64')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Node version mismatch', result.stderr)
        self.assertIn('24.22.3', result.stderr)
        self.assertIn('24.21.0', result.stderr)

    def test_verify_cache_rejects_stale_archive_even_when_all_archives_exist(self):
        cache, app = self.make_cache(arb_version='0.1.9')
        result = self.run_cli('verify-cache', '--resources', self.resources,
                              '--app-tree', app, '--cache-dir', cache, '--arch', 'x64')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('ARB-linux-x64.tgz', result.stderr)
        self.assertIn('0.1.10', result.stderr)
        self.assertIn('0.1.9', result.stderr)

    def test_verify_cache_accepts_declared_semver_ranges(self):
        cache, app = self.make_cache()
        sherpa = app / 'dsh/node_modules/sherpa-onnx-node/package.json'
        manifest = json.loads(sherpa.read_text())
        manifest['optionalDependencies']['sherpa-onnx-linux-x64'] = '^1.13.8'
        write_json(sherpa, manifest)
        system = app / 'dsh/node_modules/@deepseek-ai/node-addon-system/package.json'
        manifest = json.loads(system.read_text())
        manifest['optionalDependencies']['@deepseek-ai/node-addon-system-linux-x64'] = '~0.1.2'
        write_json(system, manifest)
        result = self.run_cli('verify-cache', '--resources', self.resources,
                              '--app-tree', app, '--cache-dir', cache, '--arch', 'x64')
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_verify_cache_rejects_node_pty_without_linux_prebuild(self):
        cache, app = self.make_cache(node_pty_prebuild=False)
        result = self.run_cli('verify-cache', '--resources', self.resources,
                              '--app-tree', app, '--cache-dir', cache, '--arch', 'x64')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('node-pty', result.stderr)
        self.assertIn('linux-x64', result.stderr)

    def test_prepare_runtime_updates_node_and_pypdf_without_copying_darwin_runtime(self):
        linux = self.root / 'linux-primary'
        write_json(linux / 'runtime.json', {
            'desktopVersion': '0.2.2-rc.5', 'platform': 'linux', 'arch': 'x64',
            'python': '3.12.14', 'node': '24.21.0', 'pnpm': '11.28.5', 'pythonPackages': {},
        })
        official_site = self.official_primary / 'dependencies/python/lib/python3.12/site-packages'
        package = official_site / 'pypdf'
        package.mkdir(parents=True)
        (package / '__init__.py').write_text("__version__ = '6.21.4'\n")
        dist = official_site / 'pypdf-6.21.4.dist-info'
        dist.mkdir()
        (dist / 'METADATA').write_text('Name: pypdf\nVersion: 6.21.4\n')
        archive = self.root / 'node-v24.22.3-linux-x64.tar.xz'
        node_archive(archive)
        target = self.root / 'target-primary'
        result = self.run_cli('prepare-runtime', '--official-primary', self.official_primary,
                              '--linux-primary', linux, '--target', target,
                              '--node-archive', archive, '--app-version', '0.3.0-rc.1', '--arch', 'x64')
        self.assertEqual(result.returncode, 0, result.stderr)
        updated = json.loads((target / 'runtime.json').read_text())
        self.assertEqual((updated['desktopVersion'], updated['platform'], updated['arch']),
                         ('0.3.0-rc.1', 'linux', 'x64'))
        self.assertEqual(updated['node'], '24.22.3')
        self.assertEqual(updated['pythonPackages']['pypdf'], '6.21.4')
        site = target / 'dependencies/python/lib/python3.12/site-packages'
        self.assertTrue((site / 'pypdf/__init__.py').is_file())
        self.assertTrue((site / 'pypdf-6.21.4.dist-info/METADATA').is_file())
        self.assertEqual(subprocess.check_output([str(target / 'dependencies/node/bin/node'), '--version'],
                                                 text=True).strip(), 'v24.22.3')
        self.assertFalse(any(target.rglob('config-3.12-darwin')))

    def test_prepare_runtime_rejects_python_mismatch(self):
        linux = self.root / 'linux-primary'
        write_json(linux / 'runtime.json', {
            'python': '3.11.9', 'node': '24.21.0', 'pnpm': '11.28.5', 'pythonPackages': {},
        })
        archive = self.root / 'node-v24.22.3-linux-x64.tar.xz'
        node_archive(archive)
        result = self.run_cli('prepare-runtime', '--official-primary', self.official_primary,
                              '--linux-primary', linux, '--target', self.root / 'target-primary',
                              '--node-archive', archive, '--app-version', '0.3.0-rc.1', '--arch', 'x64')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('python version mismatch', result.stderr.lower())

    def test_prepare_runtime_rejects_pnpm_mismatch(self):
        linux = self.root / 'linux-primary'
        write_json(linux / 'runtime.json', {
            'python': '3.12.14', 'node': '24.21.0', 'pnpm': '11.28.4', 'pythonPackages': {},
        })
        archive = self.root / 'node-v24.22.3-linux-x64.tar.xz'
        node_archive(archive)
        result = self.run_cli('prepare-runtime', '--official-primary', self.official_primary,
                              '--linux-primary', linux, '--target', self.root / 'target-primary',
                              '--node-archive', archive, '--app-version', '0.3.0-rc.1', '--arch', 'x64')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('pnpm version mismatch', result.stderr.lower())

if __name__ == '__main__':
    unittest.main()
