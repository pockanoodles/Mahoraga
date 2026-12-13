import os
import tempfile

import pytest

_SESSION_HOME = tempfile.mkdtemp(prefix="mahoraga-test-home-")

# Modules resolve their state paths when they load, and collection loads them
# before any fixture runs, so a developer's own MAHORAGA_HOME has to go before
# that, or those paths stay on their real directory for the whole session.
os.environ["MAHORAGA_HOME"] = _SESSION_HOME


@pytest.fixture(autouse=True)
def _isolate_brain_path(tmp_path, monkeypatch):
    """Keep test traffic out of the repo's brain/ journals and decisions."""
    monkeypatch.setenv("MAHORAGA_BRAIN_PATH", str(tmp_path / "brain"))


@pytest.fixture(autouse=True)
def _no_live_reward_judge(monkeypatch):
    """The reward judge (default on) calls a live Ollama model; tests must
    never do real inference. Judge tests re-enable it explicitly and patch
    _get_judge_worker with a fake."""
    monkeypatch.setenv("MAHORAGA_REWARD_JUDGE", "off")


@pytest.fixture(autouse=True)
def _no_live_escalation(monkeypatch):
    """The escalation cascade (default on) spawns the real `claude` CLI.

    Turning the reward judge off is NOT enough: the cascade also fires on an
    execution-gate failure, which needs no judge verdict at all. Without this,
    any test whose fixture output fails to compile bills a real cloud call —
    which is exactly what happened when the exec-gate trigger landed. Cascade
    tests delete this variable and patch `escalate` with a fake.
    """
    monkeypatch.setenv("MAHORAGA_CASCADE", "off")


@pytest.fixture(autouse=True)
def _local_ollama_url(monkeypatch):
    """Every Ollama call reads OLLAMA_BASE_URL when it runs, so a developer's own
    setting must not leak into tests that expect the local default. Tests of the
    variable itself set it back."""
    monkeypatch.delenv("OLLAMA_BASE_URL", raising=False)


@pytest.fixture(autouse=True)
def _default_state_home(monkeypatch):
    """paths.home() reads MAHORAGA_HOME, so a developer's own setting must not
    send a test's state into their real directory. Tests of the variable set it.
    Paths resolved at import time already sit under the session temp directory."""
    monkeypatch.delenv("MAHORAGA_HOME", raising=False)


_sandbox_skip_reason = None  # None: not probed yet; "": works; else why not


def _probe_sandbox_exec() -> str:
    """Empty when this platform's agent sandbox applies here, or when it has
    none (agents then run bare, and these tests with them); else why it can't.
    macOS refuses sandbox_apply from inside any sandbox (ops' builder sandbox),
    and bwrap needs user namespaces the host may not grant."""
    import shutil
    import subprocess
    import sys
    if sys.platform == "darwin":
        # A deny rule, as the agents' profile has: inside a permissive sandbox
        # macOS still applies a bare (allow default), and refuses this.
        probe = ["sandbox-exec", "-p", "(version 1)(allow default)(deny network-outbound)", "true"]
    elif shutil.which("bwrap"):
        probe = ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "true"]
    else:
        return ""
    try:
        done = subprocess.run(probe, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as exc:
        return f"{probe[0]} unavailable: {exc}"
    if done.returncode == 0:
        return ""
    return f"{probe[0]} can't apply here: {(done.stderr or '').strip() or f'exit {done.returncode}'}"


_loopback_skip_reason = None  # None: not probed yet; "": works; else why not


def _probe_loopback() -> str:
    """Empty when a socket can bind 127.0.0.1, else the bind error."""
    import socket
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", 0))
    except OSError as exc:
        return f"can't bind a loopback port: {exc}"
    return ""


_unix_socket_skip_reason = None  # None: not probed yet; "": works; else why not


def _probe_unix_socket() -> str:
    """Empty when a unix socket can bind in the temp directory the tests use,
    else the bind error. A sandbox can allow loopback ports and still refuse this."""
    import shutil
    import socket
    where = tempfile.mkdtemp(prefix="mh-probe-")
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.bind(os.path.join(where, "p.sock"))
    except OSError as exc:
        return f"can't bind a unix socket: {exc}"
    finally:
        shutil.rmtree(where, ignore_errors=True)
    return ""


def _skip_marked(items, marker: str, reason: str) -> None:
    if reason:
        skip = pytest.mark.skip(reason=reason)
        for item in items:
            if item.get_closest_marker(marker):
                item.add_marker(skip)


def pytest_collection_modifyitems(config, items):
    global _sandbox_skip_reason, _loopback_skip_reason, _unix_socket_skip_reason
    marked = [i for i in items if i.get_closest_marker("needs_loopback")]
    if marked:
        if _loopback_skip_reason is None:
            _loopback_skip_reason = _probe_loopback()
        _skip_marked(marked, "needs_loopback", _loopback_skip_reason)
    marked = [i for i in items if i.get_closest_marker("needs_unix_socket")]
    if marked:
        if _unix_socket_skip_reason is None:
            _unix_socket_skip_reason = _probe_unix_socket()
        _skip_marked(marked, "needs_unix_socket", _unix_socket_skip_reason)
    marked = [i for i in items if i.get_closest_marker("needs_sandbox_exec")]
    if not marked:
        return
    if _sandbox_skip_reason is None:
        _sandbox_skip_reason = _probe_sandbox_exec()
    if _sandbox_skip_reason:
        skip = pytest.mark.skip(reason=_sandbox_skip_reason)
        for item in marked:
            item.add_marker(skip)
