"""Subprocess helpers: git, and pytest with per-test results via JUnit XML."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Sequence

CRASH = "__crash__"  # result key for a run that produced no per-test results


def git(*args: str, cwd: Path, check: bool = True) -> str:
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()[-500:]}")
    return r.stdout


# The only variables graded code inherits. Anything else in the harness's
# environment (API keys, tokens, a developer's settings) stays out of it.
_PASSED_ENV = ("PATH", "LANG", "LANGUAGE")


# The rules graded code runs under. A task records the rules its gates ran
# under and an attempt the rules it was graded under (`grading()`), so a change
# of rules never mixes in one verdict. "" (shown as v0): before 2026-12-13,
# bare, with the harness's environment and HOME. "v1": confined (`confined`),
# allowlisted environment, a fresh HOME per run. "v1-bare": the same where no
# OS sandbox applies, so the allowlist is the only isolation.
GRADING = "v1"


def grading() -> str:
    """The rules graded code runs under here: `GRADING`, marked bare where no
    OS sandbox applies. A task gated bare is checked again where one does."""
    from .agents import sandbox_applies
    return GRADING if sandbox_applies() else f"{GRADING}-bare"


def grading_label(g: str) -> str:
    return g or "v0"


def newest_grading(gradings: set[str]) -> str:
    """The latest of these rules: v0 before v1-bare before v1. A bench moves
    forward through them as its tasks are re-checked."""
    order = ("", f"{GRADING}-bare", GRADING)
    return max(gradings, key=lambda g: order.index(g) if g in order else -1)


def one_grading(what: str, gradings: set[str]) -> None:
    """Attempts graded under different rules (`grading()`) never
    pool: the old rules let graded code reach the network, the harness's
    environment and the source repo, and bare grading has no OS sandbox."""
    if len(gradings) > 1:
        raise ValueError(f"{what} mixes attempts graded under grading "
                         f"{', '.join(sorted(map(grading_label, gradings)))}; the older tasks are "
                         "re-checked and run again on the next run")


def graded_env(home: Path) -> dict[str, str]:
    """The environment tests run in: an allowlist, never the harness's own."""
    env = {k: v for k, v in os.environ.items()
           if k in _PASSED_ENV or k.startswith("LC_")}
    return {**env, "HOME": str(home), "TMPDIR": str(home / "tmp"),
            "PYTHONDONTWRITEBYTECODE": "1"}


def confined(cmd: list[str], cwd: Path, home: Path, hidden: Sequence[Path] = (),
             readable: Sequence[Path] = ()) -> list[str]:
    """`cmd` under the agents' OS sandbox, with no network at all: writes only
    to the clone and this run's HOME, the user's credentials and `hidden`
    unreadable. Where no sandbox applies (no sandbox-exec or bwrap, or inside
    another sandbox that refuses a nested one) it runs bare, and the
    environment allowlist is the only isolation left."""
    from .agents import sandbox_applies, sandboxed
    if not sandbox_applies():
        return cmd
    return sandboxed(cmd, [cwd, home], hidden, readable, loopback=[])


def suite_python(python: str) -> str:
    """The test interpreter as an agent can reach it. A venv's own python stays
    as named: the whole venv is put back, and resolving it would lose the
    venv. Any other link (~/bin/python -> /usr/bin/python3) is run by its real
    path, which survives a sandbox that hides the dir the link sits in."""
    p = located(python)
    return str(p) if (p.parent.parent / "pyvenv.cfg").is_file() else str(p.resolve())


def located(python: str) -> Path:
    """`python` as a path: a bare name (`python3`) is looked up on PATH, as
    running it would, never taken as a file in the working directory."""
    if os.sep not in python:
        found = shutil.which(python)
        if found:
            return Path(found)
    return Path(python)


def run_pytest(
    cwd: Path,
    python: str,
    home: Path,
    targets: list[str] | None = None,
    extra_args: list[str] | None = None,
    timeout: float = 900,
    hidden: Sequence[Path] = (),
    readable: Sequence[Path] = (),
) -> dict[str, str]:
    """Run pytest; return {nodeid: 'pass'|'fail'|'skip'}.

    The code under test may be AI-written, so it runs confined (`confined`),
    with an allowlisted environment and a HOME of its own under `home`, made
    fresh for this run and removed after it: nothing one run leaves there
    reaches the next.

    `--continue-on-collection-errors` matters: a test for a module the task
    hasn't written yet can't import, and must not hide the rest of the suite.
    A run with no per-test results returns {CRASH: <output tail>}.
    """
    home.mkdir(parents=True, exist_ok=True)
    run_home = Path(tempfile.mkdtemp(prefix="run-", dir=home))
    (run_home / "tmp").mkdir()
    xml = cwd / ".agentbench-junit.xml"
    xml.unlink(missing_ok=True)
    cmd = [suite_python(python), "-m", "pytest", "-q", "-p", "no:cacheprovider",
           "--continue-on-collection-errors", f"--junitxml={xml}",
           *(extra_args or []), *(targets or [])]
    try:
        try:
            r = subprocess.run(confined(cmd, cwd, run_home, hidden, readable), cwd=cwd,
                               capture_output=True, text=True, timeout=timeout,
                               env=graded_env(run_home))
        except subprocess.TimeoutExpired:
            return {CRASH: "timeout"}
        if not xml.exists():
            return {CRASH: (r.stdout + r.stderr)[-1500:]}
        results = {}
        for tc in ET.parse(xml).getroot().iter("testcase"):
            tags = {child.tag for child in tc}
            results[f"{tc.get('classname')}::{tc.get('name')}"] = (
                "fail" if tags & {"failure", "error"}
                else "skip" if "skipped" in tags else "pass")
        return results or {CRASH: (r.stdout + r.stderr)[-1500:]}
    finally:
        xml.unlink(missing_ok=True)
        shutil.rmtree(run_home, ignore_errors=True)


def passing(results: dict[str, str]) -> set[str]:
    return {k for k, v in results.items() if v == "pass"}
