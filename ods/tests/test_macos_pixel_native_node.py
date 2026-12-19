import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import platform
import tarfile
from types import SimpleNamespace

import pytest


SPEC = importlib.util.spec_from_file_location('native_node',
    Path(__file__).resolve().parents[1] / 'installers/macos/lib/pixel-native-node.py')
native = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(native)
NODE_ARCHES = {'arm64': 'arm64', 'x86_64': 'x64'}


@pytest.fixture(autouse=True)
def native_process(monkeypatch):
    """Tests choose platform.machine(); never consult the real Rosetta probe."""
    monkeypatch.setattr(native.arch, 'translated', lambda: False)


def test_pins_cover_exactly_the_supported_architectures():
    assert set(native.PINS) == {'arm64', 'x64'}
    for pins in native.PINS.values():
        assert set(pins) == {'archive', 'node'}
        assert all(len(value) == 64 and int(value, 16) >= 0 for value in pins.values())
    # Apple Silicon pins are unchanged; Intel pins are distinct official builds.
    assert native.PINS['arm64'] == {
        'archive': '6239d4cf92d864487ec8cd3615038f7b67e7f58b77b21cd2f09ea9fbd68065fe',
        'node': 'e4b5a3af0e05c75de2eae013904145f40fe7fc2a6e6f17510128bf45cca4e79b'}
    assert native.PINS['x64'] == {
        'archive': '0ae5a24c24bb7d015cd816c5036b3f90f2945aa872fcf54e58da054753b3a299',
        'node': '7abcf39bd37ab251015337ff75304d7555f0d8e88c6e0fbf04bce8ce34636f49'}


@pytest.mark.parametrize('machine', sorted(NODE_ARCHES))
@pytest.mark.parametrize('fault', [None, 'archive', 'binary', 'oversize', 'signature',
                                   'external-library', 'identity', 'other-arch-member'])
def test_pinned_standalone_node_is_verified_before_bundle_use(tmp_path, monkeypatch, fault, machine):
    monkeypatch.setattr(platform, 'machine', lambda: machine)
    node_arch = NODE_ARCHES[machine]
    other_arch = 'x64' if node_arch == 'arm64' else 'arm64'
    binary = b'fixture standalone node executable'
    package = io.BytesIO()
    with tarfile.open(fileobj=package, mode='w:xz') as archive:
        member_arch = other_arch if fault == 'other-arch-member' else node_arch
        member = tarfile.TarInfo('node-v' + native.VERSION + '-darwin-' + member_arch + '/bin/node')
        member.mode = 0o755
        member.size = len(binary)
        archive.addfile(member, io.BytesIO(binary))
    body = package.getvalue()
    pins = {'archive': hashlib.sha256(body).hexdigest() if fault != 'archive' else '0' * 64,
            'node': hashlib.sha256(binary).hexdigest() if fault != 'binary' else '0' * 64}
    # Only this host's pin set is ever consulted.
    monkeypatch.setattr(native, 'PINS', {node_arch: pins, other_arch: {'archive': '1' * 64, 'node': '1' * 64}})
    if fault == 'oversize': monkeypatch.setattr(native, 'MAX_ARCHIVE', 8)
    urls = []
    def opener(url, **kwargs):
        urls.append(url)
        return io.BytesIO(body)
    monkeypatch.setattr(native.urllib.request, 'build_opener',
                        lambda *args: SimpleNamespace(open=opener))
    commands = []
    def run(args, **kwargs):
        commands.append(args)
        if args[0] == '/usr/bin/codesign':
            return SimpleNamespace(returncode=1 if fault == 'signature' else 0, stdout='', stderr='')
        if args[0] == '/usr/bin/otool':
            library = '/opt/homebrew/lib/libnode.dylib' if fault == 'external-library' else '/usr/lib/libSystem.B.dylib'
            return SimpleNamespace(returncode=0, stdout='node:\n\t' + library + ' (compatibility version 1.0.0)\n', stderr='')
        assert args[0] == str(tmp_path / 'node')
        identity = {'platform': 'darwin', 'arch': other_arch if fault == 'identity' else node_arch,
                    'version': 'v' + native.VERSION}
        return SimpleNamespace(returncode=0, stdout=json.dumps(identity), stderr='')
    monkeypatch.setattr(native.subprocess, 'run', run)
    if fault:
        with pytest.raises(native.NodeAcquisitionError): native.acquire(tmp_path, minimum_major=22)
    else:
        assert native.acquire(tmp_path, minimum_major=22) == tmp_path / 'node'
        assert (tmp_path / 'node').read_bytes() == binary
        if os.name != 'nt':
            assert (tmp_path / 'node').stat().st_mode & 0o777 == 0o755
        assert [item[0] for item in commands] == ['/usr/bin/codesign', '/usr/bin/otool',
                                                    str(tmp_path / 'node')]
    assert urls == ['https://nodejs.org/dist/v' + native.VERSION + '/node-v' + native.VERSION
                    + '-darwin-' + node_arch + '.tar.xz']


@pytest.mark.parametrize('machine,translated', [('i386', False), ('aarch64', False), ('ppc64', False),
                                                ('', False), ('x86_64', True)])
def test_unsupported_or_translated_host_fails_closed_before_download(tmp_path, monkeypatch,
                                                                     machine, translated):
    monkeypatch.setattr(platform, 'machine', lambda: machine)
    monkeypatch.setattr(native.arch, 'translated', lambda: translated)
    monkeypatch.setattr(native.urllib.request, 'build_opener',
                        lambda *args: pytest.fail('unsupported host must not download'))
    with pytest.raises(native.NodeAcquisitionError, match='^standalone-node-identity-mismatch$'):
        native.acquire(tmp_path, minimum_major=22)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize('fault', [None, 'traversal', 'symlink', 'oversize', 'missing-cli'])
def test_standalone_tools_extract_only_npm_beside_the_verified_node(tmp_path, monkeypatch, fault):
    monkeypatch.setattr(platform, 'machine', lambda: 'x86_64')
    stem = 'node-v' + native.VERSION + '-darwin-x64'
    binary = b'fixture standalone node executable'
    package = io.BytesIO()
    with tarfile.open(fileobj=package, mode='w:xz') as archive:
        def add(name, body, mode=0o644):
            member = tarfile.TarInfo(stem + '/' + name)
            member.mode, member.size = mode, len(body)
            archive.addfile(member, io.BytesIO(body))
        add('bin/node', binary, 0o755)
        add('include/node/node.h', b'not needed')
        add('lib/node_modules/npm/package.json', b'{}')
        if fault != 'missing-cli':
            add('lib/node_modules/npm/bin/npm-cli.js', b'#!/usr/bin/env node\n', 0o755)
        if fault == 'traversal':
            add('lib/node_modules/npm/../../../escaped', b'x')
        if fault == 'symlink':
            link = tarfile.TarInfo(stem + '/lib/node_modules/npm/link')
            link.type, link.linkname = tarfile.SYMTYPE, '/etc/passwd'
            archive.addfile(link)
    body = package.getvalue()
    monkeypatch.setattr(native, 'PINS', {'x64': {'archive': hashlib.sha256(body).hexdigest(),
                                                 'node': hashlib.sha256(binary).hexdigest()}})
    if fault == 'oversize': monkeypatch.setattr(native, 'MAX_NPM', 4)
    monkeypatch.setattr(native.urllib.request, 'build_opener',
                        lambda *args: SimpleNamespace(open=lambda url, **kwargs: io.BytesIO(body)))
    def run(args, **kwargs):
        if args[0] == '/usr/bin/otool':
            return SimpleNamespace(returncode=0, stdout='node:\n\t/usr/lib/libSystem.B.dylib (x)\n', stderr='')
        return SimpleNamespace(returncode=0, stderr='', stdout=json.dumps(
            {'platform': 'darwin', 'arch': 'x64', 'version': 'v' + native.VERSION}))
    monkeypatch.setattr(native.subprocess, 'run', run)
    if fault:
        with pytest.raises(native.NodeAcquisitionError): native.acquire_tools(tmp_path)
        assert not (tmp_path.parent / 'escaped').exists()
        return
    node, npm = native.acquire_tools(tmp_path)
    assert node == tmp_path / 'node'
    assert npm == tmp_path / 'lib/node_modules/npm/bin/npm-cli.js'
    assert npm.stat().st_mode & 0o777 == 0o755
    assert (tmp_path / 'lib/node_modules/npm/package.json').stat().st_mode & 0o777 == 0o644
    assert not (tmp_path / 'include').exists()
    assert not (tmp_path / (stem + '.tar.xz')).exists()


def test_standalone_node_rejects_newer_runtime_requirement(tmp_path):
    with pytest.raises(native.NodeAcquisitionError, match='below-release-minimum'):
        native.acquire(tmp_path, minimum_major=26)


def test_standalone_node_refuses_redirect():
    with pytest.raises(native.NodeAcquisitionError, match='redirect-refused'):
        native.NoRedirect().redirect_request(None, None, 302, '', {}, 'https://example.test')
