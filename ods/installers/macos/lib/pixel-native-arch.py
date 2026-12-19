"""Map this Mac's native CPU architecture to native Pixel's pinned targets.

Native Pixel runs a darwin Node executable on the host and linux images in the
local Docker engine. Both must match the host's own architecture: an Intel
Mac uses darwin-x64 Node and linux/amd64 images, Apple Silicon uses
darwin-arm64 Node and linux/arm64 images. Anything else fails closed.
"""
import collections
import ctypes
import errno
import platform


HostTarget = collections.namedtuple('HostTarget', ('node_arch', 'docker_platform', 'image_arch'))

# platform.machine() -> (Node process.arch, docker --platform, image Architecture)
TARGETS = {
    'arm64': HostTarget('arm64', 'linux/arm64', 'arm64'),
    'x86_64': HostTarget('x64', 'linux/amd64', 'amd64'),
}


class UnsupportedHostArchitecture(ValueError):
    pass


def translated():
    """Return whether this process runs under Rosetta 2 translation.

    sysctl.proc_translated is 1 only for a translated process, 0 for a native
    process on Apple Silicon, and absent (ENOENT) on Intel Macs. Any other
    outcome cannot prove the process is native, so it fails closed.
    """
    try:
        sysctlbyname = ctypes.CDLL(None, use_errno=True).sysctlbyname
    except (OSError, AttributeError) as error:
        raise UnsupportedHostArchitecture('native-host-architecture-unverified') from error
    value = ctypes.c_int(0)
    size = ctypes.c_size_t(ctypes.sizeof(value))
    if sysctlbyname(b'sysctl.proc_translated', ctypes.byref(value), ctypes.byref(size),
                    None, ctypes.c_size_t(0)) == 0:
        if value.value not in (0, 1):
            raise UnsupportedHostArchitecture('native-host-architecture-unverified')
        return value.value == 1
    if ctypes.get_errno() == errno.ENOENT:
        return False
    raise UnsupportedHostArchitecture('native-host-architecture-unverified')


def host_target():
    """Return the HostTarget for this native process, or raise.

    Callers keep their own sys.platform and owner checks and translate this
    error into their existing, static error codes.
    """
    machine = platform.machine()
    target = TARGETS.get(machine)
    if target is None:
        raise UnsupportedHostArchitecture('unsupported-native-host-architecture')
    # An x86_64 process on Apple Silicon is Rosetta-translated; it must not
    # select Intel pins or emulated linux/amd64 images on an arm64 Mac.
    if machine == 'x86_64' and translated():
        raise UnsupportedHostArchitecture('unsupported-native-host-architecture')
    return target
