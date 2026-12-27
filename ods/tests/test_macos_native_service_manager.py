import errno
import json
import os
import plistlib
import stat
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bin"))
from macos_native_service import NativeService, NativeServiceError
from pixel_macos_process import ProcessIdentityError  # noqa: E402


class FakeRun:
    def __init__(self, rc=0, out="", err=""):
        self.returncode, self.stdout, self.stderr = rc, out, err


def ident(pid, exe, uid=None, gid=None):
    uid = os.getuid() if uid is None else uid
    gid = os.getgid() if gid is None else gid
    return (pid, 1, 2, uid, gid, uid, gid, uid, gid, exe)


@pytest.fixture
def svc(tmp_path, monkeypatch):
    root = tmp_path / "install"
    root.mkdir()
    exe = root / "bin" / "llama-server"
    exe.parent.mkdir()
    exe.write_text("#!/bin/sh\n")
    exe.chmod(0o755)
    home = tmp_path / "home"
    home.mkdir()
    s = NativeService(root, exe, root / "run.pid", home=home)
    monkeypatch.setattr(s, "domains", lambda: [f"gui/{s.uid}"])
    return s


def job_for(s, token=None, pid=None, state="running"):
    j = {"path": str(s.plist), "program": str(s.executable),
         "working directory": str(s.root), "state": state,
         "domain": f"gui/{s.uid}"}
    if token:
        j["token"] = token
    if pid is not None:
        j["pid"] = str(pid)
    return j


def test_parser_reads_tab_fields_and_marker(svc, monkeypatch):
    text = (
        "\tpath = /x.plist\n"
        "\tprogram = /x/bin\n"
        "\tworking directory = /x\n"
        "\tstate = running\n"
        "\tpid = 42\n"
        "\t\tODS_NATIVE_LAUNCH_TOKEN => " + "a" * 32 + "\n"
    )
    monkeypatch.setattr(svc, "run", lambda *a: FakeRun(0, text, ""))
    j = svc.job(f"gui/{svc.uid}")
    assert j["path"] == "/x.plist"
    assert j["program"] == "/x/bin"
    assert j["working directory"] == "/x"
    assert j["state"] == "running"
    assert j["pid"] == "42"
    assert j["token"] == "a" * 32


def test_parser_rejects_ambiguous_fields(svc, monkeypatch):
    text = "\tpath = /a\n\tpath = /b\n\tprogram = /p\n\tworking directory = /w\n\tstate = running\n"
    monkeypatch.setattr(svc, "run", lambda *a: FakeRun(0, text, ""))
    with pytest.raises(NativeServiceError):
        svc.job(f"gui/{svc.uid}")


def test_ensure_preserves_existing_live_engine(svc, monkeypatch):
    token = "b" * 32
    job = job_for(svc, token=token, pid=1234)
    monkeypatch.setattr(svc, "job", lambda d: job)
    monkeypatch.setattr(svc, "capture", lambda d, token=None, timeout=10: ident(1234, str(svc.executable)))
    calls = []
    monkeypatch.setattr(svc, "run", lambda *a: calls.append(a) or FakeRun(0))
    monkeypatch.setattr(svc, "atomic", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no write")))
    out = svc.ensure(["--port", "1"])
    assert out["created"] is False
    assert out["identity"][0] == 1234
    assert not any(c[0] in {"bootstrap", "bootout"} for c in calls)


def test_ensure_creates_receipt_before_bootstrap(svc, monkeypatch):
    order = []
    monkeypatch.setattr(svc, "job", lambda d: None)
    monkeypatch.setattr(svc, "processes", lambda: [])
    monkeypatch.setattr(svc, "prior_plist", lambda: None)
    monkeypatch.setattr(svc, "save", lambda r: order.append(("save", r.get("identity"))))
    monkeypatch.setattr(svc, "atomic", lambda p, d: order.append(("atomic", str(p))))
    monkeypatch.setattr(svc, "run", lambda *a: order.append(("run", a[0])) or FakeRun(0))
    monkeypatch.setattr(svc, "capture", lambda d, token=None, timeout=10: ident(555, str(svc.executable)))
    out = svc.ensure([])
    assert out["created"] is True
    assert order[0][0] == "save" and order[0][1] is None
    assert order[1][0] == "atomic"
    assert order[2] == ("run", "bootstrap")


def test_ensure_starts_background_when_gui_absent(svc, monkeypatch):
    monkeypatch.setattr(svc, "domains", lambda: [f"user/{svc.uid}"])
    monkeypatch.setattr(svc, "job", lambda d: None)
    monkeypatch.setattr(svc, "processes", lambda: [])
    monkeypatch.setattr(svc, "prior_plist", lambda: None)
    captured = {}
    monkeypatch.setattr(svc, "atomic", lambda p, d: captured.setdefault("plist", d))
    monkeypatch.setattr(svc, "save", lambda r: None)
    monkeypatch.setattr(svc, "run", lambda *a: FakeRun(0))
    monkeypatch.setattr(svc, "capture", lambda d, token=None, timeout=10: ident(7, str(svc.executable)))
    svc.ensure([])
    payload = plistlib.loads(captured["plist"])
    assert payload["LimitLoadToSessionType"] == "Background"


def test_ensure_leaves_replacement_token_job_untouched(svc, monkeypatch):
    job = job_for(svc, token="c" * 32, pid=99)
    monkeypatch.setattr(svc, "job", lambda d: job)
    monkeypatch.setattr(svc, "capture", lambda d, token=None, timeout=10: ident(99, str(svc.executable)))
    monkeypatch.setattr(svc, "run", lambda *a: (_ for _ in ()).throw(AssertionError("no launchctl")))
    out = svc.ensure([])
    assert out["created"] is False


def test_failure_before_identity_capture_cleans_own_job(svc, monkeypatch):
    monkeypatch.setattr(svc, "job", lambda d: None)
    monkeypatch.setattr(svc, "processes", lambda: [])
    monkeypatch.setattr(svc, "prior_plist", lambda: None)
    monkeypatch.setattr(svc, "run", lambda *a: FakeRun(0))
    monkeypatch.setattr(svc, "capture", lambda d, token=None, timeout=10: None)
    removed = []
    monkeypatch.setattr(svc, "remove_job", lambda d, i, token=None: removed.append((d, i, token)))
    with pytest.raises(NativeServiceError):
        svc.ensure([])
    assert removed and removed[0][1] is None


def test_unknown_inspection_error_before_mutation(svc, monkeypatch):
    monkeypatch.setattr(svc, "job", lambda d: (_ for _ in ()).throw(NativeServiceError("boom")))
    monkeypatch.setattr(svc, "run", lambda *a: (_ for _ in ()).throw(AssertionError("no launchctl")))
    with pytest.raises(NativeServiceError):
        svc.ensure([])


def test_job_absence_while_known_process_live_times_out(svc, monkeypatch):
    clock = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(time, "sleep", lambda delay: clock.__setitem__(0, clock[0] + delay))
    monkeypatch.setattr(svc, "job", lambda domain: None)
    monkeypatch.setattr(svc, "live", lambda identity: True)
    with pytest.raises(NativeServiceError, match="shutdown is not confirmed"):
        svc.remove_job(f"gui/{svc.uid}", ident(42, str(svc.executable)))
    assert clock[0] >= 30


def test_process_appears_during_dead_job_stop_refuses(svc, monkeypatch):
    job = job_for(svc, token="d" * 32, state="exited")
    monkeypatch.setattr(svc, "job", lambda d: job)
    monkeypatch.setattr(svc, "capture", lambda d, token=None, timeout=10: None)
    monkeypatch.setattr(svc, "processes", lambda: [ident(1, str(svc.executable))])
    monkeypatch.setattr(svc, "prior_plist", lambda: None)
    monkeypatch.setattr(svc, "run", lambda *a: (_ for _ in ()).throw(AssertionError("no bootout")))
    with pytest.raises(NativeServiceError):
        svc.ensure([])


def test_malformed_receipt_never_bootout(svc, monkeypatch):
    monkeypatch.setattr(svc, "run", lambda *a: (_ for _ in ()).throw(AssertionError("no launchctl")))
    with pytest.raises(NativeServiceError):
        svc.rollback({"created": True, "token": "nothex", "domain": f"gui/{svc.uid}"})


def test_live_foreign_job_not_adopted(svc, monkeypatch):
    job = job_for(svc, token="e" * 32, pid=1)
    job["program"] = "/other/bin"
    monkeypatch.setattr(svc, "job", lambda d: job)
    monkeypatch.setattr(svc, "run", lambda *a: (_ for _ in ()).throw(AssertionError("no launchctl")))
    with pytest.raises(NativeServiceError):
        svc.ensure([])


def test_held_lock_no_mutations(svc, monkeypatch):
    monkeypatch.setattr(svc, "run", lambda *a: (_ for _ in ()).throw(AssertionError("no launchctl")))
    with svc.locked():
        with pytest.raises(NativeServiceError):
            svc.ensure([])


def test_transient_eperm_capture_retries_but_never_absence(svc, monkeypatch):
    calls = {"n": 0}
    job = job_for(svc, token="f" * 32, pid=42)

    def fake_job(d):
        return job

    def fake_identity(pid):
        calls["n"] += 1
        if calls["n"] < 3:
            raise ProcessIdentityError("gateway-process-unavailable", errno=errno.EPERM)
        return ident(pid, str(svc.executable))

    monkeypatch.setattr(svc, "job", fake_job)
    monkeypatch.setattr(svc, "identity", fake_identity)
    out = svc.capture(f"gui/{svc.uid}", token="f" * 32, timeout=2)
    assert out[0] == 42
    assert calls["n"] >= 3


def test_capture_waits_for_exec_and_rechecks_identity(svc, monkeypatch):
    calls = {"identity": 0, "job": 0}
    good = ident(42, str(svc.executable))

    def identity(pid):
        assert pid == 42
        calls["identity"] += 1
        if calls["identity"] == 1:
            raise ProcessIdentityError("gateway-process-executable-mismatch")
        return good

    def job(domain):
        calls["job"] += 1
        return job_for(svc, token="a" * 32, pid=42)

    monkeypatch.setattr(svc, "identity", identity)
    monkeypatch.setattr(svc, "job", job)
    monkeypatch.setattr(time, "sleep", lambda seconds: None)
    assert svc.capture(f"gui/{svc.uid}", token="a" * 32) == good
    assert calls == {"identity": 3, "job": 3}


def test_capture_persistent_exec_mismatch_reaches_deadline(svc, monkeypatch):
    clock = [0.0]
    reads = []

    def identity(pid):
        reads.append(pid)
        raise ProcessIdentityError("gateway-process-executable-mismatch")

    monkeypatch.setattr(time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(time, "sleep", lambda seconds: clock.__setitem__(0, clock[0] + seconds))
    monkeypatch.setattr(svc, "identity", identity)
    monkeypatch.setattr(svc, "job", lambda domain: job_for(svc, token="a" * 32, pid=42))
    with pytest.raises(NativeServiceError, match="did not produce a verified process"):
        svc.capture(f"gui/{svc.uid}", token="a" * 32, timeout=.25)
    assert .25 <= clock[0] <= .35
    assert reads == [42] * 4


@pytest.mark.parametrize("reason", ["gateway-process-owner-mismatch", "gateway-process-changed"])
def test_capture_exec_wait_does_not_retry_identity_violations(svc, monkeypatch, reason):
    def identity(pid):
        raise ProcessIdentityError(reason)

    def no_sleep(seconds):
        pytest.fail("identity violations must fail immediately")

    monkeypatch.setattr(svc, "identity", identity)
    monkeypatch.setattr(svc, "job", lambda domain: job_for(svc, token="a" * 32, pid=42))
    monkeypatch.setattr(time, "sleep", no_sleep)
    with pytest.raises(NativeServiceError, match="identity did not match"):
        svc.capture(f"gui/{svc.uid}", token="a" * 32)


def test_capture_exec_wait_rejects_changed_operation(svc, monkeypatch):
    tokens = iter(["a" * 32, "b" * 32])
    reads = []

    def identity(pid):
        reads.append(pid)
        raise ProcessIdentityError("gateway-process-executable-mismatch")

    monkeypatch.setattr(svc, "identity", identity)
    monkeypatch.setattr(svc, "job", lambda domain: job_for(svc, token=next(tokens), pid=42))
    monkeypatch.setattr(time, "sleep", lambda seconds: None)
    with pytest.raises(NativeServiceError, match="different deployment or operation"):
        svc.capture(f"gui/{svc.uid}", token="a" * 32)
    assert reads == [42]


def test_live_exec_mismatch_remains_false_without_retry(svc, monkeypatch):
    def identity(pid):
        raise ProcessIdentityError("gateway-process-executable-mismatch")

    def no_sleep(seconds):
        pytest.fail("liveness must not retry a changed executable")

    monkeypatch.setattr(svc, "identity", identity)
    monkeypatch.setattr(time, "sleep", no_sleep)
    assert svc.live(ident(42, str(svc.executable))) is False


def test_rollback_restores_prior_plist(svc, monkeypatch):
    prior = plistlib.dumps({"Label": svc.label, "ProgramArguments": [str(svc.executable)],
                            "WorkingDirectory": str(svc.root)})
    svc.plist.parent.mkdir(parents=True, exist_ok=True)
    svc.plist.write_bytes(prior)
    token = "1" * 32
    receipt = {"created": True, "token": token, "domain": f"gui/{svc.uid}",
               "identity": None, "plist_sha256": __import__("hashlib").sha256(b"new").hexdigest(),
               "prior_plist": __import__("base64").b64encode(prior).decode()}
    svc.save(receipt)
    svc.plist.write_bytes(b"new")
    monkeypatch.setattr(svc, "job", lambda d: None)
    monkeypatch.setattr(svc, "remove_job", lambda d, i, token=None: None)
    svc.rollback(receipt)
    assert svc.plist.read_bytes() == prior
    assert not svc.journal.exists()

def prepare_rollback(svc):
    raw = b"fixture plist bytes"
    svc.atomic(svc.plist, raw)
    receipt = {"created": True, "token": "a" * 32, "domain": f"gui/{svc.uid}",
               "identity": ident(42, str(svc.executable)),
               "plist_sha256": __import__("hashlib").sha256(raw).hexdigest(),
               "prior_plist": None}
    svc.save(receipt)
    return receipt


def test_rollback_does_not_remove_replacement_job(svc, monkeypatch):
    receipt = prepare_rollback(svc)
    replacement = job_for(svc, token="b" * 32, pid=99)
    monkeypatch.setattr(svc, "job", lambda domain: replacement)
    monkeypatch.setattr(svc, "run", lambda *args: pytest.fail("must not bootout replacement"))
    with pytest.raises(NativeServiceError, match="different deployment or operation"):
        svc.rollback(receipt)
    assert svc.journal.exists() and svc.plist.exists()


def test_reused_pid_birth_prevents_bootout(svc, monkeypatch):
    receipt = prepare_rollback(svc)
    monkeypatch.setattr(svc, "job", lambda domain: job_for(svc, token=receipt["token"], pid=42))
    changed = list(receipt["identity"])
    changed[1] += 1
    monkeypatch.setattr(svc, "identity", lambda pid: tuple(changed))
    monkeypatch.setattr(svc, "run", lambda *args: pytest.fail("must not bootout reused PID"))
    with pytest.raises(NativeServiceError, match="replaced"):
        svc.rollback(receipt)
    assert svc.journal.exists()


def test_process_appearing_before_bootout_is_preserved(svc, monkeypatch):
    monkeypatch.setattr(svc, "job", lambda domain: job_for(svc, token="a" * 32, pid=42))
    monkeypatch.setattr(svc, "run", lambda *args: pytest.fail("unwitnessed process must remain"))
    with pytest.raises(NativeServiceError, match="appeared"):
        svc.remove_job(f"gui/{svc.uid}", None, token="a" * 32)


def test_real_domain_classifier_accepts_observed_missing_gui(svc, monkeypatch):
    def run(action, target):
        if target.startswith("gui/"):
            return FakeRun(112, "", f"Bad request.\nCould not find domain for user gui: {svc.uid}\n")
        return FakeRun(0)
    monkeypatch.setattr(svc, "run", run)
    assert NativeService.domains(svc) == [f"user/{svc.uid}"]


def test_domain_classifier_rejects_permission_error(svc, monkeypatch):
    monkeypatch.setattr(svc, "run", lambda *args: FakeRun(1, "", "Operation not permitted"))
    with pytest.raises(NativeServiceError, match="domain"):
        NativeService.domains(svc)


def test_private_atomic_receipt(svc):
    svc.save({"token": "a" * 32})
    info = svc.journal.stat()
    assert stat.S_IMODE(info.st_mode) == 0o600
    assert info.st_uid == svc.uid
    assert json.loads(svc.journal.read_text())["token"] == "a" * 32


def test_profile_start_detects_existing_default_binary(svc, monkeypatch):
    import macos_native_service as module
    default = svc.executable
    svc.executable = svc.root / "registered-profile/llama-server"
    monkeypatch.setattr(module.subprocess, "run", lambda *args, **kw:
                        FakeRun(0, f"42 {svc.uid}\n55 -2\n"))
    def native(pid, *, uid, gid, executable):
        if executable == str(default):
            return ident(pid, executable, uid, gid)
        raise ProcessIdentityError("gateway-process-executable-mismatch")
    monkeypatch.setattr(module, "process_identity", native)
    assert svc.processes() == [ident(42, str(default))]


def test_cleanup_failure_is_explicitly_uncertain(svc, monkeypatch):
    from macos_native_service import NativeServiceUncertain
    monkeypatch.setattr(svc, "job", lambda domain: None)
    monkeypatch.setattr(svc, "processes", lambda: [])
    monkeypatch.setattr(svc, "run", lambda *args: FakeRun(5))
    def fail(receipt):
        raise NativeServiceError("cleanup refused")
    monkeypatch.setattr(svc, "_rollback", fail)
    with pytest.raises(NativeServiceUncertain, match="cleanup is incomplete") as error:
        svc.ensure([])
    assert error.value.native_cleanup_uncertain
    assert svc.journal.exists()


def test_failed_bootout_with_absent_job_still_waits_for_process(svc, monkeypatch):
    own = ident(42, str(svc.executable))
    observations = [job_for(svc, token="a" * 32, pid=42), None, None, None]
    monkeypatch.setattr(svc, "job", lambda domain: observations.pop(0) if observations else None)
    # First live check protects bootout; second keeps the post-bootout wait active.
    live = iter([True, True, False])
    monkeypatch.setattr(svc, "live", lambda identity: next(live))
    monkeypatch.setattr(svc, "run", lambda *args: FakeRun(113))
    sleeps = []
    monkeypatch.setattr(time, "sleep", lambda delay: sleeps.append(delay))
    svc.remove_job(f"gui/{svc.uid}", own, token="a" * 32)
    assert sleeps == [.1]


def test_unresolved_journal_is_not_overwritten_by_new_launch(svc, monkeypatch):
    receipt = prepare_rollback(svc)
    original = svc.journal.read_bytes()
    monkeypatch.setattr(svc, "job", lambda domain: None)
    monkeypatch.setattr(svc, "processes", lambda: [])
    def refuse(saved):
        assert saved["token"] == receipt["token"]
        raise NativeServiceError("recovery remains uncertain")
    monkeypatch.setattr(svc, "_rollback", refuse)
    monkeypatch.setattr(svc, "run", lambda *args: pytest.fail("must not start before recovery"))
    with pytest.raises(NativeServiceError, match="recovery remains"):
        svc.ensure([])
    assert svc.journal.read_bytes() == original


def test_journal_from_other_runtime_is_not_adopted(svc):
    prepare_rollback(svc)
    svc.executable = svc.root / "different-runtime"
    with pytest.raises(NativeServiceError, match="different deployment"):
        svc.read_journal()


def _valid_plist_bytes(svc):
    return plistlib.dumps({
        "Label": svc.label,
        "ProgramArguments": [str(svc.executable)],
        "WorkingDirectory": str(svc.root),
    })


@pytest.mark.parametrize("kind", ["dangling", "live"])
def test_prior_plist_rejects_symlinks(svc, tmp_path, kind):
    svc.plist.parent.mkdir(parents=True, exist_ok=True)
    target = tmp_path / "target.plist"
    if kind == "live":
        target.write_bytes(_valid_plist_bytes(svc))
        target.chmod(0o644)
    svc.plist.symlink_to(target)
    with pytest.raises(NativeServiceError, match="custody"):
        svc.prior_plist()
    assert svc.plist.is_symlink()


@pytest.mark.parametrize("kind", ["dangling", "live"])
def test_ensure_rejects_plist_symlinks_without_mutation(svc, tmp_path, monkeypatch, kind):
    svc.plist.parent.mkdir(parents=True, exist_ok=True)
    target = tmp_path / "target.plist"
    if kind == "live":
        target.write_bytes(_valid_plist_bytes(svc))
        target.chmod(0o644)
    svc.plist.symlink_to(target)
    monkeypatch.setattr(svc, "job", lambda d: None)
    monkeypatch.setattr(svc, "processes", lambda: [])
    monkeypatch.setattr(svc, "run", lambda *a: pytest.fail("must not call launchctl"))
    with pytest.raises(NativeServiceError, match="custody"):
        svc.ensure([])
    assert svc.plist.is_symlink()
    assert not svc.journal.exists() and not svc.journal.is_symlink()


@pytest.mark.parametrize("kind", ["dangling", "live"])
def test_ensure_rejects_journal_symlinks_without_mutation(svc, tmp_path, monkeypatch, kind):
    target = tmp_path / "target.launch.json"
    if kind == "live":
        target.write_text(json.dumps({
            "created": True, "token": "a" * 32, "domain": f"gui/{svc.uid}",
            "install": str(svc.root), "executable": str(svc.executable),
            "label": svc.label, "identity": None,
            "plist_sha256": "0" * 64, "prior_plist": None,
        }))
        target.chmod(0o600)
    svc.journal.symlink_to(target)
    monkeypatch.setattr(svc, "job", lambda d: None)
    monkeypatch.setattr(svc, "processes", lambda: [])
    monkeypatch.setattr(svc, "run", lambda *a: pytest.fail("must not call launchctl"))
    with pytest.raises(NativeServiceError, match="custody"):
        svc.ensure([])
    assert svc.journal.is_symlink()


@pytest.mark.parametrize("kind", ["dangling", "live"])
def test_ensure_rejects_pid_file_symlinks_without_mutation(svc, tmp_path, monkeypatch, kind):
    target = tmp_path / "target.pid"
    if kind == "live":
        target.write_text("42")
        target.chmod(0o644)
    svc.pid_file.symlink_to(target)
    monkeypatch.setattr(svc, "job", lambda d: None)
    monkeypatch.setattr(svc, "processes", lambda: [])
    monkeypatch.setattr(svc, "run", lambda *a: pytest.fail("must not call launchctl"))
    with pytest.raises(NativeServiceError, match="custody"):
        svc.ensure([])
    assert svc.pid_file.is_symlink()
    assert not svc.journal.exists() and not svc.journal.is_symlink()


def test_init_does_not_follow_in_root_pid_symlink(svc, monkeypatch):
    victim = svc.root / "victim.txt"
    victim.write_text("42")
    victim.chmod(0o644)
    pid_link = svc.root / "inroot.pid"
    pid_link.symlink_to(victim)
    fresh = NativeService(svc.root, svc.executable, pid_link, home=svc.home)
    monkeypatch.setattr(fresh, "domains", lambda: [f"gui/{fresh.uid}"])
    monkeypatch.setattr(fresh, "job", lambda d: None)
    monkeypatch.setattr(fresh, "processes", lambda: [])
    monkeypatch.setattr(fresh, "run", lambda *a: pytest.fail("must not call launchctl"))
    with pytest.raises(NativeServiceError, match="custody"):
        fresh.ensure([])
    assert pid_link.is_symlink()
    assert victim.read_text() == "42"


@pytest.mark.parametrize("kind", ["dangling", "live"])
@pytest.mark.parametrize("has_prior", [False, True])
def test_rollback_rejects_plist_symlinks(svc, tmp_path, monkeypatch, kind, has_prior):
    raw = _valid_plist_bytes(svc)
    prior_encoded = __import__("base64").b64encode(raw).decode() if has_prior else None
    receipt = {
        "created": True,
        "token": "a" * 32,
        "domain": f"gui/{svc.uid}",
        "identity": ident(42, str(svc.executable)),
        "plist_sha256": __import__("hashlib").sha256(raw).hexdigest(),
        "prior_plist": prior_encoded,
    }
    svc.save(receipt)
    svc.plist.parent.mkdir(parents=True, exist_ok=True)
    target = tmp_path / "target.plist"
    if kind == "live":
        target.write_bytes(raw)
        target.chmod(0o644)
    svc.plist.symlink_to(target)
    monkeypatch.setattr(svc, "job", lambda d: None)
    monkeypatch.setattr(svc, "live", lambda identity: False)
    monkeypatch.setattr(svc, "run", lambda *a: pytest.fail("must not call launchctl"))
    with pytest.raises(NativeServiceError, match="custody"):
        svc.rollback(receipt)
    assert svc.plist.is_symlink()
    assert svc.journal.exists()
    if kind == "live":
        assert target.read_bytes() == raw


@pytest.mark.parametrize("kind", ["dangling", "live"])
def test_rollback_rejects_pid_file_symlinks(svc, tmp_path, monkeypatch, kind):
    receipt = prepare_rollback(svc)
    target = tmp_path / "target.pid"
    if kind == "live":
        target.write_text("42\n")
        target.chmod(0o644)
    svc.pid_file.symlink_to(target)
    monkeypatch.setattr(svc, "job", lambda d: None)
    monkeypatch.setattr(svc, "live", lambda identity: False)
    monkeypatch.setattr(svc, "run", lambda *a: pytest.fail("must not call launchctl"))
    with pytest.raises(NativeServiceError, match="custody"):
        svc.rollback(receipt)
    assert svc.pid_file.is_symlink()
    assert svc.journal.exists()
    if kind == "live":
        assert target.read_text() == "42\n"


@pytest.mark.parametrize("kind", ["dangling", "live"])
def test_rollback_rejects_journal_symlinks(svc, tmp_path, monkeypatch, kind):
    receipt = prepare_rollback(svc)
    journal_bytes = svc.journal.read_bytes()
    svc.journal.unlink()
    target = tmp_path / "target.launch.json"
    if kind == "live":
        target.write_bytes(journal_bytes)
        target.chmod(0o600)
    svc.journal.symlink_to(target)
    monkeypatch.setattr(svc, "run", lambda *a: pytest.fail("must not call launchctl"))
    with pytest.raises(NativeServiceError, match="custody"):
        svc.rollback(receipt)
    assert svc.journal.is_symlink()


@pytest.mark.parametrize("artifact", ["plist", "pid_file"])
@pytest.mark.parametrize("kind", ["dir", "fifo"])
def test_non_regular_files_rejected_without_hanging(svc, monkeypatch, artifact, kind):
    receipt = prepare_rollback(svc)
    path = getattr(svc, artifact)
    if path.exists():
        path.unlink()
    path.parent.mkdir(parents=True, exist_ok=True)
    if kind == "dir":
        path.mkdir()
    else:
        os.mkfifo(path)
    with pytest.raises(NativeServiceError, match="custody"):
        svc.snapshot(path)
    if artifact == "plist":
        with pytest.raises(NativeServiceError, match="custody"):
            svc.prior_plist()
    monkeypatch.setattr(svc, "job", lambda d: None)
    monkeypatch.setattr(svc, "live", lambda identity: False)
    monkeypatch.setattr(svc, "run", lambda *a: pytest.fail("must not call launchctl"))
    with pytest.raises(NativeServiceError, match="custody"):
        svc.rollback(receipt)
    assert svc.journal.exists()


@pytest.mark.parametrize("kind", ["dangling", "live"])
def test_locked_rejects_symlink_lock_file(svc, tmp_path, kind):
    lock_path = svc.pid_file.with_suffix(".lock")
    target = tmp_path / "target.lock"
    if kind == "live":
        target.write_bytes(b"")
        target.chmod(0o600)
    lock_path.symlink_to(target)
    with pytest.raises(NativeServiceError, match="lock ownership"):
        with svc.locked():
            pytest.fail("must not acquire symlink lock")
    assert lock_path.is_symlink()


@pytest.mark.parametrize("kind", ["dangling", "live"])
def test_atomic_rejects_symlink_target(svc, tmp_path, kind):
    target = tmp_path / "victim.txt"
    if kind == "live":
        target.write_bytes(b"original")
        target.chmod(0o644)
    link = tmp_path / "link.txt"
    link.symlink_to(target)
    with pytest.raises(NativeServiceError, match="custody"):
        NativeService.atomic(link, b"overwritten")
    assert link.is_symlink()
    if kind == "live":
        assert target.read_bytes() == b"original"


@pytest.mark.parametrize("artifact", ["plist", "pid_file", "journal"])
@pytest.mark.parametrize("kind", ["dangling", "live"])
def test_stop_rejects_symlinks(svc, tmp_path, monkeypatch, artifact, kind):
    path = getattr(svc, artifact)
    path.parent.mkdir(parents=True, exist_ok=True)
    target = tmp_path / f"target-{artifact}"
    if kind == "live":
        target.write_bytes(b"data")
        target.chmod(0o600)
    path.symlink_to(target)
    monkeypatch.setattr(svc, "jobs", lambda: [])
    monkeypatch.setattr(svc, "processes", lambda: [])
    with pytest.raises(NativeServiceError, match="custody"):
        svc.stop()
    assert path.is_symlink()


def test_rollback_unlinks_matching_regular_pid_and_preserves_other_pid(svc, monkeypatch):
    receipt = prepare_rollback(svc)
    svc.atomic(svc.pid_file, b"42\n")
    monkeypatch.setattr(svc, "job", lambda d: None)
    monkeypatch.setattr(svc, "live", lambda identity: False)
    svc.rollback(receipt)
    assert not svc.plist.exists() and not svc.plist.is_symlink()
    assert not svc.pid_file.exists() and not svc.pid_file.is_symlink()
    assert not svc.journal.exists() and not svc.journal.is_symlink()

    receipt2 = prepare_rollback(svc)
    svc.atomic(svc.pid_file, b"999\n")
    svc.rollback(receipt2)
    assert not svc.plist.exists()
    assert svc.pid_file.read_text() == "999\n"
    assert not svc.journal.exists()


def test_init_rejects_pid_parent_symlink_loop(svc):
    loop_a = svc.root / "loop_a"
    loop_b = svc.root / "loop_b"
    loop_a.symlink_to(loop_b)
    loop_b.symlink_to(loop_a)
    with pytest.raises(NativeServiceError, match="PID file"):
        NativeService(svc.root, svc.executable, loop_a / "run.pid", home=svc.home)


def test_snapshot_distinguishes_unreadable_file_from_unreadable_parent_dir(svc, tmp_path):
    unreadable_file = tmp_path / "unreadable.dat"
    unreadable_file.write_bytes(b"secret")
    unreadable_file.chmod(0o000)
    try:
        with pytest.raises(NativeServiceError, match="custody"):
            svc.snapshot(unreadable_file)
    finally:
        unreadable_file.chmod(0o600)

    locked_dir = tmp_path / "locked_dir"
    locked_dir.mkdir()
    child = locked_dir / "artifact.dat"
    child.write_bytes(b"secret")
    locked_dir.chmod(0o000)
    try:
        with pytest.raises(PermissionError):
            svc.snapshot(child)
    finally:
        locked_dir.chmod(0o700)
