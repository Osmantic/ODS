"""Acquire the pinned, self-contained Node executable for protected Pixel bundles.

Homebrew's node may link to an owner-writable libnode outside the protected
bundle. It is suitable for npm preparation, but not for the published gateway.
"""

import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import tarfile
import urllib.request


ARCH_SPEC = importlib.util.spec_from_file_location('native_node_arch',
    Path(__file__).with_name('pixel-native-arch.py'))
arch = importlib.util.module_from_spec(ARCH_SPEC)
ARCH_SPEC.loader.exec_module(arch)

VERSION = '24.21.0'
# Node process.arch -> pinned digests of node-v<VERSION>-darwin-<arch>.tar.xz
# (from nodejs.org/dist/v24.21.0/SHASUMS256.txt) and of the extracted
# node-v<VERSION>-darwin-<arch>/bin/node from that verified archive.
PINS = {
    'arm64': {
        'archive': '6239d4cf92d864487ec8cd3615038f7b67e7f58b77b21cd2f09ea9fbd68065fe',
        'node': 'e4b5a3af0e05c75de2eae013904145f40fe7fc2a6e6f17510128bf45cca4e79b',
    },
    'x64': {
        'archive': '0ae5a24c24bb7d015cd816c5036b3f90f2945aa872fcf54e58da054753b3a299',
        'node': '7abcf39bd37ab251015337ff75304d7555f0d8e88c6e0fbf04bce8ce34636f49',
    },
}
MAX_ARCHIVE = 64 * 1024 * 1024
MAX_NODE = 160 * 1024 * 1024
MAX_NPM = 64 * 1024 * 1024


class NodeAcquisitionError(ValueError):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise NodeAcquisitionError('standalone-node-redirect-refused')


def _checked_run(args, *, timeout=30):
    try:
        result = subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.SubprocessError) as error:
        raise NodeAcquisitionError('standalone-node-verification-failed') from error
    if result.returncode:
        raise NodeAcquisitionError('standalone-node-verification-failed')
    return result.stdout.strip()


def acquire(destination, *, minimum_major):
    """Return a verified node file inside an existing private staging directory."""
    destination = Path(destination).resolve(strict=True)
    if not destination.is_dir() or os.path.lexists(destination / 'node'):
        raise NodeAcquisitionError('new-standalone-node-destination-required')
    if type(minimum_major) is not int or minimum_major > 24:
        raise NodeAcquisitionError('pinned-node-below-release-minimum')
    try:
        node_arch = arch.host_target().node_arch
        pins = PINS[node_arch]
    except (ValueError, KeyError) as error:
        raise NodeAcquisitionError('standalone-node-identity-mismatch') from error
    stem = 'node-v' + VERSION + '-darwin-' + node_arch
    archive_name = stem + '.tar.xz'
    archive_url = 'https://nodejs.org/dist/v' + VERSION + '/' + archive_name
    archive = destination / archive_name
    digest = hashlib.sha256()
    count = 0
    try:
        opener = urllib.request.build_opener(NoRedirect())
        with opener.open(archive_url, timeout=60) as response, archive.open('xb') as output:
            for block in iter(lambda: response.read(1024 * 1024), b''):
                count += len(block)
                if count > MAX_ARCHIVE:
                    raise NodeAcquisitionError('standalone-node-archive-too-large')
                digest.update(block)
                output.write(block)
            output.flush()
            os.fsync(output.fileno())
    except (OSError, urllib.request.URLError) as error:
        raise NodeAcquisitionError('standalone-node-download-failed') from error
    if digest.hexdigest() != pins['archive']:
        raise NodeAcquisitionError('standalone-node-archive-digest-mismatch')
    node = destination / 'node'
    try:
        with tarfile.open(archive, 'r:xz') as package:
            member = package.getmember(stem + '/bin/node')
            if not member.isfile() or not 0 < member.size <= MAX_NODE:
                raise NodeAcquisitionError('invalid-standalone-node-member')
            stream = package.extractfile(member)
            if stream is None:
                raise NodeAcquisitionError('invalid-standalone-node-member')
            binary_digest = hashlib.sha256()
            with stream, node.open('xb') as output:
                for block in iter(lambda: stream.read(1024 * 1024), b''):
                    binary_digest.update(block)
                    output.write(block)
                output.flush()
                os.fsync(output.fileno())
    except (tarfile.TarError, KeyError, OSError) as error:
        raise NodeAcquisitionError('invalid-standalone-node-archive') from error
    if binary_digest.hexdigest() != pins['node']:
        raise NodeAcquisitionError('standalone-node-binary-digest-mismatch')
    node.chmod(0o755)
    _checked_run(['/usr/bin/codesign', '--verify', '--strict', str(node)])
    dependencies = _checked_run(['/usr/bin/otool', '-L', str(node)]).splitlines()
    libraries = [line.strip().split(' (', 1)[0] for line in dependencies[1:]]
    if not libraries or any(not library.startswith(('/usr/lib/', '/System/Library/'))
                            for library in libraries):
        raise NodeAcquisitionError('standalone-node-external-library-refused')
    identity = json.loads(_checked_run([str(node), '-p',
        'JSON.stringify({platform:process.platform,arch:process.arch,version:process.version})']))
    if identity != {'platform': 'darwin', 'arch': node_arch, 'version': 'v' + VERSION}:
        raise NodeAcquisitionError('standalone-node-identity-mismatch')
    return node


def acquire_tools(destination):
    """Return verified (node, npm-cli.js) from the pinned archive, for npm preparation.

    The tree keeps the layout npm expects, and the archive is dropped once used.
    """
    destination = Path(destination).resolve(strict=True)
    node = acquire(destination, minimum_major=22)
    stem = 'node-v' + VERSION + '-darwin-' + arch.host_target().node_arch
    archive = destination / (stem + '.tar.xz')
    prefix = stem + '/lib/node_modules/npm/'
    root = destination / 'lib/node_modules/npm'
    total = 0
    try:
        with tarfile.open(archive, 'r:xz') as package:
            for member in package:
                if not member.name.startswith(prefix):
                    continue
                relative = PurePosixPath(member.name[len(prefix):])
                if relative.is_absolute() or '..' in relative.parts:
                    raise NodeAcquisitionError('invalid-standalone-npm-member')
                target = root.joinpath(*relative.parts)
                if member.isdir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                total += member.size
                if not member.isfile() or total > MAX_NPM:
                    raise NodeAcquisitionError('invalid-standalone-npm-member')
                target.parent.mkdir(parents=True, exist_ok=True)
                stream = package.extractfile(member)
                if stream is None:
                    raise NodeAcquisitionError('invalid-standalone-npm-member')
                with stream, target.open('xb') as output:
                    shutil.copyfileobj(stream, output)
                target.chmod(0o755 if member.mode & 0o111 else 0o644)
    except (tarfile.TarError, OSError) as error:
        raise NodeAcquisitionError('invalid-standalone-node-archive') from error
    npm = root / 'bin/npm-cli.js'
    if not npm.is_file() or not os.access(npm, os.X_OK):
        raise NodeAcquisitionError('invalid-standalone-npm-member')
    archive.unlink()
    return node, npm
