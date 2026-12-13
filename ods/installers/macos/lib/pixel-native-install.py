"""Connect the macOS installer's resolved base stack to initial native Pixel setup."""
import argparse
from contextlib import contextmanager
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
DEFAULT_REF = '3d2acd8f22a53d28b36b7e6ee017bb3143dc428b'
INGRESS_IMAGE = 'node:24-bookworm-slim'
PINNED_NODE_TOOLS = 'data/pixel-native-tools'
FRAGMENTS = ('extensions/services/pixel-model-relay/compose.yaml.disabled',
    'extensions/services/pixel-edge/compose.yaml.disabled',
    'installers/macos/pixel-native.compose.yaml.disabled')
NATIVE_RESIDUE_PATHS = tuple(Path(value) for value in (
    '/private/var/lib/ods-pixel-native-config',
    '/private/var/lib/ods-pixel-access-probes',
    '/private/var/lib/ods-pixel-manager',
    '/private/var/lib/ods-pixel-artifact-promoter',
    '/private/var/lib/pixel-ops-broker',
    '/private/var/run/ods-pixel-access',
    '/usr/local/libexec/ods-pixel-access',
    '/usr/local/libexec/ods-pixel-services',
    '/usr/local/libexec/ods-pixel-runtimes',
    *(f'/private/etc/ods/{name}' for name in (
        'pixel-access.json', 'pixel-access-relay.key', 'pixel-gateway.sb',
        'pixel-gateway.full-access.sb', 'pixel-gateway.sandboxed.sb',
        'pixel-access-relay.sb')),
    *(f'/Library/LaunchDaemons/com.ods.pixel-{name}.plist' for name in (
        'native-gateway', 'access', 'access-relay', 'native-manager',
        'native-promoter', 'native-operations')),
))
RETAINED_OPS_HOME = Path('/private/var/lib/pixel-ops-broker')
ERROR_GUIDANCE = {
    # The code name is historical: it now covers native Apple Silicon (arm64)
    # and Intel (x86_64) Macs, and still rejects sudo, Rosetta and other hosts.
    'native-apple-silicon-owner-required':
        'Run as the signed-in owner on an Apple Silicon or Intel Mac (natively, not under Rosetta), not with sudo.',
    'existing-native-pixel-requires-migration-or-recovery':
        'Existing native Pixel state was found. This initial-install path cannot migrate or resume it; leave it intact.',
    'native-node-or-homebrew-required': 'Install native Node.js 22+ with npm, or Homebrew for automatic Node setup.',
    'local-docker-socket-required': 'Select a local Docker Desktop Unix-socket context.',
    'native-identity-authorization-required':
        'Could not authorize the retained Pixel identity check. Run sudo -v and rerun this installer in the same terminal, or use the interactive installer in a terminal. Keep Pixel state intact.',
    'native-identity-verification-unavailable':
        'Could not complete the privileged Pixel identity check. Check sudo and system Python availability, then retry. Keep Pixel state intact.',
    'native-compose-health-timeout':
        'The native Docker services did not all become healthy: pixel-native-ingress, '
        'pixel-workspace-preview, pixel-edge. Check their State/Health and the private '
        'activation receipt. A ready gateway alone is not sufficient. Keep Pixel state '
        'intact; do not reset receipts or repeat activation automatically.',
    'compose-security-policy-missing':
        'The shared Compose policy could not be loaded. Check the installed '
        'scripts/compose-cache-policy.py and the private activation receipt. Keep Pixel '
        'state intact; do not reset receipts or repeat activation automatically.',
    'native-sandbox-build-failed':
        'Pixel could not build its agent sandbox image. The build downloads Debian packages '
        'from deb.debian.org and the pinned Node.js runtime from nodejs.org. Check that this Mac '
        'can reach both and that Docker has free disk space, then run the installer or update again. '
        'Keep Pixel state intact. Need help? https://discord.gg/4ntNp9MAwC',
    'native-sandbox-execution-proof-failed':
        'The agent sandbox image failed its offline check: workspace write, the pinned Node.js for '
        "this Mac's Linux platform (linux/arm64 on Apple Silicon, linux/amd64 on Intel), and no npm, "
        'npx or corepack. Check that Docker runs images for that platform, remove '
        'the ods-pixel-native-sandbox image for this Pixel version (docker image ls '
        'ods-pixel-native-sandbox), then run the installer or update again. Keep Pixel state intact. '
        'Need help? https://discord.gg/4ntNp9MAwC',
    'invalid-sandbox-node-runtime':
        'The selected Pixel source does not pin the Node.js runtime this ODS version expects in the '
        'agent sandbox. Use the Pixel source bundled with ODS (leave PIXEL_SOURCE_REF unset), then '
        'run the installer or update again. Keep Pixel state intact. '
        'Need help? https://discord.gg/4ntNp9MAwC',
    'retained-pixel-identity-rejected':
        'The retained _ods_pixel_ops account did not pass the identity-only check; the reason is shown above. '
        'For operations-identity-process-active or operations-home-not-empty-or-owned, macOS per-user agents '
        'for that account are usually running and writing Library/ into its home: stop them with '
        'sudo launchctl bootout user/$(id -u _ods_pixel_ops). Its home /private/var/lib/pixel-ops-broker '
        'must be empty for an identity-only reinstall. Keep other Pixel state intact.',
}
REJECTION_PREFIX = 'Native Pixel Operations identity verification rejected'

# These labels and instructions are static. Exception messages, paths and
# subprocess output remain private, including failures before receipts exist.
INSTALL_PHASE_GUIDANCE = {
    'installation-inputs': 'Check the selected installation and Compose files.',
    'docker-context': 'Check that the selected local Docker CLI and context are available.',
    'base-compose-config': 'Check that Docker Compose can resolve the selected base stack.',
    'native-node-tools': 'Check native Node.js, npm and Homebrew availability.',
    'ingress-image-download': 'Check Docker image-download connectivity and available disk space.',
    'ingress-image-inspect': "Check that the downloaded ingress image is available for this Mac's Linux "
        'platform (linux/arm64 on Apple Silicon, linux/amd64 on Intel).',
    'ingress-runtime-probe': 'Check that Docker can run the downloaded ingress image.',
    'native-preparation': 'Keep any native Pixel state and preparation receipts that were created.',
    'native-activation': 'Keep native Pixel state and its preparation/activation receipts intact.',
}
PREPARATION_PHASES = frozenset(('native-preparation', 'native-activation'))


@contextmanager
def installation_phase(name):
    if name not in INSTALL_PHASE_GUIDANCE:
        raise ValueError('unknown-native-installation-phase')
    try:
        yield
    except (ValueError, OSError, KeyError, subprocess.SubprocessError) as error:
        # Retain the original exception, including typed health diagnostics.
        # Only the exact static phase label can cross main's output boundary.
        setattr(error, '_ods_install_phase', name)
        raise


def helper(name):
    spec = importlib.util.spec_from_file_location('native_install_' + name,
        HERE / ('pixel-native-' + name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_ARCH = None


def native_arch():
    """Load the shared host-architecture map on first use.

    Lazy, because the Compose resolver imports this module for FRAGMENTS
    without needing the rest of the native installer beside it.
    """
    global _ARCH
    if _ARCH is None:
        _ARCH = helper('arch')
    return _ARCH


def host_target():
    """Return this Mac's native (node_arch, docker_platform, image_arch)."""
    try:
        return native_arch().host_target()
    except ValueError as error:
        raise ValueError('native-apple-silicon-owner-required') from error


def command(args, *, env=None, timeout=60):
    result = subprocess.run([str(arg) for arg in args], env=env,
        capture_output=True, text=True, timeout=timeout, check=False)
    if result.returncode:
        raise ValueError('native-installer-command-failed')
    return result.stdout.strip()


def controlling_terminal():
    """Report whether sudo can prompt on this process's controlling terminal.

    sudo reads passwords from /dev/tty, never stdin, so the documented
    `curl ... | bash` installer can still prompt although stdin is the pipe.
    """
    try:
        fd = os.open('/dev/tty', os.O_RDWR | os.O_NOCTTY)
    except OSError:
        return False
    os.close(fd)
    return True


def retained_identity_only(*, empty_home=False, prompt_for_sudo=False):
    """Ask the root-owned account helper to prove an identity-only reinstall."""
    try:
        # The post-Docker re-check can outlive the sudo ticket from the
        # preflight. With a terminal, let sudo prompt again instead of failing.
        # Diagnostics are piped through tee by the installer; neither stdin
        # nor stderr needs to be a TTY for sudo to use /dev/tty.
        interactive = prompt_for_sudo and controlling_terminal()
        result = subprocess.run(['/usr/bin/sudo', *([] if interactive else ['-n']), '/usr/bin/python3',
            str(HERE / 'pixel-native-ops-account.py'),
            '--verify-empty-home-only' if empty_home else '--verify-identity-only'],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=None if interactive else subprocess.PIPE, timeout=60, check=False)
    except (OSError, subprocess.SubprocessError) as error:
        raise ValueError('native-identity-verification-unavailable') from error
    if result.returncode == os.EX_DATAERR:
        # An interactive run already showed the helper's stderr; otherwise
        # relay its one-line rejection so the reason code is not lost.
        if result.stderr:
            for line in result.stderr.decode('utf-8', 'replace').splitlines():
                if line.startswith(REJECTION_PREFIX):
                    print(line, file=sys.stderr)
        return False
    if result.returncode:
        raise ValueError('native-identity-authorization-required')
    return True


def preflight(install_dir, *, prompt_for_sudo=False):
    if sys.platform != 'darwin' or os.geteuid() == 0:
        raise ValueError('native-apple-silicon-owner-required')
    host_target()
    install_dir = Path(install_dir)
    if not install_dir.is_absolute():
        raise ValueError('absolute-ods-installation-required')
    # The one exception is a verified identity-only service-account home. macOS
    # System Policy can prohibit unlinking that home even after its contents are
    # retired; the root helper proves it is empty, owned and has no live jobs.
    retained_home = os.path.lexists(RETAINED_OPS_HOME)
    for path in (install_dir / 'data/pixel-native', *NATIVE_RESIDUE_PATHS):
        if path == RETAINED_OPS_HOME:
            continue
        if os.path.lexists(path):
            raise ValueError('existing-native-pixel-requires-migration-or-recovery')
    retained_identity = os.path.lexists('/private/var/lib/ods-pixel-access')
    if retained_home and not retained_identity:
        raise ValueError('existing-native-pixel-requires-migration-or-recovery')
    if retained_identity and not retained_identity_only(
            empty_home=retained_home, prompt_for_sudo=prompt_for_sudo):
        raise ValueError('retained-pixel-identity-rejected')
    return install_dir


def pinned_node_tools(install_dir):
    """Return node and npm from the pinned archive, kept inside the installation.

    Preparation records this Node's path, so it has to outlive this process.
    """
    tools = Path(install_dir) / PINNED_NODE_TOOLS
    if not tools.is_dir():
        tools.parent.mkdir(parents=True, exist_ok=True)
        staging = Path(tempfile.mkdtemp(prefix='.pixel-native-tools-', dir=tools.parent))
        try:
            helper('node').acquire_tools(staging)
            os.rename(staging, tools)
        except BaseException:
            shutil.rmtree(staging, ignore_errors=True)
            raise
    return tools / 'node', tools / 'lib/node_modules/npm/bin/npm-cli.js'


def node_tools(install_dir):
    node_arch = host_target().node_arch
    node, npm = shutil.which('node'), shutil.which('npm')
    def usable(node, npm):
        if not node or not npm:
            return False
        try:
            data = json.loads(command([node, '-p',
                'JSON.stringify({platform:process.platform,arch:process.arch,major:Number(process.versions.node.split(".")[0]),execPath:process.execPath})']))
            if data['platform'] != 'darwin' or data['arch'] != node_arch or data['major'] < 22:
                return False
            actual_node = Path(data['execPath']).resolve(strict=True)
            actual_npm = Path(npm).resolve(strict=True)
            if actual_npm.name == 'volta-shim':
                volta = shutil.which('volta')
                if not volta:
                    return False
                actual_npm = Path(command([volta, 'which', 'npm'])).resolve(strict=True)
            env = {**os.environ, 'PATH': str(actual_node.parent) + ':/usr/bin:/bin:/usr/sbin:/sbin'}
            if not re.fullmatch(r'\d+\.\d+\.\d+', command([actual_npm, '--version'], env=env)):
                return False
            return actual_node, actual_npm
        except (ValueError, OSError, KeyError, subprocess.SubprocessError):
            return False
    selected = usable(node, npm)
    if not selected:
        if node_arch == 'x64':
            # Homebrew has no node@24 bottle for Intel Macs: installing it compiles
            # Node and its dependencies from source, past the 30-minute limit below.
            node, npm = pinned_node_tools(install_dir)
        else:
            brew = shutil.which('brew')
            if not brew:
                raise ValueError('native-node-or-homebrew-required')
            command([brew, 'install', 'node@24'], timeout=1800)
            prefix = Path(command([brew, '--prefix', 'node@24']))
            node, npm = prefix / 'bin/node', prefix / 'bin/npm'
        selected = usable(node, npm)
        if not selected:
            raise ValueError('native-node-qualification-failed')
    return selected


def native_docker_binary(binary):
    resolved = Path(binary).resolve(strict=True)
    if str(resolved) != '/Applications/OrbStack.app/Contents/MacOS/xbin/docker-tools':
        return str(resolved)
    # OrbStack's multicall executable depends on argv[0], whereas the native
    # runtime deliberately binds canonical executable paths. Use a standalone
    # CLI without linking it globally or replacing the selected Docker engine.
    brew = shutil.which('brew')
    if not brew:
        raise ValueError('native-orbstack-standalone-docker-required')
    prefix = Path(command([brew, '--prefix', 'docker']))
    candidate = prefix / 'bin/docker'
    if not candidate.is_file():
        command([brew, 'install', '--formula', '--skip-link', 'docker'], timeout=1800)
        prefix = Path(command([brew, '--prefix', 'docker']))
        candidate = prefix / 'bin/docker'
    selected = str(candidate.resolve(strict=True))
    if (not re.fullmatch(r'/(?:opt/homebrew|usr/local)/Cellar/docker/[A-Za-z0-9._+-]+/bin/docker', selected)
            or not re.match(r'Docker version \d+\.', command([selected, '--version']))):
        raise ValueError('native-orbstack-standalone-docker-invalid')
    return selected


def install(*, install_dir, ods_source, compose_files, ref=DEFAULT_REF, prompt_for_sudo=False):
    with installation_phase('installation-inputs'):
        install_dir = preflight(install_dir, prompt_for_sudo=prompt_for_sudo).resolve(strict=True)
        target = host_target()
        if not re.fullmatch('[a-f0-9]{40}', ref):
            raise ValueError('exact-pixel-source-ref-required')
        paths = [Path(path).resolve(strict=True) for path in compose_files]
        if not paths or len(paths) != len(set(paths)):
            raise ValueError('resolved-base-compose-stack-required')
        for path in paths:
            if not path.is_file() or install_dir not in path.parents:
                raise ValueError('installed-compose-file-required')
        fragments = [install_dir / fragment for fragment in FRAGMENTS]
        if any(not path.is_file() or path in paths for path in fragments):
            raise ValueError('new-native-compose-fragments-required')
    with installation_phase('docker-context'):
        docker = shutil.which('docker')
        if not docker:
            raise ValueError('docker-required')
        docker = native_docker_binary(docker)
        endpoint = os.environ.get('DOCKER_HOST')
        if not endpoint:
            context = json.loads(command([docker, 'context', 'inspect']))
            endpoint = context[0]['Endpoints']['docker']['Host']
        if not endpoint.startswith('unix:///'):
            raise ValueError('local-docker-socket-required')
        socket = Path(endpoint[len('unix://'):]).resolve(strict=True)
    env = {**os.environ, 'DOCKER_HOST': 'unix://' + str(socket)}
    # DOCKER_CONTEXT takes precedence over DOCKER_HOST. Once the local socket
    # is selected, inherited context/TLS overrides must not redirect commands.
    for key in ('DOCKER_CONTEXT', 'DOCKER_TLS_VERIFY', 'DOCKER_CERT_PATH'):
        env.pop(key, None)
    base = [docker, 'compose', '--project-directory', str(install_dir), '--env-file', str(install_dir / '.env')]
    for path in paths:
        base.extend(['-f', str(path)])
    with installation_phase('base-compose-config'):
        stack = json.loads(command([*base, 'config', '--format', 'json'], env=env))
        project = stack.get('name', '')
        if not re.fullmatch('[a-z0-9][a-z0-9_-]{0,127}', project):
            raise ValueError('resolved-compose-project-required')
        if not {'dashboard-api', 'model-router'} <= set(stack.get('services', {})):
            raise ValueError('native-base-services-required')
    with installation_phase('native-node-tools'):
        node, npm = node_tools(install_dir)
    with installation_phase('ingress-image-download'):
        command([docker, 'pull', '--platform', target.docker_platform, INGRESS_IMAGE], env=env, timeout=600)
    with installation_phase('ingress-image-inspect'):
        images = json.loads(command([docker, 'image', 'inspect', INGRESS_IMAGE], env=env))
        if (len(images) != 1 or images[0].get('Architecture') != target.image_arch
                or images[0].get('Os') != 'linux'):
            raise ValueError('native-ingress-image-platform-mismatch')
        image = images[0]['Id']
        if not re.fullmatch('sha256:[a-f0-9]{64}', image):
            raise ValueError('native-ingress-image-id-required')
    with installation_phase('ingress-runtime-probe'):
        command([docker, 'run', '--rm', '--network', 'none', '--read-only', '--cap-drop', 'ALL',
            '--security-opt', 'no-new-privileges:true', '--user', str(os.getuid()) + ':' + str(os.getgid()),
            '--entrypoint', 'node', image, '-e',
            'if(process.platform!=="linux"||process.arch!==' + json.dumps(target.node_arch)
            + '||Number(process.versions.node.split(".")[0])<22)process.exit(1)'], env=env)
    with installation_phase('native-preparation'):
        root = install_dir / 'data/pixel-native'
        root.mkdir(mode=0o700)
        prepared = root / 'preparation'
        helper('prepare').prepare(ref=ref, node=node, npm=npm, destination=prepared,
            docker=docker, docker_socket=socket, ods_source=ods_source, ingress_image=image,
            compose_project=project, ingress_gid=os.getgid(),
            install_dir=install_dir, native_home=root / 'home')
    with installation_phase('native-activation'):
        helper('activate').activate(preparation=prepared, install_dir=install_dir, ods_source=ods_source,
            compose_files=[*paths, *fragments], configure_stack=True)
    return prepared


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--install-dir', required=True)
    parser.add_argument('--ods-source')
    parser.add_argument('--compose-file', action='append', default=[])
    parser.add_argument('--ref', default=DEFAULT_REF)
    parser.add_argument('--preflight-only', action='store_true')
    parser.add_argument('--prompt-for-sudo', action='store_true',
        help='Allow a terminal password prompt for retained-identity verification')
    args = parser.parse_args()
    try:
        if args.preflight_only:
            preflight(args.install_dir, prompt_for_sudo=args.prompt_for_sudo)
        else:
            if not args.ods_source:
                raise ValueError('ods-source-required')
            install(install_dir=args.install_dir, ods_source=args.ods_source, compose_files=args.compose_file,
                ref=args.ref, prompt_for_sudo=args.prompt_for_sudo)
    except (ValueError, OSError, KeyError, subprocess.SubprocessError) as error:
        # Only exact, static allowlist entries may cross this diagnostic boundary.
        # Unknown exception details may contain subprocess arguments or credentials.
        code = str(error) if isinstance(error, ValueError) else None
        guidance = ERROR_GUIDANCE.get(code,
            'Check prerequisites and private preparation/activation receipts; do not reset them.')
        if code in ERROR_GUIDANCE:
            guidance = '[' + code + '] ' + guidance
        phase = getattr(error, '_ods_install_phase', None)
        if isinstance(phase, str) and phase in INSTALL_PHASE_GUIDANCE:
            if code not in ERROR_GUIDANCE:
                guidance = INSTALL_PHASE_GUIDANCE[phase]
            guidance = '[phase:' + phase + '] ' + guidance
            if phase not in PREPARATION_PHASES:
                guidance += ' Native Pixel preparation has not started; its receipts may not exist yet.'
        if code == 'native-compose-health-timeout':
            detail = helper('compose').health_diagnostic(error)
            if detail:
                guidance += ' ' + detail
        print('Native Pixel installation stopped (' + type(error).__name__ + '). ' + guidance, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
