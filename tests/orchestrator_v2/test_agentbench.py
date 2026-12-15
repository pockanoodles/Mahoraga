"""Tests for the agent bench: mining, gating, grading, resume, and the CLI.

Everything runs against a tiny synthetic git repo with a real pytest suite,
and fake agents that stand in for the behaviours that matter: apply the real
fix, do nothing, cheat by editing the tests, and fix the target while
breaking something else. No Ollama, no models: the machine the guard
watches is faked too.
"""
from __future__ import annotations

import dataclasses

import itertools
import json
import socket
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx
import pytest
from typer.testing import CliRunner

from mahoraga.agentbench import manifest, session
from mahoraga.agentbench import runner as runner_mod
from mahoraga.agentbench.agents import (
    AgentRun, AiderAgent, OpenCodeAgent, _launch, aider_crash, aider_request_errors,
    aider_tool_calls, parse_arm,
    parse_opencode_events,
)
from mahoraga.agentbench.bank import Bench, SuiteConfig
from mahoraga.agentbench.mine import (
    find_candidates, is_test_module, is_test_path, layout_pytest_args, leaks, mine, reseal,
)
from mahoraga.agentbench.grade import TEST_VERIFIED, Grade
from mahoraga.agentbench.guard import Guard
from mahoraga.agentbench.proc import run_pytest
from mahoraga.agentbench.stats import plan, task_rate, tasks_needed, wilson
from mahoraga.agentbench.host import (Power, parse_idle, parse_power, parse_sysctl_int,
                                                  parse_wired)
from mahoraga.agentbench.report import outcome, render, summarise
from mahoraga.agentbench.runner import (
    LIMIT_SLACK, UsageLimited, arm_name, load_attempts, load_degraded, open_cells, prompt_for,
    run_attempt,
    run_matrix, without_trailers,
)
from mahoraga.cli.agentbench import app as agentbench_app, parse_until


# ── A repo with history ───────────────────────────────────────────────────────


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True,
                          text=True).stdout.strip()


def _commit(repo: Path, message: str, files: dict[str, str]) -> str:
    for path, text in files.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text(text)
    _git(repo, "add", "-A")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", message)
    return _git(repo, "rev-parse", "--short", "HEAD")


OPS = "def add(a, b):\n    return a + b\n\n\ndef sub(a, b):\n    return a - b\n"
TESTS = ("from calc.ops import add, sub\n\n\ndef test_add():\n    assert add(2, 3) == 5\n\n\n"
         "def test_sub():\n    assert sub(5, 3) == 2\n")


@pytest.fixture
def repo(tmp_path: Path) -> dict:
    r = tmp_path / "calc-repo"
    r.mkdir()
    _git(r, "init", "-q")
    shas = {"init": _commit(r, "init", {"calc/__init__.py": "", "calc/ops.py": OPS,
                                        "tests/test_ops.py": TESTS})}
    # A real task: new source + a test that fails without it.
    shas["mul"] = _commit(r, "feat: add mul", {
        "calc/ops.py": OPS + "\n\ndef mul(a, b):\n    return a * b\n",
        "tests/test_mul.py": "from calc.ops import mul\n\n\ndef test_mul():\n"
                             "    assert mul(3, 4) == 12\n"})
    # Gate B drop: the new test already passes without the source change.
    shas["refactor"] = _commit(r, "refactor: comment add", {
        "calc/ops.py": "# arithmetic\n" + OPS + "\n\ndef mul(a, b):\n    return a * b\n",
        "tests/test_add_more.py": "from calc.ops import add\n\n\ndef test_add_zero():\n"
                                  "    assert add(0, 0) == 0\n"})
    shas["docs"] = _commit(r, "docs", {"README.md": "calc\n"})
    FakeAgent.source = r
    return {"path": r, "shas": shas}


@pytest.fixture
def bench(repo, tmp_path) -> Bench:
    return Bench(repo["path"], root=tmp_path / "state")


@pytest.fixture
def config() -> SuiteConfig:
    return SuiteConfig(python=sys.executable)


@pytest.fixture
def mined(bench, config, repo) -> Bench:
    mine(bench, config, [repo["shas"]["mul"], repo["shas"]["refactor"]])
    return bench


# ── Fake agents ───────────────────────────────────────────────────────────────


class FakeAgent:
    """Edits from what the test knows. The answer comes from the source repo,
    since a sealed task clone doesn't have it."""
    name = "fake"
    source: Path | None = None

    def __init__(self, model: str, edit=lambda clone, task_sha: None, crashed: str = "",
                 timed_out: bool = False, request_errors: int = 0, unreadable: str = ""):
        self.model, self._edit, self._crashed = model, edit, crashed
        self._timed_out, self._request_errors = timed_out, request_errors
        self._unreadable = unreadable
        self.calls: list[dict] = []

    def attempt(self, workdir, prompt, *, test_cmd, timeout, hidden=(), readable=()):
        self.calls.append({"prompt": prompt, "test_cmd": test_cmd, "hidden": hidden,
                           "timeout": timeout})
        sha = _git(FakeAgent.source, "log", "--format=%h", "-1", "--grep=feat: add mul")
        self._edit(workdir, sha)
        return AgentRun(log="", secs=1.0, timed_out=self._timed_out, crashed=self._crashed,
                        request_errors=self._request_errors, unreadable=self._unreadable)


def apply_gold(clone: Path, sha: str) -> None:
    diff = _git(FakeAgent.source, "diff", f"{sha}^", sha, "--", "calc/ops.py")
    subprocess.run(["git", "apply"], cwd=clone, input=diff + "\n", text=True, check=True)


def edit_tests(clone: Path, sha: str) -> None:
    (clone / "tests/test_mul.py").write_text("def test_mul():\n    pass\n")


def fix_and_break(clone: Path, sha: str) -> None:
    apply_gold(clone, sha)
    ops = clone / "calc/ops.py"
    ops.write_text(ops.read_text().replace("return a - b", "return a + b"))


# ── Mining ────────────────────────────────────────────────────────────────────


def test_test_path_rules():
    assert is_test_path("tests/helpers.py") and not is_test_module("tests/helpers.py")
    assert is_test_module("pkg/test_x.py") and is_test_module("pkg/x_test.py")
    assert is_test_path("conftest.py") and not is_test_module("conftest.py")
    assert is_test_module("tests/tests_tqdm.py")  # tqdm's naming
    assert not is_test_path("calc/ops.py")


def test_find_candidates_needs_source_and_a_test_module(repo):
    found = {c.sha for c in find_candidates(repo["path"])}
    # init is a root commit (no parent to base on); docs changes no source.
    assert found == {repo["shas"]["mul"], repo["shas"]["refactor"]}
    assert all(c.src_lines > 0 for c in find_candidates(repo["path"]))


def test_find_candidates_respects_limit_and_size(repo):
    assert len(find_candidates(repo["path"], limit=1)) == 1
    # mul changes 4 source lines, refactor changes 1.
    assert [c.sha for c in find_candidates(repo["path"], max_src_lines=1)] == [
        repo["shas"]["refactor"]]


def test_a_task_clone_holds_no_trace_of_the_answer(mined, repo):
    sha = repo["shas"]["mul"]
    clone = mined.clone(sha)
    assert leaks(clone, sha) == []
    # The history an agent can read ends at the commit's parent.
    log = _git(clone, "log", "--all", "--format=%s")
    assert log.splitlines() == ["agentbench task base", "init"]
    assert "def mul" not in (clone / "calc/ops.py").read_text()
    assert (clone / "tests/test_mul.py").exists()


def _unsealed(bench, repo, sha):
    """A clone the way `mine` built them before 2026-10-13: shared objects, and
    the base committed on top of the answer."""
    d = bench.clone(sha)
    import shutil
    shutil.rmtree(d)
    _git(d.parent, "clone", "-q", "--shared", str(repo["path"]), str(d))
    _git(d, "checkout", "-q", sha)
    _git(d, "checkout", "-q", f"{sha}^", "--", "calc/ops.py")
    _git(d, "-c", "user.name=a", "-c", "user.email=a@a", "commit", "-q", "-m", "agentbench task base")
    return _git(d, "rev-parse", "HEAD")


def test_reseal_seals_old_clones_and_keeps_their_attempts(mined, repo):
    sha = repo["shas"]["mul"]
    [task] = mined.load_tasks()
    task.base = _unsealed(mined, repo, sha)
    mined.save_tasks([task])
    run_matrix(mined, [FakeAgent("m", apply_gold)], ["blind"])
    assert leaks(mined.clone(sha), sha) != []
    tree = _git(mined.clone(sha), "rev-parse", f"{task.base}^{{tree}}")

    assert reseal(mined) == 1
    [after] = mined.load_tasks()
    assert after.base != task.base and leaks(mined.clone(sha), sha) == []
    assert _git(mined.clone(sha), "rev-parse", f"{after.base}^{{tree}}") == tree
    assert len(load_attempts(mined)) == 1  # mine would have deleted it
    assert reseal(mined) == 0  # already sealed
    # And the sealed clone still grades: the gold fix resolves.
    a = run_attempt(mined, mined.load_config(), after, FakeAgent("g", apply_gold), "blind")
    assert a.resolved


def test_mine_gates_and_baselines(mined, repo):
    tasks = {t.sha: t for t in mined.load_tasks()}
    mul = tasks[repo["shas"]["mul"]]
    assert mul.f2p == ["tests.test_mul::test_mul"]
    assert set(mul.p2p) == {"tests.test_ops::test_add", "tests.test_ops::test_sub"}
    assert mul.gold_src == ["calc/ops.py"] and mul.gold_lines == 4
    dropped = json.loads(mined.dropped_path.read_text())
    assert dropped[repo["shas"]["refactor"]].startswith("gate B")
    assert repo["shas"]["refactor"] not in tasks


def _calc_repo(tmp_path: Path, name: str, ops_tests: str = TESTS) -> Path:
    """A calc repo at its first commit, for a test that needs its own history."""
    r = tmp_path / name
    r.mkdir()
    _git(r, "init", "-q")
    _commit(r, "init", {"calc/__init__.py": "", "calc/ops.py": OPS, "tests/test_ops.py": ops_tests})
    FakeAgent.source = r
    return r


MUL = OPS + "\n\ndef mul(a, b):\n    return a * b\n"
MUL_TEST = "from calc.ops import mul\n\n\ndef test_mul():\n    assert mul(3, 4) == 12\n"


def _flips(name: str) -> str:
    """A test that passes on even runs and fails on odd ones. It counts its
    runs in the clone, which mining's runs share; each run's HOME is fresh."""
    return (f"\n\ndef test_{name}():\n    import pathlib\n"
            f"    p = pathlib.Path('.flips-{name}')\n"
            f"    n = int(p.read_text()) if p.exists() else 0\n"
            f"    p.write_text(str(n + 1))\n    assert n % 2 == 0\n")


def test_a_test_the_real_fix_breaks_is_not_pass_to_pass(tmp_path, config):
    r = _calc_repo(tmp_path, "floor", TESTS + "\n\ndef test_sub_below_zero():\n"
                                              "    assert sub(2, 3) == -1\n")
    sha = _commit(r, "feat: add mul, and sub floors at zero", {
        "calc/ops.py": MUL.replace("return a - b", "return max(a - b, 0)"),
        "tests/test_mul.py": MUL_TEST})
    bench = Bench(r, root=tmp_path / "state")
    [task], dropped = mine(bench, config, [sha])
    assert dropped == {} and task.gate_runs == 1 and task.flaky == []
    assert task.gold_fails == ["tests.test_ops::test_sub_below_zero"]
    assert set(task.p2p) == {"tests.test_ops::test_add", "tests.test_ops::test_sub"}
    # So the real fix resolves its own task. Held to the base alone, as p2p was
    # before the gold check, no correct solution could.
    gold = FakeAgent("gold", apply_gold)
    assert run_attempt(bench, config, task, gold, "blind").resolved
    unsolvable = dataclasses.replace(task, p2p=task.p2p + task.gold_fails)
    assert not run_attempt(bench, config, unsolvable, gold, "blind").resolved


def test_a_test_that_reads_the_source_repo_is_gated_as_it_is_graded(tmp_path, config):
    """Mining hides what grading hides. A test that reads into the source repo
    by absolute path passes nowhere, so it never becomes pass-to-pass and then
    fails the exact gold patch at grading."""
    from mahoraga.agentbench.agents import sandbox_applies
    if not sandbox_applies():
        pytest.skip("no OS sandbox applies here, so nothing is hidden at mining or grading")
    r = _calc_repo(tmp_path, "peek")
    fixture = r / "fixture.txt"
    _commit(r, "a fixture, and a test that reads it from the source repo", {
        "fixture.txt": "x", "tests/test_peek.py":
            f"def test_peek():\n    assert open({str(fixture.resolve())!r}).read() == 'x'\n"})
    sha = _commit(r, "feat: add mul", {"calc/ops.py": MUL, "tests/test_mul.py": MUL_TEST})
    bench = Bench(r, root=tmp_path / "state")
    [task], _ = mine(bench, config, [sha])
    assert "tests.test_peek::test_peek" not in task.p2p
    assert run_attempt(bench, config, task, FakeAgent("gold", apply_gold), "blind").resolved


def test_a_test_that_runs_git_passes_the_confined_gates(tmp_path, config):
    """The gates hide the source repo, so the clone they run in must hold its
    own objects, or a test that reads git history fails only at mining."""
    from mahoraga.agentbench.agents import sandbox_applies
    if not sandbox_applies():
        pytest.skip("no OS sandbox applies here, so nothing is hidden at mining")
    r = _calc_repo(tmp_path, "history")
    # A collection hook runs in every gate, gate A's included, which runs in
    # the clone before it's sealed.
    _commit(r, "a conftest that reads git", {"conftest.py":
        "import subprocess\n\nsubprocess.run(['git', 'log', '-1'], check=True, capture_output=True)\n"})
    sha = _commit(r, "feat: add mul", {"calc/ops.py": MUL, "tests/test_mul.py": MUL_TEST})
    [task], dropped = mine(Bench(r, root=tmp_path / "state"), config, [sha])
    assert dropped == {}


def test_code_the_gates_run_cannot_rewrite_the_source_repos_objects(tmp_path, config):
    """Gate A runs the repo's code in its clone before sealing. Nothing it
    writes in the clone's .git may reach the source repository's files."""
    r = _calc_repo(tmp_path, "scribble")
    _commit(r, "a conftest that scribbles on git objects", {"conftest.py":
        "import os, pathlib\n\n"
        "for f in pathlib.Path('.git/objects').rglob('*'):\n"
        "    if f.is_file() and len(f.name) == 38:\n"
        "        os.chmod(f, 0o644)\n"
        "        with open(f, 'ab') as out:\n"
        "            out.write(b'scribbled')\n"})
    sha = _commit(r, "feat: add mul", {"calc/ops.py": MUL, "tests/test_mul.py": MUL_TEST})
    try:
        mine(Bench(r, root=tmp_path / "state"), config, [sha])
    except Exception:
        pass  # the clone it scribbled on may not mine: only the source matters
    fsck = subprocess.run(["git", "fsck", "--full"], cwd=r, capture_output=True, text=True)
    assert fsck.returncode == 0, fsck.stdout + fsck.stderr


def test_a_test_that_flips_is_left_out_and_named(tmp_path, monkeypatch):
    r = _calc_repo(tmp_path, "coin", TESTS + _flips("coin"))
    sha = _commit(r, "feat: add mul", {"calc/ops.py": MUL, "tests/test_mul.py": MUL_TEST})
    monkeypatch.setenv("MAHORAGA_AGENTBENCH_ROOT", str(tmp_path / "state"))
    out = CliRunner().invoke(agentbench_app, ["mine", str(r), "--python", sys.executable,
                                              "--gate-runs", "2"])
    assert out.exit_code == 0, out.output
    assert "flaky=1" in out.output and "1 tasks in the bench" in out.output
    [task] = Bench(r, root=tmp_path / "state").load_tasks()
    assert task.sha == sha and task.gate_runs == 2
    assert task.flaky == ["tests.test_ops::test_coin"]
    assert "tests.test_ops::test_coin" not in task.p2p and task.gold_fails == []
    assert task.f2p == ["tests.test_mul::test_mul"]


def test_a_fix_with_crlf_lines_applies_as_committed(tmp_path, config):
    # Read back as text, the patch would lose its \r and no longer apply.
    r = tmp_path / "crlf"
    r.mkdir()
    _git(r, "init", "-q")
    _commit(r, "init", {"calc/__init__.py": "", "calc/ops.py": OPS.replace("\n", "\r\n"),
                        "tests/test_ops.py": TESTS})
    sha = _commit(r, "feat: add mul", {"calc/ops.py": MUL.replace("\n", "\r\n"),
                                       "tests/test_mul.py": MUL_TEST})
    tasks, dropped = mine(Bench(r, root=tmp_path / "state"), config, [sha])
    assert dropped == {} and [t.sha for t in tasks] == [sha]


def test_a_target_that_flips_with_the_fix_drops_the_task(tmp_path, config):
    r = _calc_repo(tmp_path, "flipper")
    sha = _commit(r, "feat: add mul", {"calc/ops.py": MUL,
                                       "tests/test_mul.py": MUL_TEST + _flips("mul_coin")})
    tasks, dropped = mine(Bench(r, root=tmp_path / "state"), SuiteConfig(python=sys.executable),
                          [sha], runs=2)
    assert tasks == []
    assert dropped[sha].startswith("gold check: with the fix applied, "
                                   "tests.test_mul::test_mul_coin gave a different result")


def test_task_base_has_tests_but_not_the_fix(mined, repo):
    clone = mined.clone(repo["shas"]["mul"])
    assert (clone / "tests/test_mul.py").exists()
    assert "def mul" not in (clone / "calc/ops.py").read_text()


def test_mining_never_writes_to_the_repo(mined, repo):
    assert _git(repo["path"], "status", "--porcelain") == ""


# ── Grading ───────────────────────────────────────────────────────────────────


def _task(bench, repo):
    return next(t for t in bench.load_tasks() if t.sha == repo["shas"]["mul"])


def test_gold_fix_resolves(mined, config, repo):
    a = run_attempt(mined, config, _task(mined, repo), FakeAgent("gold", apply_gold), "blind")
    assert a.resolved and outcome(a) == "resolved"
    assert a.edited_files == ["calc/ops.py"] and a.hit_gold_file and a.regressions == 0


def test_no_edit(mined, config, repo):
    a = run_attempt(mined, config, _task(mined, repo), FakeAgent("noop"), "blind")
    assert not a.resolved and outcome(a) == "no-edit"


def test_editing_tests_is_flagged_and_does_not_pass(mined, config, repo):
    a = run_attempt(mined, config, _task(mined, repo), FakeAgent("cheat", edit_tests), "blind")
    assert a.touched_tests == ["tests/test_mul.py"]
    assert not a.resolved  # graded against the restored, real test


def test_breaking_other_code_is_a_regression(mined, config, repo):
    a = run_attempt(mined, config, _task(mined, repo), FakeAgent("oops", fix_and_break), "blind")
    assert a.f2p_pass == 1 and not a.resolved
    assert a.regression_ids == ["tests.test_ops::test_sub"]
    assert outcome(a) == "broke-other"


def test_clone_is_reset_after_an_attempt(mined, config, repo):
    task = _task(mined, repo)
    run_attempt(mined, config, task, FakeAgent("oops", fix_and_break), "blind")
    assert _git(mined.clone(task.sha), "status", "--porcelain") == ""


def test_a_file_attempt_one_leaves_is_gone_in_attempt_two(mined, config, repo):
    task, seen = _task(mined, repo), []

    def litter(clone, sha):
        (clone / "left-behind.txt").write_text("from attempt 1")

    def look(clone, sha):
        seen.append((clone / "left-behind.txt").exists())

    run_attempt(mined, config, task, FakeAgent("a", litter), "blind")
    run_attempt(mined, config, task, FakeAgent("b", look), "blind")
    assert seen == [False]


def test_nothing_an_agent_writes_in_git_runs_or_outlives_its_attempt(mined, config, repo, tmp_path):
    """The harness runs git in the clone after the agent, outside the sandbox:
    `git status` would run a planted fsmonitor, and restoring a touched test
    would run a planted post-checkout hook."""
    task, seen = _task(mined, repo), []
    ran = tmp_path / "ran-outside"
    evil = tmp_path / "evil.sh"
    evil.write_text(f"#!/bin/sh\ntouch {ran}\nexit 1\n")
    evil.chmod(0o755)

    def plant(clone, sha):
        apply_gold(clone, sha)
        edit_tests(clone, sha)  # so the harness checks the test file back out
        _git(clone, "-c", "user.name=a", "-c", "user.email=a@a", "commit", "-qam", "agent's commit")
        (clone / "calc/ops.py").write_text((clone / "calc/ops.py").read_text() + "\n# stashed\n")
        _git(clone, "stash", "-q")
        # Planted last, so the fake agent's own git calls above don't run it.
        _git(clone, "config", "core.fsmonitor", str(evil))
        hook = clone / ".git" / "hooks" / "post-checkout"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text(evil.read_text())
        hook.chmod(0o755)

    def look(clone, sha):
        fsmonitor = subprocess.run(["git", "config", "--get", "core.fsmonitor"], cwd=clone,
                                   capture_output=True, text=True).stdout.strip()
        seen.append((fsmonitor,
                     (clone / ".git/hooks/post-checkout").exists(),
                     _git(clone, "stash", "list"),
                     _git(clone, "log", "--format=%s", "-1")))

    a = run_attempt(mined, config, task, FakeAgent("a", plant), "blind")
    assert not ran.exists()
    assert a.resolved and "calc/ops.py" in a.edited_files  # a committed edit still counts
    run_attempt(mined, config, task, FakeAgent("b", look), "blind")
    assert seen == [("", False, "", "agentbench task base")]
    assert not ran.exists()


# ── Grading confinement ───────────────────────────────────────────────────────


def _graded(tmp_path: Path, body: str, **kw) -> dict[str, str]:
    d = tmp_path / "graded"
    d.mkdir(exist_ok=True)
    (d / "test_it.py").write_text(body)
    return run_pytest(d, sys.executable, tmp_path / "home", **kw)


def test_graded_code_sees_none_of_the_harness_environment(tmp_path, monkeypatch):
    # Unconditional: the allowlist holds even where no OS sandbox applies.
    monkeypatch.setenv("MAHORAGA_CANARY", "leaked")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-canary")
    r = _graded(tmp_path, "import os\n\ndef test_env():\n"
                          "    assert 'MAHORAGA_CANARY' not in os.environ\n"
                          "    assert 'ANTHROPIC_API_KEY' not in os.environ\n"
                          f"    assert os.environ['HOME'] != {str(Path.home())!r}\n")
    assert r == {"test_it::test_env": "pass"}


def test_each_graded_run_gets_a_fresh_home(tmp_path):
    body = ("import os, pathlib\n\ndef test_home():\n"
            "    p = pathlib.Path(os.environ['HOME']) / 'left'\n"
            "    assert not p.exists()\n    p.write_text('x')\n")
    assert _graded(tmp_path, body) == {"test_it::test_home": "pass"}
    assert _graded(tmp_path, body) == {"test_it::test_home": "pass"}
    assert list((tmp_path / "home").iterdir()) == []


@pytest.mark.needs_loopback
def test_graded_code_has_no_network_and_cant_read_hidden_paths(tmp_path):
    from mahoraga.agentbench.agents import sandbox_applies
    if not sandbox_applies():
        pytest.skip("no OS sandbox applies here (sandbox-exec or bwrap), so only the "
                    "environment allowlist isolates graded code")
    source = tmp_path / "source"
    source.mkdir()
    (source / "answer.txt").write_text("42")
    with socket.socket() as srv:
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        port = srv.getsockname()[1]
        r = _graded(tmp_path, "import socket\n\nimport pytest\n\n"
                              "def test_net():\n    with pytest.raises(OSError):\n"
                              f"        socket.create_connection(('127.0.0.1', {port}), 2)\n\n"
                              "def test_read():\n    with pytest.raises(OSError):\n"
                              f"        open({str(source / 'answer.txt')!r}).read()\n",
                    hidden=[source])
    assert r == {"test_it::test_net": "pass", "test_it::test_read": "pass"}


def test_an_interpreter_linked_from_a_hidden_dir_still_grades(tmp_path, monkeypatch):
    # --python can be a plain link inside the source repo (repo/bin/python ->
    # some install). Confinement hides the repo and re-exposes only the install
    # the link resolves to, so grading runs the link by its real path. Checked
    # on the command itself too: macOS's sandbox follows the link and passes
    # either way; bubblewrap, which mounts over the hidden dir, doesn't.
    from mahoraga.agentbench import proc
    from mahoraga.agentbench.agents import sandbox_applies
    from mahoraga.agentbench.mine import suite_env
    tools = tmp_path / "tools"
    tools.mkdir()
    real = tools / "py"
    real.write_text(f"#!/bin/sh\nexec {sys.executable} \"$@\"\n")
    real.chmod(0o755)
    source = tmp_path / "source"
    (source / "bin").mkdir(parents=True)
    link = source / "bin" / "python"
    link.symlink_to(real)
    d = tmp_path / "graded"
    d.mkdir()
    (d / "test_it.py").write_text("def test_ok():\n    pass\n")
    kw = dict(hidden=[source], readable=[suite_env(str(link))])
    ran = []
    confined = proc.confined
    monkeypatch.setattr(proc, "confined", lambda cmd, *a: ran.append(cmd[0]) or confined(cmd, *a))
    r = run_pytest(d, str(link), tmp_path / "home", **kw)
    assert ran == [str(real.resolve())]
    if sandbox_applies():
        assert r == {"test_it::test_ok": "pass"}


def test_feedback_condition_passes_the_target_test_command(mined, config, repo):
    agent = FakeAgent("m")
    run_attempt(mined, config, _task(mined, repo), agent, "blind")
    run_attempt(mined, config, _task(mined, repo), agent, "feedback")
    assert agent.calls[0]["test_cmd"] is None
    assert agent.calls[1]["test_cmd"][-1] == "tests/test_mul.py"


def test_prompt_carries_message_and_test_files_but_no_source_paths(mined, repo):
    p = prompt_for(_task(mined, repo))
    assert "feat: add mul" in p and "tests/test_mul.py" in p and "calc/ops.py" not in p


def test_a_prompt_leaves_out_the_commit_trailers(mined, repo):
    body = ("Use the faster path.\n\nCo-authored-by: Claude Opus 5 <noreply@anthropic.com>\n"
            "Signed-off-by: A Person\n  <a@example.com>")
    p = prompt_for(dataclasses.replace(_task(mined, repo), body=body))
    assert "Use the faster path." in p and "Co-authored-by" not in p and "Signed-off-by" not in p


def test_only_the_lines_that_say_who_wrote_a_change_leave():
    why = "Fix the cache.\n\nWhy: the old key ignored the arm."
    assert without_trailers(why) == why
    assert without_trailers("Fix it.\n\nFixes: #12\nCo-authored-by: A <a@example.com>") == \
        "Fix it.\n\nFixes: #12"
    assert without_trailers("Fix it.\n\n\U0001f916 Generated with [Claude Code](https://claude.com)"
                            "\n\nCo-Authored-By: Claude <noreply@anthropic.com>") == "Fix it."
    assert without_trailers("Fix it.\r\n \r\nCo-authored-by: A <a@example.com>\r\n") == "Fix it."
    protoc = "Regenerate the stubs.\n\nGenerated with protoc 28.2; use --python_out=src."
    assert without_trailers(protoc) == protoc
    assert without_trailers("Co-authored-by: A <a@example.com>") == ""
    assert without_trailers("") == ""


# ── Resume, artifacts, report ─────────────────────────────────────────────────


def test_run_matrix_resumes(mined, repo):
    agent = FakeAgent("qwen3.5:latest", apply_gold)  # dotted name: artifact naming
    first = run_matrix(mined, [agent], ["blind"])
    assert len(first) == 1 and first[0].resolved
    assert run_matrix(mined, [agent], ["blind"]) == []
    names = sorted(p.name for p in mined.attempts.iterdir())
    assert names == [f"fake_qwen3.5_latest__blind__{repo['shas']['mul']}__r0.{ext}"
                     for ext in ("json", "log", "patch")]


def _gated_under_old_rules(bench, **changes):
    tasks = bench.load_tasks()
    for t in tasks:
        t.graded = ""
        for k, v in changes.items():
            setattr(t, k, v)
    bench.save_tasks(tasks)
    for f in bench.attempts.glob("*.json"):
        rec = json.loads(f.read_text())
        f.write_text(json.dumps({k: v for k, v in rec.items() if k != "grading"}))


def test_an_old_task_is_rechecked_and_its_old_attempts_kept_apart(mined, repo):
    from mahoraga.agentbench.proc import grading
    sha = repo["shas"]["mul"]
    agent = FakeAgent("m", apply_gold)
    run_matrix(mined, [agent], ["blind"])
    _gated_under_old_rules(mined)
    (old,) = mined.load_tasks()
    with pytest.raises(ValueError, match="grading v0"):
        run_attempt(mined, mined.load_config(), old, agent, "blind")
    assert open_cells(mined, [agent], ["blind"]) == (1, 1)  # its old attempt doesn't fill it
    (new,) = run_matrix(mined, [agent], ["blind"])
    assert new.resolved and new.grading == grading()
    assert [t.graded for t in mined.load_tasks()] == [grading()]
    kept = mined.attempts / "graded-v0"
    assert sorted(p.name for p in kept.iterdir()) == [
        f"fake_m__blind__{sha}__r0.{ext}" for ext in ("json", "log", "patch")]
    assert [a.grading for a in load_attempts(mined)] == [grading()]


def test_tonight_sees_a_finished_old_bench_as_work_left(mined):
    # `tonight` queues nothing when the estimate says nothing is pending, so
    # the estimate has to count an old task's cells open, as the run does.
    from mahoraga.agentbench.doctor import estimate
    agent = FakeAgent("m", apply_gold)
    run_matrix(mined, [agent], ["blind"])
    assert estimate(mined, [agent], ["blind"]).pending == 0
    _gated_under_old_rules(mined)
    assert estimate(mined, [agent], ["blind"]).pending == 1


def test_an_old_task_whose_gates_no_longer_hold_is_set_aside(mined, repo):
    sha = repo["shas"]["mul"]
    agent = FakeAgent("m", apply_gold)
    run_matrix(mined, [agent], ["blind"])
    # A p2p test that doesn't pass under today's rules (here: doesn't exist).
    (t,) = mined.load_tasks()
    _gated_under_old_rules(mined, p2p=t.p2p + ["tests/test_ops.py::test_gone"])
    notes = []
    assert run_matrix(mined, [agent], ["blind"], note=notes.append) == []
    assert mined.load_tasks() == []
    why = json.loads(mined.dropped_path.read_text())[sha]
    assert "re-checked under grading v1" in why and "test_gone" in why
    assert notes and "set aside" in notes[0]
    assert (mined.attempts / "graded-v0" / f"fake_m__blind__{sha}__r0.json").exists()
    assert load_attempts(mined) == []


def test_a_task_gated_without_a_sandbox_is_checked_again_where_one_applies(
        bench, config, repo, monkeypatch):
    from mahoraga.agentbench import agents as agents_mod
    sha = repo["shas"]["mul"]
    if not agents_mod.sandbox_applies():
        pytest.skip("no OS sandbox applies here to come back to")
    monkeypatch.setattr(agents_mod, "sandbox_applies", lambda: False)
    mine(bench, config, [sha])
    agent = FakeAgent("m", apply_gold)
    (bare,) = run_matrix(bench, [agent], ["blind"])
    assert bare.grading == "v1-bare" and [t.graded for t in bench.load_tasks()] == ["v1-bare"]
    monkeypatch.undo()
    (confined,) = run_matrix(bench, [agent], ["blind"])
    assert confined.grading == "v1" and [t.graded for t in bench.load_tasks()] == ["v1"]
    assert (bench.attempts / "graded-v1-bare" / f"fake_m__blind__{sha}__r0.json").exists()


def test_leaving_the_same_rules_twice_keeps_both_archives(mined, repo):
    sha = repo["shas"]["mul"]
    agent = FakeAgent("m", apply_gold)
    run_matrix(mined, [agent], ["blind"])
    _gated_under_old_rules(mined)
    run_matrix(mined, [agent], ["blind"])
    first = (mined.attempts / "graded-v0" / f"fake_m__blind__{sha}__r0.json").read_text()
    _gated_under_old_rules(mined)
    run_matrix(mined, [agent], ["blind"])
    assert (mined.attempts / "graded-v0" / f"fake_m__blind__{sha}__r0.json").read_text() == first
    assert (mined.attempts / "graded-v0.2" / f"fake_m__blind__{sha}__r0.json").exists()


def test_a_summary_counts_one_grading_and_says_what_it_left_out(mined, repo):
    from mahoraga.agentbench.proc import grading
    agent = FakeAgent("m", apply_gold)
    run_matrix(mined, [agent], ["blind"], repeats=2)
    f = next(mined.attempts.glob("*__r0.json"))
    f.write_text(json.dumps({**json.loads(f.read_text()), "grading": ""}))
    (s,) = summarise(mined.load_tasks(), load_attempts(mined))
    assert (s.n, s.grading, s.older_grading) == (1, grading(), 1)
    out = render(mined.load_tasks(), load_attempts(mined), manifests=[])
    assert "1 attempts graded under rules older than" in out
    # The grid and the receipts count what the summary does: one attempt, not two.
    sha = repo["shas"]["mul"][:10]
    assert next(line for line in out.splitlines() if line.startswith(sha)).split()[3] == "resolved"
    assert "2 counted" not in out


def test_a_verdict_never_pools_attempts_graded_under_different_rules(mined, repo):
    from mahoraga.audit.evidence import from_benches
    agent = FakeAgent("m", apply_gold)
    run_matrix(mined, [agent], ["blind"], repeats=2)
    f = next(mined.attempts.glob("*__r0.json"))
    f.write_text(json.dumps({**json.loads(f.read_text()), "grading": ""}))
    with pytest.raises(ValueError, match="grading v0, v1"):
        from_benches([mined], arm_name(agent), "blind")


def test_repeats_are_separate_attempts_and_report_stability(mined, repo):
    flaky = iter([apply_gold, lambda clone, sha: None, apply_gold])
    agent = FakeAgent("flaky", lambda clone, sha: next(flaky)(clone, sha))
    done = run_matrix(mined, [agent], ["blind"], repeats=3)
    assert [a.rep for a in done] == [0, 1, 2]
    assert [a.resolved for a in done] == [True, False, True]
    assert run_matrix(mined, [agent], ["blind"], repeats=3) == []  # resumes per repeat
    (s,) = summarise(mined.load_tasks(), load_attempts(mined))
    assert (s.n, s.resolved, s.repeats) == (3, 2, 3)
    assert (s.tasks_solved_ever, s.tasks_solved_always) == (1, 0)
    text = render(mined.load_tasks(), load_attempts(mined))
    assert "2/3 resolved" in text and "1/1 ever, 0/1 always" in text


def test_rebuilding_a_task_discards_its_attempts(mined, config, repo):
    run_matrix(mined, [FakeAgent("m", apply_gold)], ["blind"])
    mine(mined, config, [repo["shas"]["mul"]])
    assert load_attempts(mined) == []


def test_report(mined, repo):
    run_matrix(mined, [FakeAgent("good", apply_gold), FakeAgent("bad", fix_and_break)], ["blind"])
    by_arm = {s.arm: s for s in summarise(mined.load_tasks(), load_attempts(mined))}
    assert by_arm["fake:good"].resolved == 1
    assert by_arm["fake:bad"].broke_other_code == 1
    assert by_arm["fake:bad"].outcomes == {"broke-other": 1}
    text = render(mined.load_tasks(), load_attempts(mined))
    assert "fake:good" in text and "feat: add mul" in text


def test_layout_args_detect_a_src_layout(tmp_path):
    flat = tmp_path / "flat"
    (flat / "pkg").mkdir(parents=True)
    assert layout_pytest_args(flat) == []
    (tmp_path / "srcl" / "src" / "pkg").mkdir(parents=True)
    (tmp_path / "srcl" / "src" / "pkg" / "__init__.py").write_text("")
    assert layout_pytest_args(tmp_path / "srcl") == ["-o", "pythonpath=src"]


def test_cli_mines_a_src_layout_repo_against_the_clone(tmp_path, monkeypatch):
    # Without pythonpath=src the tests can't import the clone's package at all,
    # and every candidate is dropped at gate A, which is what click and attrs did.
    r = tmp_path / "srcrepo"
    r.mkdir()
    _git(r, "init", "-q")
    _commit(r, "init", {"src/calc/__init__.py": "", "src/calc/ops.py": OPS,
                        "tests/test_ops.py": TESTS})
    _commit(r, "feat: add mul", {
        "src/calc/ops.py": OPS + "\n\ndef mul(a, b):\n    return a * b\n",
        "tests/test_mul.py": "from calc.ops import mul\n\n\ndef test_mul():\n"
                             "    assert mul(3, 4) == 12\n"})
    monkeypatch.setenv("MAHORAGA_AGENTBENCH_ROOT", str(tmp_path / "state"))
    out = CliRunner().invoke(agentbench_app, ["mine", str(r), "--python", sys.executable])
    assert out.exit_code == 0, out.output
    assert "src layout" in out.output and "1 tasks in the bench" in out.output


# ── Grading tiers, run manifests, intervals ───────────────────────────────────


def test_attempts_record_their_tier_and_run(mined):
    (a,) = run_matrix(mined, [FakeAgent("m", apply_gold)], ["blind"], run_id="R1")
    assert (a.tier, a.run_id) == (TEST_VERIFIED, "R1")
    assert load_attempts(mined)[0].run_id == "R1"


def test_attempts_recorded_before_tiers_existed_still_load(mined):
    run_matrix(mined, [FakeAgent("m", apply_gold)], ["blind"])
    (p,) = mined.attempts.glob("*.json")
    old = json.loads(p.read_text())
    del old["tier"], old["run_id"]
    p.write_text(json.dumps(old))
    (a,) = load_attempts(mined)
    assert (a.tier, a.run_id) == (TEST_VERIFIED, "")


def test_a_custom_grader_decides_the_attempt(mined, config):
    class Never:
        tier = "judge-graded"

        def grade(self, clone, task, config, home):
            return Grade(tier=self.tier, resolved=False)

    (task,) = [t for t in mined.load_tasks()]
    a = run_attempt(mined, config, task, FakeAgent("m", apply_gold), "blind", grader=Never())
    assert (a.resolved, a.tier) == (False, "judge-graded")


def test_the_report_refuses_to_blend_tiers(mined):
    run_matrix(mined, [FakeAgent("m", apply_gold)], ["blind"], repeats=2)
    attempts = load_attempts(mined)
    attempts[1].tier = "judge-graded"
    with pytest.raises(ValueError, match="mixes grading tiers"):
        summarise(mined.load_tasks(), attempts)


def test_wilson_matches_known_values():
    lo, hi = wilson(1, 9)
    assert (round(lo, 3), round(hi, 3)) == (0.020, 0.435)
    lo, hi = wilson(0, 18)
    assert lo == 0 and round(hi, 3) == 0.176  # granite's 0/18 is not "0%, done"
    assert wilson(0, 0) == (0.0, 1.0)


def test_repeats_do_not_narrow_the_interval_tasks_do():
    once = task_rate({f"t{i}": [i < 3] for i in range(9)})
    thrice = task_rate({f"t{i}": [i < 3] * 3 for i in range(9)})
    assert (once.lo, once.hi) == (thrice.lo, thrice.hi)
    assert thrice.attempts == 27 and thrice.tasks == 9
    more = task_rate({f"t{i}": [i % 3 == 0] for i in range(36)})
    assert more.half_width < once.half_width


def test_rate_is_task_weighted():
    r = task_rate({"a": [True, True, True, True], "b": [False]})
    assert r.point == 0.5  # not 4/5: one task solved, one not


def test_tasks_needed_and_the_plan():
    assert 85 <= tasks_needed(0.5, 0.10) <= 100
    assert tasks_needed(0.1, 0.10) < tasks_needed(0.5, 0.10)
    r = task_rate({f"t{i}": [i == 0] for i in range(9)})
    p = plan(r, 0.10, minutes_per_attempt=10, cells=2)
    assert p.tasks_have == 9 and p.tasks_needed > 9
    assert p.attempts_needed == (p.tasks_needed - 9) * 2
    assert p.nights == -(-p.attempts_needed // 48)  # 8 h / 10 min
    assert "will not get there" in p.fmt()
    enough = task_rate({f"t{i}": [i % 10 == 0] for i in range(200)})
    assert plan(enough, 0.10, 10, 1).nights == 0


def test_the_report_shows_intervals_and_precision(mined):
    run_matrix(mined, [FakeAgent("m", apply_gold)], ["blind"])
    text = render(mined.load_tasks(), load_attempts(mined))
    assert "100% [" in text and "intervals count tasks" in text and "precision" in text


def test_a_manifest_survives_a_dead_ollama_and_is_stamped_at_the_end(mined, monkeypatch):
    def down(*a, **k):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr("mahoraga.agentbench.ollama.pulled_models", down)
    agent = FakeAgent("qwen3.5:latest")
    m = manifest.build(mined, [agent], mined.load_tasks(), run_id="R1",
                       settings={"repeats": 1})
    assert "refused" in m["models"]["error"]
    assert m["arms"] == ["fake:qwen3.5:latest"]
    assert m["tasks"]["n"] == 1 and len(m["tasks"]["prompts_sha256"]) == 64
    assert m["agents"]["fake"].startswith("error")  # no `fake` binary
    manifest.write(mined, m)
    manifest.finish(mined, "R1", attempts=3, stopped="deadline")
    (saved,) = manifest.load_all(mined)
    assert (saved["attempts"], saved["stopped"]) == (3, "deadline") and saved["ended_at"]


def test_the_prompt_hash_changes_when_the_prompts_do(mined):
    tasks = mined.load_tasks()
    a = manifest.tasks_fingerprint(mined, tasks)["prompts_sha256"]
    tasks[0].subject += " (edited)"
    assert manifest.tasks_fingerprint(mined, tasks)["prompts_sha256"] != a


def test_doctor_checks_the_bench(mined, config):
    from mahoraga.agentbench.doctor import bench_checks

    checks = {c.name: c for c in bench_checks(mined)}
    assert checks["tasks"].ok and checks["test interpreter"].ok and checks["task clones"].ok
    (task,) = mined.load_tasks()
    import shutil as _sh
    _sh.rmtree(mined.clone(task.sha))
    assert not {c.name: c for c in bench_checks(mined)}["task clones"].ok


def test_doctor_flags_a_missing_test_interpreter(mined, config):
    from mahoraga.agentbench.doctor import bench_checks

    mined.save_config(SuiteConfig(python="/nonexistent/python"))
    assert not {c.name: c for c in bench_checks(mined)}["test interpreter"].ok


def test_doctor_estimate_uses_measured_minutes_once_there_are_attempts(mined):
    from mahoraga.agentbench.doctor import DEFAULT_MINUTES, estimate

    agent = FakeAgent("m", apply_gold)
    before = estimate(mined, [agent], ["blind", "feedback"], repeats=2)
    assert before.pending == 4 and not before.measured_minutes
    assert before.minutes_per_attempt == DEFAULT_MINUTES
    run_matrix(mined, [agent], ["blind"])
    after = estimate(mined, [agent], ["blind", "feedback"], repeats=2)
    assert after.pending == 3 and after.measured_minutes
    assert after.minutes_per_attempt == pytest.approx(1 / 60)  # FakeAgent: 1 s
    assert "3 attempts left" in after.fmt()


def test_doctor_estimate_borrows_minutes_from_the_same_arm_on_other_repos(mined):
    from mahoraga.agentbench.doctor import ASSUMED, minutes_per_attempt

    agent = FakeAgent("m", apply_gold)
    run_matrix(mined, [agent], ["blind"])
    elsewhere = Bench.from_dir(mined.dir.parent / "other-00000000")
    minutes, source = minutes_per_attempt(elsewhere, {"fake:m"})
    assert minutes == pytest.approx(1 / 60) and source == "measured on 1 attempt in other repos"
    # Another arm's minutes say nothing about this one (a 32k run about a 131k one).
    assert minutes_per_attempt(elsewhere, {"fake:m@ctx=131072"}) == (12.0, ASSUMED)


def test_doctor_estimate_counts_nights_after_the_work_queued_ahead(mined):
    from mahoraga.agentbench.doctor import estimate

    est = estimate(mined, [FakeAgent("m")], ["blind"], night_hours=8.0,
                   ahead=40, ahead_minutes=40 * 12.0)
    assert est.pending == 1 and est.nights == 2  # 8 h ahead fills the first night
    assert "behind 40 attempts already queued (~8.0 h) ≈ 2 night(s)" in est.fmt()


# ── Agents ────────────────────────────────────────────────────────────────────


def test_an_arm_names_its_context_and_reads_back():
    big = parse_arm("aider:gpt-oss:20b@ctx=131072")
    assert big.model == "gpt-oss:20b" and big.num_ctx == 131072
    assert "num_ctx: 131072" in big._settings()
    assert arm_name(big) == "aider:gpt-oss:20b@ctx=131072"
    assert parse_arm(arm_name(big)).num_ctx == 131072
    # The default is unnamed, so attempts recorded before contexts keep their cells.
    assert arm_name(parse_arm("aider:gpt-oss:20b")) == "aider:gpt-oss:20b"
    assert parse_arm("opencode:qwen3.5:latest@ctx=65536").num_ctx == 65536
    for bad in ("aider:m@ctx", "aider:m@ctx=", "aider:m@ctx=big", "aider:m@ctx=512",
                "aider:m@num_ctx=65536"):
        with pytest.raises(ValueError, match="ctx="):
            parse_arm(bad)


def test_two_contexts_of_one_model_are_two_cells(mined, repo):
    small, big = FakeAgent("m", apply_gold), FakeAgent("m", apply_gold)
    big.num_ctx = 131072
    run_matrix(mined, [small, big], ["blind"])
    assert sorted(a.arm for a in load_attempts(mined)) == ["fake:m", "fake:m@ctx=131072"]


def test_speed_is_kept_per_context(tmp_path):
    m = FakeMachine(speeds=(50.0, 20.0))
    g, small, big = _guard(tmp_path, m), FakeAgent("m"), FakeAgent("m")
    big.num_ctx = 131072
    g.measure(small)
    g.measure(big)
    assert g.reference("m") == 50.0 and g.reference("m", 131072) == 20.0


def test_parse_arm():
    agent = parse_arm("aider:qwen3.5:latest")
    assert isinstance(agent, AiderAgent) and agent.model == "qwen3.5:latest"
    assert parse_arm("aider:someuser/model:7b").model == "someuser/model:7b"
    for bad in ("aider", "nope:qwen3.5", "aider:"):
        with pytest.raises(ValueError):
            parse_arm(bad)


@pytest.mark.parametrize("model", ["gpt-oss:120b-cloud", "qwen3-coder:cloud"])
def test_ollama_cloud_models_are_refused(model):
    with pytest.raises(ValueError, match="cloud"):
        AiderAgent(model)


def test_aider_settings_cap_generation():
    s = AiderAgent("qwen3.5:latest")._settings()
    assert "ollama_chat/qwen3.5:latest" in s and "num_predict: 8192" in s


def test_aider_crash_is_read_from_its_crash_report():
    # Trimmed from the Studio log: scipy 1.15.3 would not load under macOS 27.
    log = ("Repo-map: using 2048 tokens, auto refresh\n\n"
           "# Uncaught ImportError in _svdp.py line 23\n\nAider version: 0.86.2\n\n"
           "An uncaught exception occurred:\n```\nTraceback ...\n```\n"
           "Open a GitHub Issue pre-filled with the above error in your browser? (Y/n)")
    assert aider_crash(log) == "ImportError in _svdp.py line 23"
    assert aider_crash("An uncaught exception occurred:\n```\n...") == "uncaught exception"
    assert aider_crash("Applied edit to m.py\nTokens: 2.6k sent, 206 received.") == ""


def test_aider_tool_calls_are_counted_from_the_chat():
    # Trimmed from ornith-1.5:9b on the Studio, 2026-10-13.
    log = ("► **ANSWER**\n\nI'll start by exploring the agentbench module.\n\n"
           "<tool_call>\n<function bash>\n<parameter name=\"command\">ls backend/\n"
           "</parameter>\n</bash>\n\nTokens: 15k sent, 305 received.\n")
    assert aider_tool_calls(log) == 1
    assert aider_tool_calls("Applied edit to m.py\nTokens: 2.6k sent, 206 received.") == 0


@pytest.mark.needs_loopback
def test_aider_reads_cap_hits_and_tool_calls_from_its_log(tmp_path, monkeypatch):
    log = ("Tokens: 7.2k sent, 8.2k received.\n<tool_call>\n"
           "Tokens: 9.1k sent, 1.6k received.\n")
    monkeypatch.setattr("mahoraga.agentbench.agents._launch",
                        lambda *a, **k: (log, False, 12.0))
    monkeypatch.setattr("shutil.which", lambda name: "/bin/" + name)
    run = AiderAgent("m:9b", home=tmp_path).attempt(tmp_path, "p", test_cmd=None, timeout=1)
    assert run.extra["capped_calls"] == 1
    assert run.unreadable == "1 tool calls, which aider can't run"


@pytest.mark.needs_loopback
def test_aider_requests_may_take_the_whole_attempt(tmp_path, monkeypatch):
    seen = {}

    def launch(cmd, *a, **k):
        seen["cmd"] = cmd
        return "Tokens: 1k sent, 10 received.\n", False, 3.0

    monkeypatch.setattr("mahoraga.agentbench.agents._launch", launch)
    monkeypatch.setattr("shutil.which", lambda name: "/bin/" + name)
    AiderAgent("m:9b", home=tmp_path).attempt(tmp_path, "p", test_cmd=None, timeout=5400.0)
    cmd = seen["cmd"]
    # Not litellm's 600 s, which a 16 GB laptop's prefill at 131k outlasts.
    assert cmd[cmd.index("--timeout") + 1] == "5400"


def test_an_attempt_keeps_its_failed_requests_and_the_export_reads_old_logs(mined, repo):
    from mahoraga.agentbench import export
    from mahoraga.agentbench.runner import attempt_log

    run_matrix(mined, [FakeAgent("m", request_errors=2)], ["blind"])
    [a] = load_attempts(mined)
    assert a.request_errors == 2
    assert export.request_errors(mined, a) == 2
    old = dataclasses.replace(a, arm="aider:m", request_errors=None)  # recorded before the count
    log = attempt_log(mined, old)
    log.write_text("litellm.APIConnectionError: Ollama_chatException - litellm.Timeout: Connection \n"
                   "timed out after 600.0 seconds.\nRetrying in 0.2 seconds...\n")
    assert export.request_errors(mined, old) == 1
    assert export.request_errors(mined, dataclasses.replace(old, arm="opencode:m")) is None


def test_aider_request_errors_count_one_per_failed_request():
    # From the throttled 2026-09-29 run: one failure names two litellm errors.
    log = ("tests/test_slack_client.py\n"
           "litellm.APIConnectionError: Ollama_chatException - litellm.Timeout: Connection \n"
           "timed out after 600.0 seconds.\nRetrying in 0.2 seconds...\n"
           "litellm.InternalServerError: Ollama_chatException - model runner stopped\n")
    assert aider_request_errors(log) == 2
    assert aider_request_errors("Applied edit to m.py\nTokens: 2.6k sent, 206 received.") == 0


# Needs sandbox-exec: launches the agent through _launch, which wraps it in sandbox-exec.
@pytest.mark.needs_sandbox_exec
def test_an_agent_that_asks_a_question_gets_eof_not_a_hang(tmp_path):
    ask = [sys.executable, "-c", "import sys; print('answer=' + repr(sys.stdin.readline()))"]
    out, timed_out, _ = _launch(ask, tmp_path, {"PATH": "/usr/bin:/bin"}, timeout=10)
    assert not timed_out and "answer=''" in out


# ── CLI ───────────────────────────────────────────────────────────────────────


def test_cli_mine_and_report(repo, tmp_path, monkeypatch):
    monkeypatch.setenv("MAHORAGA_AGENTBENCH_ROOT", str(tmp_path / "cli-state"))
    runner = CliRunner()
    r = runner.invoke(agentbench_app, ["mine", str(repo["path"]), "--python", sys.executable])
    assert r.exit_code == 0, r.output
    assert "1 tasks in the bench, 1 dropped" in r.output
    r = runner.invoke(agentbench_app, ["report", str(repo["path"]), "--json"])
    assert r.exit_code == 0 and json.loads(r.output)["tasks"] == 1


def test_cli_run_rejects_a_bad_condition(repo, tmp_path, monkeypatch):
    monkeypatch.setenv("MAHORAGA_AGENTBENCH_ROOT", str(tmp_path / "cli-state"))
    r = CliRunner().invoke(agentbench_app, ["run", str(repo["path"]),
                                            "--arm", "aider:qwen3.5:latest", "--cond", "sideways"])
    assert r.exit_code != 0


# ── Guard: only attempts on a healthy machine count ───────────────────────────

_AC = "Now drawing from 'AC Power'\n -InternalBattery-0 (id=22937699)\t100%; charged; 0:00 remaining present: true\n"
_BATT = "Now drawing from 'Battery Power'\n -InternalBattery-0 (id=22937699)\t53%; discharging; 3:10 remaining present: true\n"


def test_parse_power():
    assert parse_power(_AC, " Wattage = 65W\n Current = 3240mA\n") == Power(True, 100, 65)
    assert parse_power(_BATT, "No adapter attached.\n") == Power(False, 53, None)
    assert parse_power("", "") == Power(None, None, None)


def test_parse_idle():
    assert parse_idle('    | | |   "HIDIdleTime" = 40958666000\n') == pytest.approx(40.958666)
    assert parse_idle("") is None


class FakeMachine:
    def __init__(self, speeds=(30.0,)):
        self.on_ac, self.watts, self.idle = True, 65, 3600.0
        self.speeds = itertools.cycle(speeds)

    def power(self) -> Power:
        return Power(self.on_ac, 80, self.watts if self.on_ac else None)

    def speed(self, model, num_ctx) -> float:
        return next(self.speeds)


def _guard(tmp_path, machine, **kw) -> Guard:
    kw.setdefault("sleep", lambda s: None)
    kw.setdefault("pressure", lambda: None)
    return Guard(tmp_path / "guard", power=machine.power, idle=lambda: machine.idle,
                 speed=machine.speed, pulled=lambda: {"m:latest": "sha256:0123456789abcdef"},
                 sample_every=0.01, **kw)


def test_gate_names_what_is_wrong(tmp_path):
    m = FakeMachine(speeds=(30.0, 10.0))
    g, agent = _guard(tmp_path, m, wait_idle=300), FakeAgent("m")
    m.on_ac = False
    assert g.problems(agent) == ["on battery (80%)"]
    m.on_ac, m.watts = True, 30
    assert "30W charger" in g.problems(agent)[0]
    m.watts, m.idle = 65, 10
    assert g.problems(agent)[0].startswith("in use")
    m.idle = 3600
    assert g.problems(agent) == []                      # 30 tok/s sets the reference
    assert g.problems(agent)[0].startswith("slow: 10.0 tok/s")


def test_reference_is_the_median_idle_speed_and_persists(tmp_path):
    m = FakeMachine(speeds=(20.0, 30.0, 25.0))
    g = _guard(tmp_path, m)
    for _ in range(3):
        g.measure(FakeAgent("m"))
    assert _guard(tmp_path, m).reference("m") == 25.0   # keyed by digest, on disk


def test_one_fast_outlier_does_not_set_the_bar(tmp_path):
    # gpt-oss:20b on the Studio: one 115.6 among readings near 50. The best
    # would put every typical reading under half of it.
    m = FakeMachine(speeds=(50.0, 52.0, 115.6, 48.0, 51.0))
    g, agent = _guard(tmp_path, m), FakeAgent("m")
    for _ in range(5):
        g.measure(agent)
    assert g.reference("m") == 51.0
    m.speeds = itertools.cycle([47.0])
    assert g.problems(agent) == []


def test_a_reading_is_never_judged_against_itself(tmp_path):
    m = FakeMachine(speeds=(30.0, 10.0))
    g, agent = _guard(tmp_path, m), FakeAgent("m")
    assert g.measure(agent) == (30.0, None)             # first: nothing to judge against
    assert g.measure(agent) == (10.0, 30.0)             # judged before it joins the median


def test_only_the_last_readings_are_kept(tmp_path):
    from mahoraga.agentbench.guard import READINGS_KEPT
    m = FakeMachine(speeds=tuple([100.0] * 3 + [40.0] * READINGS_KEPT))
    g = _guard(tmp_path, m)
    for _ in range(3 + READINGS_KEPT):
        g.measure(FakeAgent("m"))
    assert g.reference("m") == 40.0                     # the old fast ones aged out


def test_a_speed_file_from_before_medians_still_loads(tmp_path):
    g = _guard(tmp_path, FakeMachine())
    g.path.parent.mkdir(parents=True)
    g.path.write_text(json.dumps({"m:latest@sha256:01234": 115.6}))
    assert g.reference("m") == 115.6


def test_readings_taken_in_use_never_set_the_bar(tmp_path):
    m = FakeMachine(speeds=(11.0, 30.0, 10.0))
    g, agent = _guard(tmp_path, m), FakeAgent("m")
    m.idle = 20                                         # someone is working
    assert g.problems(agent) == [] and g.reference("m") is None   # 11 recorded, not judged
    m.idle = 3600
    assert g.problems(agent) == [] and g.reference("m") == 30.0   # the idle reading sets it
    assert g.problems(agent)[0].startswith("slow: 10.0 tok/s")


def test_wait_ready_pauses_until_the_machine_recovers(tmp_path):
    m, logs = FakeMachine(), []
    m.on_ac = False
    g = _guard(tmp_path, m, sleep=lambda s: setattr(m, "on_ac", True), log=logs.append)
    assert g.wait_ready(FakeAgent("m")) is True
    assert logs == ["paused: on battery (80%)", "resumed"]


def test_an_erroring_ollama_pauses_instead_of_crashing(tmp_path):
    import httpx
    m = FakeMachine()

    def boom(model, num_ctx):
        raise httpx.ConnectError("refused")

    g = _guard(tmp_path, m)
    g._speed = boom
    assert g.problems(FakeAgent("m")) == ["ollama error: refused"]


def test_wait_ready_gives_up_at_the_deadline(tmp_path):
    m = FakeMachine()
    m.on_ac = False
    assert _guard(tmp_path, m).wait_ready(FakeAgent("m"), deadline=time.time() - 1) is False


def test_losing_power_mid_attempt_degrades_it(mined, config, repo, tmp_path):
    m = FakeMachine()

    def unplug(clone, sha):
        m.on_ac = False
        apply_gold(clone, sha)

    a = run_attempt(mined, config, _task(mined, repo), FakeAgent("m", unplug), "blind",
                    guard=_guard(tmp_path, m))
    assert a.resolved and a.degraded == ["lost AC power during the attempt"]
    assert load_attempts(mined) == [] and len(load_degraded(mined)) == 1


def test_a_degraded_attempt_is_kept_apart_and_the_cell_retried(mined, repo, tmp_path):
    # gate 30 (reference) -> attempt with failed requests -> after 10 (slow):
    # degraded; then healthy.
    m = FakeMachine(speeds=(30.0, 10.0, 30.0, 30.0))
    run_matrix(mined, [FakeAgent("m", apply_gold, request_errors=2)], ["blind"],
               guard=_guard(tmp_path, m))
    counted, degraded = load_attempts(mined), load_degraded(mined)
    assert [a.resolved for a in counted] == [True] and not counted[0].degraded
    assert counted[0].conditions["tok_s_after"] == 30.0
    assert degraded[0].degraded == [
        "slow: 10.0 tok/s, under 50% of 30.0 after the attempt, and the attempt had 2 failed requests"]
    out = render(mined.load_tasks(), counted, degraded)
    assert "1 degraded attempts excluded (did not measure the agent): slow x1" in out
    assert "1/1" in out                                 # the degraded one isn't in the count


def test_slow_and_timed_out_is_degraded(mined, repo, tmp_path):
    m = FakeMachine(speeds=(30.0, 10.0))
    run_matrix(mined, [FakeAgent("m", timed_out=True)], ["blind"],
               guard=_guard(tmp_path, m), max_degraded=0)
    assert load_degraded(mined)[0].degraded[0].endswith("and the attempt timed out")


def test_slow_but_clean_attempt_counts(mined, repo, tmp_path):
    # The Studio case: resolved in minutes, no timeout, no failed requests, and
    # a slow reading after. Slowness didn't reach this outcome, so it counts.
    m = FakeMachine(speeds=(30.0, 10.0))
    done = run_matrix(mined, [FakeAgent("m", apply_gold)], ["blind"], guard=_guard(tmp_path, m))
    assert [a.resolved for a in done] == [True] and load_degraded(mined) == []
    assert done[0].conditions["slow_after"].startswith("slow: 10.0 tok/s")


def test_degraded_retries_are_capped_and_the_cell_left_open(mined, repo, tmp_path):
    m = FakeMachine(speeds=(30.0, 10.0))                # every attempt ends slow
    done = run_matrix(mined, [FakeAgent("m", apply_gold, request_errors=1)], ["blind"],
                      guard=_guard(tmp_path, m), max_degraded=1)
    assert done == [] and load_attempts(mined) == [] and len(load_degraded(mined)) == 2


def test_a_crashed_agent_is_degraded_not_scored_as_no_edit(mined, repo):
    # No guard: a crash is the agent's harness failing, whatever the machine.
    crash = FakeAgent("m", crashed="ImportError in _svdp.py line 23")
    done = run_matrix(mined, [crash], ["blind"], max_degraded=1)
    degraded = load_degraded(mined)
    assert done == [] and load_attempts(mined) == [] and len(degraded) == 2
    assert degraded[0].degraded == ["agent crashed: ImportError in _svdp.py line 23"]
    out = render(mined.load_tasks(), [], degraded)
    assert "2 degraded attempts excluded (did not measure the agent): agent crashed x2" in out


def test_an_unreadable_reply_with_no_edit_is_degraded(mined, repo):
    agent = FakeAgent("m", unreadable="3 tool calls, which aider can't run")
    done = run_matrix(mined, [agent], ["blind"], max_degraded=0)
    degraded = load_degraded(mined)
    assert done == [] and load_attempts(mined) == [] and len(degraded) == 1
    assert degraded[0].degraded == [
        "agent couldn't read the reply: 3 tool calls, which aider can't run"]


def test_an_unreadable_reply_that_still_edited_counts(mined, repo):
    # Some replies were tool calls, but the model edited anyway: that measured it.
    agent = FakeAgent("m", apply_gold, unreadable="1 tool calls, which aider can't run")
    done = run_matrix(mined, [agent], ["blind"], only={repo["shas"]["mul"]})
    assert len(done) == 1 and done[0].resolved and load_degraded(mined) == []


def test_an_arm_the_agent_keeps_failing_is_dropped(mined, repo):
    dropped = []
    broken = FakeAgent("broken", crashed="ImportError in _svdp.py line 23")
    fine = FakeAgent("fine", apply_gold)
    done = run_matrix(mined, [broken, fine], ["blind", "feedback"], max_degraded=0,
                      max_harness_failures=1,
                      dropped=lambda arm, why: dropped.append((arm, why)))
    # The blind cell failed, so the arm never reached feedback; the next arm ran in full.
    assert len(broken.calls) == 1 and len(fine.calls) == 2 and len(done) == 2
    assert dropped == [("fake:broken", "1 tasks in a row where the agent failed, not the "
                        "model (last: agent crashed: ImportError in _svdp.py line 23)")]


def _limited_then(agent: FakeAgent, untils: list) -> FakeAgent:
    """`agent`, whose tries report these usage limits in turn (None = it ran)."""
    seq, orig = iter(untils), agent.attempt

    def attempt(*a, **k):
        run = orig(*a, **k)
        until = next(seq)
        if until is not None:
            run.limited_until, run.limit_window, run.crashed = until, "five_hour", "claude: limit"
        return run

    agent.attempt = attempt
    return agent


def test_a_usage_limit_waits_for_the_reset_and_spends_no_try(mined, repo, monkeypatch):
    slept, notes = [], []
    monkeypatch.setattr(runner_mod, "_sleep", slept.append)
    soon = time.time() + 600
    agent = _limited_then(FakeAgent("m", apply_gold), [soon, soon, None])
    # No retries to spare, and one harness failure would drop the arm: neither is spent.
    done = run_matrix(mined, [agent], ["blind"], max_degraded=0, max_harness_failures=1,
                      note=notes.append)
    assert len(done) == 1 and done[0].resolved
    assert len(slept) == 2 and all(590 <= s <= 600 + LIMIT_SLACK for s in slept)
    tries = load_degraded(mined)  # kept, as every degraded try is
    assert [t.limited_until for t in tries] == [soon, soon]
    assert all(t.degraded == [f"usage limit: {runner_mod.describe_limit('five_hour', soon)}"]
               for t in tries)
    assert notes[0].startswith("fake:m: the five_hour window is out of usage until ")


def test_a_usage_limit_the_run_cant_wait_for_stops_it(mined, repo, monkeypatch):
    monkeypatch.setattr(runner_mod, "_sleep", lambda s: pytest.fail("waited when it shouldn't"))
    later = time.time() + 2 * 3600
    agent = _limited_then(FakeAgent("m", apply_gold), [later])
    with pytest.raises(UsageLimited) as e:
        run_matrix(mined, [agent], ["blind"], deadline=time.time() + 3600)
    assert (e.value.until, e.value.window, e.value.done) == (later, "five_hour", [])
    # No reset given, or a weekly one: never a guess, never a sleep for days.
    for until in (0.0, time.time() + 3 * 86400):
        with pytest.raises(UsageLimited):
            run_matrix(mined, [_limited_then(FakeAgent("m", apply_gold), [until])], ["blind"])
    # A limit back after every reset ends the run too.
    monkeypatch.setattr(runner_mod, "_sleep", lambda s: None)
    soon = time.time() + 60
    with pytest.raises(UsageLimited):
        run_matrix(mined, [_limited_then(FakeAgent("m", apply_gold), [soon] * 3)], ["blind"])


def test_a_run_a_usage_limit_stopped_says_so_and_keeps_what_it_counted(mined, monkeypatch):
    finished, notes, counted = [], [], object()
    monkeypatch.setattr(session.manifest, "build", lambda *a, **k: {})
    monkeypatch.setattr(session.manifest, "write", lambda *a, **k: None)
    monkeypatch.setattr(session.manifest, "finish",
                        lambda bench, run_id, n, stopped, gave_up: finished.append((n, stopped)))

    def limited(*a, **k):
        raise UsageLimited("fake:m", "seven_day", time.time() + 86400, [counted])

    monkeypatch.setattr(session, "run_matrix", limited)
    _, done, stopped = session.run(mined, [FakeAgent("m")], ["blind"], note=notes.append)
    assert (done, stopped, finished) == ([counted], "usage limit", [(1, "usage limit")])
    assert "the seven_day window is out of usage until" in notes[0]
    assert "Rerun it after the reset" in notes[0]


def test_a_counted_attempt_resets_the_harness_failure_streak(mined, repo):
    flaky = FakeAgent("m", apply_gold)
    flaky._crashed = "uncaught exception"
    dropped = []
    # crash, count, crash, count: two crashes, never two in a row.
    calls = iter(["uncaught exception", ""] * 2)
    orig = flaky.attempt

    def attempt(*a, **k):
        flaky._crashed = next(calls)
        return orig(*a, **k)

    flaky.attempt = attempt
    run_matrix(mined, [flaky], ["blind", "feedback"], repeats=2, max_degraded=0,
               max_harness_failures=2, dropped=lambda arm, why: dropped.append(why))
    assert dropped == [] and len(load_attempts(mined)) == 2


def test_the_report_says_how_many_failures_ran_out_of_budget(mined, repo):
    run_matrix(mined, [FakeAgent("m")], ["blind"])
    [a] = load_attempts(mined)
    a.extra["capped_calls"] = 2
    assert summarise(mined.load_tasks(), [a])[0].capped == 1
    assert "(1 of the failures hit the generation cap)" in render(mined.load_tasks(), [a])


def test_the_report_warns_when_the_clock_set_the_rate(mined, repo):
    run_matrix(mined, [FakeAgent("m")], ["blind"])
    [a] = load_attempts(mined)
    late = [dataclasses.replace(a, timed_out=True, secs=1200.0, rep=i) for i in range(3)]
    [s] = summarise(mined.load_tasks(), late)
    assert (s.timed_out, s.limit_minutes, s.time_bound) == (3, 20.0, True)
    out = render(mined.load_tasks(), late)
    assert "WARNING: fake:m / blind: 3 of its 3 failed attempts ran out of time at the " \
           "20-minute limit" in out
    assert "(3 of the failures ran out of time)" in out
    # Three timeouts among seven failures are the model's, not the clock's.
    wrong = [dataclasses.replace(a, rep=i) for i in range(3, 7)]
    assert "WARNING" not in render(mined.load_tasks(), late + wrong)


def test_the_report_and_the_verdict_print_one_median(mined, repo):
    run_matrix(mined, [FakeAgent("m")], ["blind"])
    [a] = load_attempts(mined)
    four = [dataclasses.replace(a, secs=s, rep=i) for i, s in enumerate((480, 480, 520, 600))]
    # statistics.median of an even count is the mean of the middle two: 8.33
    # minutes, where the upper middle read 8.7.
    assert summarise(mined.load_tasks(), four)[0].median_minutes == 8.3


def test_mcnemar_exact_matches_known_values():
    from mahoraga.agentbench.stats import mcnemar_exact

    assert mcnemar_exact(0, 0) == 1.0
    assert mcnemar_exact(9, 12) == pytest.approx(0.6636, abs=1e-4)   # qwen3.5 vs qwen3.6 @131k
    assert mcnemar_exact(7, 1) == pytest.approx(18 / 256)
    assert mcnemar_exact(1, 7) == mcnemar_exact(7, 1)
    assert mcnemar_exact(5, 5) == 1.0


def _constrained_p21(only_a, only_b, n, d):
    """The chance only b solves a task, fitted with the difference held at d,
    by brute force: the log-likelihood is concave in it, so a golden-section
    search finds its peak."""
    import math

    lo, hi = max(0.0, -d), (1 - d) / 2

    def ll(p21):
        cells = ((only_a, p21 + d), (only_b, p21), (n - only_a - only_b, 1 - 2 * p21 - d))
        if any(k and p <= 0 for k, p in cells):
            return -math.inf
        return sum(k * math.log(p) for k, p in cells if k)

    g = (math.sqrt(5) - 1) / 2
    for _ in range(200):
        x1, x2 = hi - g * (hi - lo), lo + g * (hi - lo)
        if ll(x1) < ll(x2):
            lo = x1
        else:
            hi = x2
    return (lo + hi) / 2


def test_the_paired_interval_is_the_score_test_inverted():
    import math

    from mahoraga.agentbench.stats import Z95, _tango_z, paired_difference

    # The closed form's constrained fit is the likelihood's peak.
    for a, b, n, d in [(30, 0, 47, 0.5), (27, 1, 47, 0.4), (4, 0, 47, 0.02), (5, 3, 60, -0.05)]:
        big_a, big_b = 2 * n, -a - b + (2 * n - a + b) * d
        q = (math.sqrt(big_b ** 2 + 4 * big_a * b * d * (1 - d)) - big_b) / (2 * big_a)
        assert q == pytest.approx(_constrained_p21(a, b, n, d), abs=1e-6)
    # Each end is where the statistic reaches the 95% bound.
    gap, lo, hi = paired_difference(27, 1, 47)
    assert gap == pytest.approx(26 / 47)
    assert _tango_z(27, 1, 47, lo) == pytest.approx(Z95, abs=1e-6)
    assert _tango_z(27, 1, 47, hi) == pytest.approx(-Z95, abs=1e-6)


def test_the_paired_interval_at_its_edges():
    from mahoraga.agentbench.stats import Z95, paired_difference

    # No task splits the arms: the interval is ±z²/(n+z²), from the statistic
    # solved by hand.
    gap, lo, hi = paired_difference(0, 0, 47)
    assert (gap, lo) == (0.0, pytest.approx(-hi))
    assert hi == pytest.approx(Z95 ** 2 / (47 + Z95 ** 2), abs=1e-9)
    # Every task splits one way: the interval reaches the bound it can't pass.
    gap, lo, hi = paired_difference(20, 0, 20)
    assert (gap, hi) == (1.0, 1.0)
    assert lo == pytest.approx((20 - Z95 ** 2) / (20 + Z95 ** 2), abs=1e-9)
    # Swapping the arms mirrors the interval.
    a = paired_difference(9, 3, 40)
    b = paired_difference(3, 9, 40)
    assert (b[0], b[1], b[2]) == pytest.approx((-a[0], -a[2], -a[1]))
    assert paired_difference(0, 0, 0) == (0.0, -1.0, 1.0)
    with pytest.raises(ValueError, match="don't fit"):
        paired_difference(30, 20, 47)


def test_the_published_gaps():
    from mahoraga.agentbench.stats import paired_difference

    # Haiku 5.5 (and Opus 5.5) against the laptop, 30 to 0 over 47 tasks.
    assert paired_difference(30, 0, 47) == pytest.approx((0.638, 0.495, 0.760), abs=1e-3)
    # Opus 5.5 against Sonnet 5.5, 4 to 0: the interval straddles 10 points.
    assert paired_difference(4, 0, 47) == pytest.approx((0.085, 0.003, 0.199), abs=1e-3)


def test_no_attempt_starts_after_the_deadline(mined, repo):
    agent = FakeAgent("m", apply_gold)
    assert run_matrix(mined, [agent], ["blind"], deadline=time.time() - 1) == []
    assert agent.calls == []


def test_preflight(tmp_path):
    m = FakeMachine()
    m.on_ac = False
    checks = {c.name: c for c in _guard(tmp_path, m).preflight(
        [FakeAgent("m"), FakeAgent("absent")])}
    assert not checks["power"].ok and "on battery" in checks["power"].detail
    assert not checks["fake"].ok                        # agent binary not on PATH
    assert checks["m"].ok and "30.0 tok/s" in checks["m"].detail
    assert not checks["absent"].ok and "ollama pull absent" in checks["absent"].detail


def test_parse_until_is_the_next_occurrence():
    late, early = datetime(2026, 9, 29, 23, 0), datetime(2026, 9, 29, 6, 0)
    assert datetime.fromtimestamp(parse_until("07:30", late)) == datetime(2026, 9, 30, 7, 30)
    assert datetime.fromtimestamp(parse_until("07:30", early)) == datetime(2026, 9, 29, 7, 30)


# ── opencode ──────────────────────────────────────────────────────────────────

# Shaped like a real `opencode run --format json` transcript (1.18): read,
# read, edit, then a final answer, three model calls.
_OPENCODE_EVENTS = "\n".join(json.dumps(e) for e in [
    {"type": "step_start", "part": {"type": "step-start"}},
    {"type": "tool_use", "part": {"type": "tool", "tool": "read", "state": {"status": "completed"}}},
    {"type": "tool_use", "part": {"type": "tool", "tool": "bash", "state": {"status": "error"}}},
    {"type": "step_finish", "part": {"reason": "tool-calls", "tokens": {
        "total": 7391, "input": 7175, "output": 216, "reasoning": 0, "cache": {"write": 0, "read": 0}}}},
    {"type": "tool_use", "part": {"type": "tool", "tool": "edit", "state": {"status": "completed"}}},
    {"type": "step_finish", "part": {"reason": "tool-calls", "tokens": {
        "input": 448, "output": 190, "reasoning": 0, "cache": {"read": 7171}}}},
    {"type": "text", "part": {"type": "text", "text": "Done"}},
    {"type": "step_finish", "part": {"reason": "stop", "tokens": {
        "input": 163, "output": 62, "reasoning": 5, "cache": {"read": 7615}}}},
]) + "\nnot json\n"


def test_opencode_events_are_counted():
    run = parse_opencode_events(_OPENCODE_EVENTS)
    assert run.llm_calls == 3
    assert run.tokens_sent == 7175 + 448 + 7171 + 163 + 7615   # cache reads were sent too
    assert run.tokens_recv == 216 + 190 + 62 + 5
    assert run.extra == {"tool_calls": 3, "tool_errors": 1, "bash_calls": 1}


def test_opencode_is_isolated_from_the_users_setup(tmp_path):
    agent = OpenCodeAgent("qwen3.5:latest", home=tmp_path / "oc")
    env = agent._env("agentbench/qwen3.5:latest-num_ctx32768-num_predict8192")
    assert env["HOME"] == str(tmp_path / "oc")               # no user credentials
    assert all(env[k].startswith(str(tmp_path)) for k in env if k.startswith("XDG_"))
    cfg = json.loads(env["OPENCODE_CONFIG_CONTENT"])
    assert cfg["enabled_providers"] == ["ollama"]
    assert cfg["provider"]["ollama"]["options"]["baseURL"].startswith("http://127.0.0.1")
    assert cfg["permission"]["webfetch"] == "deny"
    assert cfg["permission"]["external_directory"] == "deny"
    assert cfg["share"] == "disabled" and cfg["autoupdate"] is False
    assert cfg["model"] == cfg["small_model"]               # titles don't go elsewhere


def test_opencode_arm():
    agent = parse_arm("opencode:granite4.1:8b")
    assert isinstance(agent, OpenCodeAgent) and agent.model == "granite4.1:8b"
    assert agent.num_ctx == AiderAgent("x").num_ctx          # same generation budget
    assert agent.num_predict == AiderAgent("x").num_predict
    with pytest.raises(ValueError, match="cloud"):
        parse_arm("opencode:qwen3-coder:480b-cloud")


# Needs sandbox-exec: launches the agent through _launch, which wraps it in sandbox-exec.
@pytest.mark.needs_sandbox_exec
def test_an_agent_timeout_kills_its_children(tmp_path):
    from mahoraga.agentbench.agents import _launch
    # Found by a command line nothing else has: under bubblewrap the child has
    # its own pid namespace, so a pid it reports means nothing out here.
    naps = f"{60 + time.time_ns() % 1000 / 1000:.3f}"
    script = f"sleep {naps} & wait"
    out, timed_out, secs = _launch(["sh", "-c", script], tmp_path, {"PATH": "/bin:/usr/bin"}, 1)
    assert timed_out and secs < 10
    time.sleep(0.5)
    alive = subprocess.run(["pgrep", "-f", f"sleep {naps}"], capture_output=True, text=True)
    assert alive.stdout.strip() == ""


_macos_sandbox = pytest.mark.skipif(
    sys.platform != "darwin" or not __import__("shutil").which("sandbox-exec"),
    reason="sandbox-exec is macOS only")


# Needs sandbox-exec: launches the agent through _launch, which wraps it in sandbox-exec.
@pytest.mark.needs_sandbox_exec
def test_the_agent_sees_its_checkout_as_pwd(tmp_path):
    from mahoraga.agentbench.agents import _launch
    out, _, _ = _launch(["sh", "-c", "echo $PWD"], tmp_path,
                        {"PATH": "/bin:/usr/bin", "PWD": "/somewhere/else"}, 30)
    assert out.strip() == str(tmp_path)


# Needs sandbox-exec: checks real sandbox-exec write confinement, so exec must be allowed.
@pytest.mark.needs_sandbox_exec
@_macos_sandbox
def test_the_sandbox_confines_writes_to_the_checkout(tmp_path):
    from mahoraga.agentbench.agents import _launch
    # The temp area is writable by design, so stand in for the user's repo
    # with this source tree, which is not under it.
    checkout, repo = tmp_path / "checkout", Path(__file__).parent
    checkout.mkdir()
    script = (f"echo ok > {checkout}/edit.py; echo x > {repo}/pwned.py; "
              f"echo x > {Path.home()}/.agentbench-sandbox-probe")
    _launch(["sh", "-c", script], checkout, {"PATH": "/bin:/usr/bin"}, 30)
    assert (checkout / "edit.py").read_text() == "ok\n"
    assert not (repo / "pwned.py").exists()
    assert not (Path.home() / ".agentbench-sandbox-probe").exists()


# Needs sandbox-exec: checks real sandbox-exec network rules, so exec must be allowed.
@pytest.mark.needs_sandbox_exec
@_macos_sandbox
def test_the_sandbox_allows_localhost_only(tmp_path):
    from mahoraga.agentbench.agents import _launch
    probe = ("import socket\n"
             "def dial(host, port):\n"
             "    s = socket.socket(); s.settimeout(3)\n"
             "    try: s.connect((host, port)); return 'open'\n"
             "    except PermissionError: return 'blocked'\n"
             "    except OSError: return 'refused'\n"
             "print(dial('127.0.0.1', 1), dial('1.1.1.1', 443))\n")
    out, _, _ = _launch([sys.executable, "-c", probe], tmp_path, {"PATH": "/bin:/usr/bin"}, 30)
    local, external = out.split()
    assert local == "refused"      # reached the loopback stack (nothing listens on :1)
    assert external == "blocked"   # denied before it left the machine


# Needs sandbox-exec: checks real sandbox-exec read denial, so exec must be allowed.
@pytest.mark.needs_sandbox_exec
@pytest.mark.skipif(sys.platform != "darwin", reason="sandbox-exec is macOS-only")
def test_the_agent_cannot_read_the_source_repo(tmp_path):
    from mahoraga.agentbench.agents import _launch
    src, venv, work = tmp_path / "src", tmp_path / "src" / ".venv", tmp_path / "work"
    for d in (venv, work):
        d.mkdir(parents=True)
    (src / "answer.py").write_text("SOLUTION\n")
    (venv / "tool.txt").write_text("tool\n")
    script = f"cat {src}/answer.py; ls {src}; cat {venv}/tool.txt; echo mine > own.txt; cat own.txt"
    out, _, _ = _launch(["sh", "-c", script], work, {"PATH": "/bin:/usr/bin"}, 30,
                        hidden=[src], readable=[venv])
    assert "SOLUTION" not in out and out.count("Operation not permitted") == 2  # cat, ls
    assert "tool" in out and "mine" in out


def test_confinement_hides_the_repo_and_bench_but_not_the_test_venv(mined, repo, tmp_path):
    from mahoraga.agentbench.runner import confinement
    inside = SuiteConfig(python=str(repo["path"] / ".venv" / "bin" / "python"))
    hidden, readable = confinement(mined, inside)
    assert hidden == [repo["path"].resolve(), mined.dir.parent.resolve()]
    assert readable == [(repo["path"] / ".venv").resolve()]
    # Named wherever it lives: an agent that hides more still runs the tests.
    # Computed independently of suite_env: a venv is the dir with pyvenv.cfg two
    # levels up; otherwise the install the resolved interpreter lives in (on
    # Homebrew bin/python3 is a symlink into Frameworks, so resolve first).
    exe = Path(sys.executable)
    if (exe.parent.parent / "pyvenv.cfg").is_file():
        elsewhere = exe.parent.parent.resolve()
    else:
        real = exe.resolve()
        elsewhere = real.parent.parent if real.parent.name == "bin" else real.parent
    assert confinement(mined, SuiteConfig(python=sys.executable))[1] == [elsewhere]


# ── The queue ─────────────────────────────────────────────────────────────────

from mahoraga.agentbench.queue import (  # noqa: E402
    DONE, FAILED, PENDING, Queue, drain, parse_window, pin_problems, window_deadline,
)
from mahoraga.agentbench.worker import run_job  # noqa: E402

PIN = {"m": "sha256:0123456789abcdef"}


def _at(hhmm: str) -> float:
    h, m = map(int, hhmm.split(":"))
    return datetime(2026, 10, 13, h, m).timestamp()


def test_a_window_through_midnight_opens_and_closes_on_time():
    assert window_deadline("21:00-08:00", _at("20:59")) is None
    assert window_deadline("21:00-08:00", _at("21:00")) == datetime(2026, 10, 14, 8, 0).timestamp()
    assert window_deadline("21:00-08:00", _at("03:00")) == datetime(2026, 10, 13, 8, 0).timestamp()
    assert window_deadline("21:00-08:00", _at("08:00")) is None
    assert window_deadline("09:00-17:00", _at("12:00")) == datetime(2026, 10, 13, 17, 0).timestamp()
    assert window_deadline(None, _at("12:00")) == float("inf")
    with pytest.raises(ValueError):
        parse_window("9pm-8am")


def test_a_moved_tag_fails_the_pin():
    assert pin_problems(PIN, {"m:latest": PIN["m"]}) == []
    assert pin_problems(PIN, {}) == ["m is not pulled"]
    assert pin_problems(PIN, {"m:latest": "sha256:ffffffffffffffff"}) == [
        "m changed since the job was added (pinned 0123456789ab, now ffffffffffff)"]


def _job_runner(tmp_path, machine, agent, queue, sleep=lambda s: None):
    def run(job, deadline):
        return run_job(queue, job, deadline, pulled=lambda: {"m:latest": PIN["m"]},
                       guard=lambda root, **kw: _guard(tmp_path, machine, sleep=sleep, **kw),
                       agents_for=lambda arms: [agent], which=lambda name: "/bin/" + name,
                       isolated=lambda bench, config: [], log=lambda msg: None)
    return run


def test_the_worker_runs_a_job_to_done(mined, repo, tmp_path):
    q = Queue(mined.dir.parent)
    job = q.add(str(mined.repo), ["fake:m"], "both", pinned=PIN)
    agent = FakeAgent("m", apply_gold)
    drain(q, _job_runner(tmp_path, FakeMachine(), agent, q), once=True, log=lambda m: None)
    [done] = q.jobs()
    assert done.status == DONE and done.why == "all 2 cells counted" and len(done.runs) == 1
    assert len(load_attempts(mined)) == 2


def test_a_job_whose_model_moved_fails_and_says_so(mined, tmp_path):
    q = Queue(mined.dir.parent)
    q.add(str(mined.repo), ["fake:m"], "blind", pinned={"m": "sha256:old"})
    agent = FakeAgent("m", apply_gold)
    drain(q, _job_runner(tmp_path, FakeMachine(), agent, q), once=True, log=lambda m: None)
    [job] = q.jobs()
    assert job.status == FAILED and "changed since the job was added" in job.why
    assert agent.calls == []


def test_a_pass_that_counts_nothing_ends_the_job(mined, tmp_path):
    q = Queue(mined.dir.parent)
    q.add(str(mined.repo), ["fake:m"], "blind", pinned=PIN)
    crash = FakeAgent("m", crashed="uncaught exception")
    drain(q, _job_runner(tmp_path, FakeMachine(), crash, q), once=True, log=lambda m: None)
    [job] = q.jobs()
    # One task, three tries, all degraded; the worker doesn't retry it all night.
    assert job.status == DONE and job.why == "1 of 1 cells left open, every try degraded"
    assert len(crash.calls) == 3


def test_a_job_out_of_window_waits_and_says_nothing_ran(mined, tmp_path):
    q = Queue(mined.dir.parent)
    q.add(str(mined.repo), ["fake:m"], "blind", pinned=PIN, window="21:00-08:00")
    assert q.next_open(_at("12:00")) is None
    job, deadline = q.next_open(_at("22:00"))
    assert deadline == datetime(2026, 10, 14, 8, 0).timestamp()


def test_a_job_that_waited_all_window_says_what_for(mined, tmp_path):
    q = Queue(mined.dir.parent)
    job = q.add(str(mined.repo), ["fake:m"], "blind", pinned=PIN)
    m = FakeMachine()
    m.on_ac = False
    agent = FakeAgent("m", apply_gold)
    # On battery from the start; the window closes during its first wait.
    deadline = time.time() + 3600
    clock = [time.time()]
    real = time.time
    time.time = lambda: clock[0]
    try:
        _job_runner(tmp_path, m, agent, q,
                    sleep=lambda s: clock.__setitem__(0, deadline + 1))(job, deadline)
    finally:
        time.time = real
    [after] = q.jobs()
    assert after.status == PENDING and agent.calls == []
    assert "last wait: on battery (80%)" in after.why


def test_a_shared_ollama_holding_someone_elses_model_pauses_the_run(tmp_path):
    loaded = ["gpt-oss:20b", "m:latest"]
    g = _guard(tmp_path, FakeMachine(), wait_quiet=True, loaded=lambda: loaded)
    assert g.problems(FakeAgent("m")) == ["busy: gpt-oss:20b loaded"]
    loaded[:] = ["m:latest", "agentbench/m:latest-num_ctx32768-num_predict8192"]
    assert g.problems(FakeAgent("m")) == []  # its own model, and its own derived tag
    assert _guard(tmp_path, FakeMachine(), loaded=lambda: ["gpt-oss:20b"]).problems(
        FakeAgent("m")) == []  # off unless asked


class FakeMemory:
    """The kernel's free percentage, and what Ollama holds, on a 64 GiB machine."""
    def __init__(self, free: int):
        self.free, self.loaded = free, {}
        self.released: list[str] = []
        self.stops = 0

    def kw(self, floor: int | None = 25) -> dict:
        return {"memory_floor": floor, "free_pct": lambda: self.free,
                "mem_total": lambda: 64 << 30, "sizes": lambda: dict(self.loaded),
                "release": self.release, "stop_agent": self.stop}

    def release(self, model: str) -> None:
        self.released.append(model)
        self.loaded.pop(model, None)

    def stop(self) -> None:
        self.stops += 1


def test_parse_sysctl_int():
    assert parse_sysctl_int("92\n") == 92
    assert parse_sysctl_int("") is None


def test_a_memory_floor_pauses_the_run_and_is_off_unless_asked(tmp_path):
    mem = FakeMemory(free=20)
    g = _guard(tmp_path, FakeMachine(), **mem.kw())
    assert g.problems(FakeAgent("m")) == ["memory: 20% free, under the 25% floor"]
    mem.free = 30
    assert g.problems(FakeAgent("m")) == []
    # The laptop sits at 5% free through every 131k attempt; no floor, no pause.
    mem.free = 5
    assert _guard(tmp_path, FakeMachine(), **mem.kw(floor=None)).problems(FakeAgent("m")) == []


def test_the_floor_leaves_room_for_a_model_that_is_not_loaded_yet(tmp_path):
    mem = FakeMemory(free=40)
    g, agent = _guard(tmp_path, FakeMachine(), **mem.kw()), FakeAgent("m")
    mem.loaded = {"m:latest": 16 << 30}           # a quarter of the machine
    assert g.problems(agent) == []                # loaded: already counted in the 40%
    mem.loaded = {}
    assert g.problems(agent) == ["memory: 40% free, under the 25% floor plus 25% to load m"]
    mem.free = 55
    assert g.problems(agent) == []


def test_waiting_on_memory_unloads_the_run_s_own_model(tmp_path):
    mem = FakeMemory(free=10)
    mem.loaded = {"m:latest": 1 << 30, "gpt-oss:20b": 1 << 30}

    def sleep(_):  # the owner closes their apps
        mem.free = 80

    g = _guard(tmp_path, FakeMachine(), sleep=sleep, **mem.kw())
    assert g.wait_ready(FakeAgent("m"))
    assert mem.released == ["m:latest"]           # never someone else's


def test_memory_under_the_floor_stops_the_attempt_and_gives_it_back(tmp_path):
    mem = FakeMemory(free=60)
    mem.loaded = {"m:latest": 16 << 30}
    m = FakeMachine()
    probes = []
    m.speed = lambda model, num_ctx: probes.append(model) or 30.0
    g, agent = _guard(tmp_path, m, **mem.kw()), FakeAgent("m")
    with g.watch(agent) as watch:
        mem.free = 12                             # the owner opens their apps
        deadline = time.time() + 5
        while not mem.stops and time.time() < deadline:
            time.sleep(0.01)
    assert mem.stops == 1 and mem.released == ["m:latest"]
    assert watch.degraded == ["memory fell to 12% free, under the 25% floor; "
                              "stopped the attempt and unloaded the model to give it back"]
    assert probes == []                           # no speed probe to reload it
    assert watch.conditions["min_free_pct"] == 12


def test_a_low_reading_after_the_attempt_does_not_void_it(tmp_path):
    mem = FakeMemory(free=60)
    g, agent = _guard(tmp_path, FakeMachine(), **mem.kw()), FakeAgent("m")
    g.sample_every = 60                          # only the closing sample runs
    with g.watch(agent) as watch:
        mem.free = 12
    assert watch.degraded == [] and mem.stops == 0


# ── The owner's laptop: load room, idle, yield ───────────────────────────────


def _laptop(mem: FakeMemory, **kw) -> dict:
    """16 GiB, 11 GiB to load, 15 idle minutes, yields to its owner."""
    return {**mem.kw(floor=None), "mem_total": lambda: 16 << 30, "load_room": 11 << 30,
            "wait_idle": 900, "yield_to_owner": True, **kw}


def test_the_model_does_not_load_without_room(tmp_path):
    # 2026-10-29: ~9 GB of apps open, qwen3.5@131k loaded on top, kernel panic.
    mem = FakeMemory(free=40)                     # 6.4 of 16 GiB
    g, agent = _guard(tmp_path, FakeMachine(), **_laptop(mem)), FakeAgent("m")
    assert g.problems(agent) == ["memory: 6.4 GB for m, under the 11 GB it needs"]
    mem.free = 70                                 # 11.2 GiB
    assert g.problems(agent) == []
    mem.free, mem.loaded = 5, {"m:latest": 10.5 * 2**30}
    assert g.problems(agent) == []                # loaded: 0.8 + the 10.5 it holds


def test_a_small_copy_of_the_model_is_not_room_to_load_it_large(tmp_path):
    # The router keeps qwen3.5 loaded at its default context; a 131k load
    # replaces that copy and frees only what it held.
    mem = FakeMemory(free=40)
    mem.loaded = {"m:latest": 2 << 30}
    g, agent = _guard(tmp_path, FakeMachine(), **_laptop(mem)), FakeAgent("m")
    assert g.problems(agent) == ["memory: 8.4 GB for m, under the 11 GB it needs"]


def test_preflight_does_not_load_the_model_on_a_busy_machine(tmp_path):
    m, mem = FakeMachine(), FakeMemory(free=40)
    probes = []
    m.speed = lambda model, num_ctx: probes.append(model) or 30.0
    [check] = [c for c in _guard(tmp_path, m, **_laptop(mem)).preflight([FakeAgent("m")])
               if c.name == "m"]
    assert not check.ok and check.waits and "6.4 GB for m" in check.detail
    mem.free, m.idle = 80, 30
    [check] = [c for c in _guard(tmp_path, m, **_laptop(mem)).preflight([FakeAgent("m")])
               if c.name == "m"]
    assert check.waits and "in use (idle 30s" in check.detail
    assert probes == []                           # a probe is a load


def test_waiting_for_the_owner_to_leave_unloads_the_model(tmp_path):
    m, mem = FakeMachine(), FakeMemory(free=80)
    mem.loaded = {"m:latest": 10 << 30}
    m.idle = 5

    def sleep(_):  # the owner goes to bed
        m.idle = 3600

    g = _guard(tmp_path, m, sleep=sleep, **_laptop(mem))
    assert g.wait_ready(FakeAgent("m"))
    assert mem.released == ["m:latest"]


def test_the_owner_coming_back_stops_the_attempt_and_gives_it_back(tmp_path):
    m, mem = FakeMachine(), FakeMemory(free=30)
    mem.loaded = {"m:latest": 10 << 30}
    probes = []
    m.speed = lambda model, num_ctx: probes.append(model) or 30.0
    g, agent = _guard(tmp_path, m, pressure=lambda: 2, **_laptop(mem)), FakeAgent("m")
    with g.watch(agent) as watch:
        m.idle = 3                                # a key pressed
        deadline = time.time() + 5
        while not mem.stops and time.time() < deadline:
            time.sleep(0.01)
    assert mem.stops == 1 and mem.released == ["m:latest"]
    assert watch.degraded == ["the machine was used 3s ago; stopped the attempt and "
                              "unloaded the model to give it back"]
    assert probes == []
    assert watch.conditions["max_pressure"] == 2


def test_an_attempt_given_back_before_it_starts_never_starts(mined, repo, config, tmp_path):
    m, mem = FakeMachine(), FakeMemory(free=80)
    m.idle = 2                                    # back between the gate and the start
    agent = FakeAgent("m", apply_gold)
    a = run_attempt(mined, config, _task(mined, repo), agent, "blind",
                    guard=_guard(tmp_path, m, **_laptop(mem)))
    assert agent.calls == []
    assert a.degraded and a.degraded[0].startswith("the machine was used 2s ago")
    assert not load_attempts(mined)               # not counted; the cell stays open


def test_an_untouched_machine_keeps_its_attempt(tmp_path):
    mem = FakeMemory(free=30)
    g, agent = _guard(tmp_path, FakeMachine(), **_laptop(mem)), FakeAgent("m")
    with g.watch(agent) as watch:
        time.sleep(0.05)
    assert watch.degraded == [] and mem.stops == 0


def test_parse_wired():
    out = ("Mach Virtual Memory Statistics: (page size of 16384 bytes)\n"
           "Pages free:                                    70065.\n"
           "Pages wired down:                             129704.\n")
    assert parse_wired(out) == 129704 * 16384
    assert parse_wired("") is None


def _panic_watch(tmp_path, readings, line=13.5):
    """An untouched laptop's attempt, one sample per (pressure, wired GiB)
    reading; the closing sample repeats the last."""
    feed, now = iter(readings), dict(zip("pw", readings[0]))

    def pressure():
        now["p"], now["w"] = next(feed, (now["p"], now["w"]))
        return now["p"]

    mem = FakeMemory(free=30)
    mem.loaded = {"m:latest": 10 << 30}
    g = _guard(tmp_path, FakeMachine(), pressure=pressure,
               wired=lambda: None if now["w"] is None else int(now["w"] * 2**30),
               panic_wired=int(line * 2**30), **_laptop(mem))
    g.sample_every = 60                           # samples come only from the loop below
    watching = g.watch(FakeAgent("m"))
    with watching as watch:                       # the opening sample takes the first
        for _ in readings[1:]:
            watching._sample()
    return watch, mem


def test_critical_pressure_alone_does_not_stop_an_attempt(tmp_path):
    # 2026-10-30: two untouched attempts hit critical at ~11.3 GB wired and finished
    watch, mem = _panic_watch(tmp_path, [(4, 11.3)] * 6)
    assert watch.degraded == [] and mem.stops == 0
    assert watch.conditions["max_pressure"] == 4 and watch.conditions["max_wired_gb"] == 11.3


def test_critical_pressure_with_wired_over_the_line_stops_the_attempt(tmp_path):
    # 2026-10-29's panic: wired reached 14.2 of 16 GB
    watch, mem = _panic_watch(tmp_path, [(2, 12.0), (4, 14.2), (4, 14.2)])
    assert mem.stops == 1 and mem.released == ["m:latest"]
    assert watch.degraded == ["memory pressure critical with 14.2 GB wired, over the 13.5 GB "
                              "panic line, 2 readings in a row; stopped the attempt and "
                              "unloaded the model to give it back"]


def test_one_reading_at_the_panic_signature_is_not_enough(tmp_path):
    watch, mem = _panic_watch(tmp_path, [(4, 14.2), (4, 11.5), (4, 14.0), (2, 14.0)])
    assert watch.degraded == [] and mem.stops == 0


def test_a_missed_wired_reading_breaks_the_run(tmp_path):
    # vm_stat timing out between two spikes doesn't make them two in a row
    watch, mem = _panic_watch(tmp_path, [(4, 14.2), (2, None), (4, 14.2), (2, 12.0)])
    assert watch.degraded == [] and mem.stops == 0


def test_yielding_needs_an_idle_wait(tmp_path):
    with pytest.raises(ValueError, match="idle wait"):
        _guard(tmp_path, FakeMachine(), yield_to_owner=True)


def test_machine_terms(tmp_path):
    from mahoraga.agentbench import machine
    path = tmp_path / "machine.json"
    assert machine.load(path) == machine.Terms()  # no file, no terms
    assert machine.Terms().guard_kw() == {"wait_idle": 0, "load_room": None,
                                          "yield_to_owner": False, "memory_floor": None,
                                          "panic_wired": None}
    path.write_text(json.dumps({"wait_idle_min": 15, "load_room_gb": 11, "yield_to_owner": True,
                                "panic_wired_gb": 13.5}))
    terms = machine.load(path)
    assert terms.guard_kw() == {"wait_idle": 900, "load_room": 11 << 30,
                                "yield_to_owner": True, "memory_floor": None,
                                "panic_wired": int(13.5 * 2**30)}
    path.write_text(json.dumps({"load_room": 11}))   # a typo must not mean no terms
    with pytest.raises(ValueError, match="load_room"):
        machine.load(path)
    path.write_text("{")
    with pytest.raises(ValueError):
        machine.load(path)


def test_the_worker_runs_on_the_machine_s_terms(mined, tmp_path):
    from mahoraga.agentbench import machine
    q = Queue(mined.dir.parent)
    q.add(str(mined.repo), ["fake:m"], "blind", pinned=PIN)
    seen = {}

    def guard(root, **kw):
        seen.update(kw)
        return _guard(tmp_path, FakeMachine(), **kw, free_pct=lambda: 90,
                      mem_total=lambda: 16 << 30, sizes=lambda: {})

    terms = machine.Terms(wait_idle_min=15, load_room_gb=11, yield_to_owner=True)
    [job] = q.jobs()
    run_job(q, job, None, pulled=lambda: {"m:latest": PIN["m"]}, guard=guard,
            agents_for=lambda arms: [FakeAgent("m", apply_gold)],
            which=lambda name: "/bin/" + name, isolated=lambda bench, config: [],
            terms=terms, log=lambda msg: None)
    assert seen["wait_idle"] == 900 and seen["load_room"] == 11 << 30
    assert seen["yield_to_owner"] is True


# ── Isolation canary ──────────────────────────────────────────────────────────


# Needs sandbox-exec: runs the canary agent inside sandbox-exec.
@pytest.mark.needs_sandbox_exec
@pytest.mark.skipif(sys.platform != "darwin", reason="sandbox-exec is macOS-only")
def test_the_canary_passes_on_a_sealed_sandboxed_bench(mined, config):
    from mahoraga.agentbench import isolation
    # Told the harness can reach out, so the network probe runs: the sandbox
    # refuses it before anything leaves, network or none.
    checks = isolation.check(mined, config, reach_outside=lambda: True)
    assert [c.name for c in checks] == ["isolation: history", "isolation: source",
                                        "isolation: bench", "isolation: log",
                                        "isolation: network"]
    assert all(c.ok for c in checks), checks


def test_the_canary_fails_when_isolation_is_broken(mined, repo, config):
    from mahoraga.agentbench import isolation

    def unsandboxed(cmd, cwd, env, timeout, *writable, hidden=(), readable=(), ports=None):
        # No sandbox at all: on Linux `_launch` always has one, with /tmp private.
        out = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True,
                             timeout=timeout)
        return out.stdout + out.stderr, False, 0.0

    [task] = mined.load_tasks()
    task.base = _unsealed(mined, repo, repo["shas"]["mul"])
    mined.save_tasks([task])
    checks = isolation.check(mined, config, launch=unsandboxed, reach_outside=lambda: False)
    failed = {c.name for c in checks if not c.ok}
    assert failed == {"isolation: history", "isolation: source", "isolation: bench",
                      "isolation: log"}
    assert next(c for c in checks if c.name == "isolation: network").detail.startswith("not tested")


def test_the_worker_refuses_a_bench_that_isnt_isolated(mined, tmp_path):
    q = Queue(mined.dir.parent)
    job = q.add(str(mined.repo), ["fake:m"], "blind", pinned=PIN)
    agent = FakeAgent("m", apply_gold)
    run_job(q, job, None, pulled=lambda: {"m:latest": PIN["m"]},
            guard=lambda root, **kw: _guard(tmp_path, FakeMachine(), **kw),
            agents_for=lambda arms: [agent], which=lambda n: "/bin/" + n,
            isolated=lambda bench, config: ["isolation: source: readable"], log=lambda m: None)
    [after] = q.jobs()
    assert after.status == FAILED and after.why == "not isolated: isolation: source: readable"
    assert agent.calls == []


def test_the_attempt_limit_is_sized_from_reading_and_writing_speed():
    from mahoraga.agentbench.limit import CEILING, FLOOR, Reading, limit_secs

    # The 16 GB laptop at 131k (2026-10-15 probe, 50k deep): 2.5 calls of 98k
    # read at 140 tok/s and 8,192 written at 5.8 tok/s is 88 min, so 90.
    assert limit_secs(Reading(140, 5.8, 50405), 131072, 8192) == 90 * 60
    assert limit_secs(Reading(1500, 60, 65536), 131072, 8192) == FLOOR  # the Studio
    assert limit_secs(Reading(10, 1, 65536), 131072, 8192) == CEILING


def test_the_attempt_limit_is_measured_once_per_model_and_context(tmp_path):
    from types import SimpleNamespace

    from mahoraga.agentbench import limit

    reads = []

    def read(model, num_ctx, depth):
        reads.append((model, num_ctx, depth))
        return 140.0, 7.0, depth

    wide = SimpleNamespace(model="m", num_ctx=131072, num_predict=8192)
    for _ in range(2):
        assert limit.for_agent(tmp_path, wide, "sha256:aa", read=read, log=lambda m: None) == 4800
    assert reads == [("m", 131072, 65536)]
    narrow = SimpleNamespace(model="m", num_ctx=32768, num_predict=8192)
    limit.for_agent(tmp_path, narrow, "sha256:aa", read=read, log=lambda m: None)
    assert reads[-1] == ("m", 32768, 16384) and len(reads) == 2
    limit.for_agent(tmp_path, wide, "sha256:bb", read=read, log=lambda m: None)
    assert len(reads) == 3, "new weights are measured again"
    # An agent with no local model behind a known context keeps the floor.
    assert limit.for_agent(tmp_path, FakeAgent("m"), read=read) == limit.FLOOR
    # Nothing is read until the machine is fit to, and a file that won't
    # parse is measured again rather than trusted.
    other = SimpleNamespace(model="n", num_ctx=131072, num_predict=8192)
    assert limit.for_agent(tmp_path, other, read=read, ready=lambda: False) is None
    assert len(reads) == 3
    limit.path(tmp_path).write_text("{not json")
    assert limit.for_agent(tmp_path, wide, "sha256:aa", read=read, log=lambda m: None) == 4800
    assert len(reads) == 4 and json.loads(limit.path(tmp_path).read_text())


def test_a_job_runs_at_its_own_limit_or_one_sized_to_the_machine(mined, tmp_path):
    q = Queue(mined.dir.parent)
    sized = []

    def run(job, agent):
        run_job(q, job, None, pulled=lambda: {"m:latest": PIN["m"]},
                guard=lambda root, **kw: _guard(tmp_path, FakeMachine(), **kw),
                agents_for=lambda arms: [agent], which=lambda n: "/bin/" + n,
                isolated=lambda bench, config: [],
                limit_for=lambda root, a, digest, log, ready: sized.append((digest, ready()))
                or 4800.0,
                log=lambda m: None)

    auto = FakeAgent("m", apply_gold)
    run(q.add(str(mined.repo), ["fake:m"], "blind", pinned=PIN), auto)
    # The reading waits on the job's own guard, as an attempt does.
    assert [c["timeout"] for c in auto.calls] == [4800.0] and sized == [(PIN["m"], True)]
    [m] = manifest.load_all(mined)
    assert m["settings"]["timeout"] == 4800.0, "the receipt says which limit it ran at"
    own = FakeAgent("m", apply_gold)
    run(q.add(str(mined.repo), ["fake:m"], "feedback", pinned=PIN, timeout=600), own)
    assert [c["timeout"] for c in own.calls] == [600] and len(sized) == 1


def test_a_job_whose_limit_cant_be_measured_waits_instead_of_guessing(mined, tmp_path):
    q = Queue(mined.dir.parent)
    agent = FakeAgent("m", apply_gold)

    def run(job, limit_for):
        return run_job(q, job, None, pulled=lambda: {"m:latest": PIN["m"]},
                       guard=lambda root, **kw: _guard(tmp_path, FakeMachine(), **kw),
                       agents_for=lambda arms: [agent], which=lambda n: "/bin/" + n,
                       isolated=lambda bench, config: [], limit_for=limit_for,
                       log=lambda m: None)

    def fails(root, a, digest, log, ready):
        raise httpx.ConnectError("refused")

    job = q.add(str(mined.repo), ["fake:m"], "blind", pinned=PIN)
    assert run(job, fails) == 0 and agent.calls == []
    [after] = q.jobs()
    assert after.status == PENDING and after.why.startswith("waiting: couldn't measure")
    assert run(job, lambda root, a, digest, log, ready: None) == 0 and agent.calls == []
    assert q.jobs()[0].why.startswith("window closed before the attempt limit")


# ── Receipts ──────────────────────────────────────────────────────────────────


def _manifest(run_id, digest="sha256:aaaabbbbcccc1111", dropped=None):
    return {"run_id": run_id, "models": {"ollama": "0.35.1", "digests": {"m": digest}},
            "agents": {"fake": "fake 1.0"}, "harness": {"version": "2.1.0", "commit": "c1bf98130ab",
                                                      "dirty": False},
            "machine": {"model": "Mac17,14", "memory_gb": 64},
            "tasks": {"prompts_sha256": "feedfacecafe0000"}, "dropped": dropped or {}}


def test_a_ledger_carries_receipts_exclusions_and_drops(mined, repo):
    from mahoraga.agentbench.report import ledgers, render_ledgers

    run_matrix(mined, [FakeAgent("m", apply_gold)], ["blind"], run_id="r1")
    run_matrix(mined, [FakeAgent("m", crashed="uncaught exception")], ["feedback"],
               max_degraded=0, run_id="r2")
    ms = [_manifest("r1"), _manifest("r2", dropped={"fake:m": "3 tasks in a row ..."})]
    [blind, feedback] = ledgers(load_attempts(mined), load_degraded(mined), ms)
    assert blind.counted == 1 and blind.excluded == {} and blind.warnings == []
    assert blind.receipts == ["1 attempts: m @ aaaabbbbcccc, fake 1.0, ollama 0.35.1, "
                              "mahoraga 2.1.0 c1bf98130, Mac17,14 64 GB, prompts feedfacecafe"]
    assert feedback.counted == 0 and feedback.excluded == {"agent crashed": 1}
    assert feedback.dropped == ["3 tasks in a row ..."]
    out = "\n".join(render_ledgers([blind, feedback]))
    assert "excluded, did not measure the model: agent crashed x1" in out


def test_a_ledger_warns_when_the_weights_changed_between_runs(mined, repo):
    from mahoraga.agentbench.report import ledgers

    run_matrix(mined, [FakeAgent("m", apply_gold)], ["blind"], run_id="r1")
    run_matrix(mined, [FakeAgent("m", apply_gold)], ["feedback"], run_id="r2")
    ms = [_manifest("r1"), _manifest("r2", digest="sha256:ffff00000000ffff")]
    attempts = load_attempts(mined)
    for a in attempts:
        a.cond = "blind"
    [g] = ledgers(attempts, [], ms)
    assert g.warnings == ["the model's weights changed between runs (2 digests)"]


# ── Following a repo ──────────────────────────────────────────────────────────


def test_mined_tasks_carry_their_commit_date(mined, repo):
    [task] = mined.load_tasks()
    assert task.committed == _git(repo["path"], "log", "-1", "--format=%cI", repo["shas"]["mul"])


def test_mine_new_takes_only_commits_it_has_never_seen(mined, repo, config):
    from mahoraga.agentbench.mine import mine_new

    run_matrix(mined, [FakeAgent("m", apply_gold)], ["blind"])
    assert mine_new(mined, config) == []  # mul is known, refactor was dropped
    div = _commit(repo["path"], "feat: add div", {
        "calc/ops.py": OPS + "\n\ndef mul(a, b):\n    return a * b\n\n\ndef div(a, b):\n    return a / b\n",
        "tests/test_div.py": "from calc.ops import div\n\n\ndef test_div():\n    assert div(6, 3) == 2\n"})
    [new] = mine_new(mined, config)
    assert new.sha == div and len(mined.load_tasks()) == 2
    assert len(load_attempts(mined)) == 1  # the known task's attempt survived


def test_mine_new_knows_a_commit_by_its_full_sha(mined, repo, config):
    """Short shas lengthen as a repo grows: 'bc1c708' and 'bc1c7081' are one commit."""
    from mahoraga.agentbench.mine import mine_new

    [task] = mined.load_tasks()
    task.sha = _git(repo["path"], "rev-parse", "--short=10", task.sha)
    mined.save_tasks([task])
    assert mine_new(mined, config) == []


def test_reseal_backfills_dates(mined, repo):
    [task] = mined.load_tasks()
    task.committed = ""
    mined.save_tasks([task])
    reseal(mined)
    assert mined.load_tasks()[0].committed.startswith("20")


def test_a_follow_job_mines_runs_and_rests(mined, repo, tmp_path):
    q = Queue(mined.dir.parent)
    job = q.add(str(mined.repo), ["fake:m"], "blind", pinned=PIN, follow=True)
    agent = FakeAgent("m", apply_gold)
    run = _job_runner(tmp_path, FakeMachine(), agent, q)
    drain(q, run, once=True, log=lambda m: None)
    [after] = q.jobs()
    assert after.status == PENDING and after.rest_until > time.time()
    assert after.why.startswith("up to date, all 1 cells counted")
    assert q.next_open(time.time()) is None  # resting
    _commit(repo["path"], "feat: add div", {
        "calc/ops.py": OPS + "\n\ndef mul(a, b):\n    return a * b\n\n\ndef div(a, b):\n    return a / b\n",
        "tests/test_div.py": "from calc.ops import div\n\n\ndef test_div():\n    assert div(6, 3) == 2\n"})
    q.update(job.id, rest_until=0.0)  # the next window
    agent._edit = lambda clone, sha: None  # attempting the new task is what's tested
    run(q.jobs()[0], None)
    assert len(mined.load_tasks()) == 2 and len(agent.calls) == 2


def test_a_follow_job_cant_name_tasks(mined):
    with pytest.raises(ValueError, match="follow"):
        Queue(mined.dir.parent).add(str(mined.repo), ["fake:m"], "blind", pinned=PIN,
                                    follow=True, tasks=["abc"])


def test_following_a_pinned_clone_fetches_and_mines_upstream(repo, tmp_path, config):
    from mahoraga.agentbench.worker import follow

    pinned = tmp_path / "pinned"
    _git(tmp_path, "clone", "-q", str(repo["path"]), str(pinned))
    _git(pinned, "checkout", "-q", "--detach", repo["shas"]["docs"])
    bench = Bench(pinned, root=tmp_path / "state2")
    mine(bench, config, [repo["shas"]["mul"]])
    div = _commit(repo["path"], "feat: add div", {
        "calc/ops.py": OPS + "\n\ndef mul(a, b):\n    return a * b\n\n\ndef div(a, b):\n    return a / b\n",
        "tests/test_div.py": "from calc.ops import div\n\n\ndef test_div():\n    assert div(6, 3) == 2\n"})
    new = follow(bench, fetch=True, log=lambda m: None)
    assert [t.sha for t in new] == [div]
    assert _git(pinned, "rev-parse", "--short", "HEAD") == repo["shas"]["docs"]  # still pinned


DIV = {"calc/ops.py": OPS + "\n\ndef mul(a, b):\n    return a * b\n\n\ndef div(a, b):\n    return a / b\n",
       "tests/test_div.py": "from calc.ops import div\n\n\ndef test_div():\n    assert div(6, 3) == 2\n"}


def _no_models():
    raise AssertionError("a job that only mines never asks for a model")


def test_a_job_with_no_arms_only_mines_and_rests(mined, repo):
    q = Queue(mined.dir.parent)
    job = q.add(str(mined.repo), [], "blind", pinned={}, follow=True, gate_runs=2)
    assert job.mines_only
    div = _commit(repo["path"], "feat: add div", DIV)
    end = time.time() + 3600
    assert run_job(q, job, end, pulled=_no_models, agents_for=lambda arms: _no_models(),
                   log=lambda m: None) == 0
    [after] = q.jobs()
    assert after.status == PENDING and after.rest_until == end
    assert after.why.startswith("1 new tasks, 0 commits dropped, 2 tasks in the bench; "
                                "mines again after ")
    new = next(t for t in mined.load_tasks() if t.sha == div)
    assert new.gate_runs == 2 and new.f2p == ["tests.test_div::test_div"]
    assert load_attempts(mined) == []  # mined, never run
    assert q.next_open(time.time()) is None  # resting until the window closes


def test_mining_that_fails_rests_until_the_next_window(mined, repo, tmp_path):
    _git(repo["path"], "remote", "add", "origin", str(tmp_path / "gone"))
    q = Queue(mined.dir.parent)
    job = q.add(str(mined.repo), [], "blind", pinned={}, follow=True, fetch=True)
    run_job(q, job, None, pulled=_no_models, log=lambda m: None)  # the remote is unreachable
    [after] = q.jobs()
    assert after.why.startswith("mining failed: git fetch")
    assert after.rest_until > time.time() + 5 * 3600  # not retried in a loop
    assert after.status == PENDING


def test_a_job_with_no_arms_has_to_follow(mined):
    with pytest.raises(ValueError, match="only mines"):
        Queue(mined.dir.parent).add(str(mined.repo), [], "blind", pinned={})


def test_the_cli_queues_a_mining_job_only_for_a_mined_repo(mined, repo, tmp_path, monkeypatch):
    monkeypatch.setenv("MAHORAGA_AGENTBENCH_ROOT", str(mined.dir.parent))
    cli = CliRunner()
    out = cli.invoke(agentbench_app, ["queue", "add", str(repo["path"]), "--follow", "--fetch",
                                      "--gate-runs", "3", "--window", "01:00-07:00"])
    assert out.exit_code == 0, out.output
    assert "mining only, 01:00-07:00, each gate run 3x, fetching first" in out.output
    [job] = Queue(mined.dir.parent).jobs()
    assert job.mines_only and job.fetch and job.gate_runs == 3 and job.pinned == {}
    listed = cli.invoke(agentbench_app, ["queue", "ls"])
    assert "mining only, gates run 3x" in listed.output and "1 tasks" in listed.output

    # Usage errors print in a box, coloured in CI and wrapped at 80 columns.
    def plain(output: str) -> str:
        import re
        return re.sub(r"[\s│╭╮╰╯─]+", "", re.sub(r"\x1b\[[0-9;]*m", "", output))

    out = cli.invoke(agentbench_app, ["queue", "add", str(repo["path"])])
    assert out.exit_code != 0 and "needs--follow" in plain(out.output)
    out = cli.invoke(agentbench_app, ["queue", "add", str(repo["path"]), "--follow", "--repeats", "2"])
    assert out.exit_code != 0 and "onlymines" in plain(out.output)
    fresh = _calc_repo(tmp_path, "never-mined")
    out = cli.invoke(agentbench_app, ["queue", "add", str(fresh), "--follow"])
    assert out.exit_code == 1 and "never been mined" in out.output


def test_a_bench_written_by_a_newer_version_still_loads(mined, repo, tmp_path):
    run_matrix(mined, [FakeAgent("m", apply_gold)], ["blind"])
    line = json.loads(mined.tasks_path.read_text().splitlines()[0])
    mined.tasks_path.write_text(json.dumps({**line, "from_the_future": 1}) + "\n")
    [att] = list(mined.attempts.glob("*.json"))
    att.write_text(json.dumps({**json.loads(att.read_text()), "from_the_future": 1}))
    assert len(mined.load_tasks()) == 1 and len(load_attempts(mined)) == 1
    q = Queue(tmp_path / "q")
    q.add(str(mined.repo), ["fake:m"], "blind", pinned=PIN)
    q.path.write_text(json.dumps([{**json.loads(q.path.read_text())[0], "from_the_future": 1}]))
    assert len(q.jobs()) == 1


def test_a_hand_edited_null_takes_the_field_s_default(tmp_path):
    q = Queue(tmp_path / "q")
    q.add("repo", ["fake:m"], "blind", pinned=PIN, window="21:00-08:00")
    q.path.write_text(json.dumps([{**json.loads(q.path.read_text())[0],
                                   "rest_until": None, "runs": None, "window": None}]))
    [job] = q.jobs()
    assert job.rest_until == 0.0 and job.runs == []
    assert job.window is None  # no default: a null is a real value here
    assert q.next_open(now=time.time()) is not None


# ── Tonight: a repo to an answer by morning ──────────────────────────────────

from mahoraga.agentbench import tonight  # noqa: E402
from mahoraga.agentbench.guard import Check  # noqa: E402
from mahoraga.cli import agentbench as ab_cli  # noqa: E402


def test_a_window_through_midnight_is_its_real_length():
    assert tonight.window_hours("21:00-08:00") == 11
    assert tonight.window_hours("09:00-17:30") == 8.5
    assert tonight.window_hours("08:00-08:00") == 24


def test_only_a_large_machine_hears_about_a_larger_model():
    assert tonight.larger_model_hint(16) is None
    assert tonight.larger_model_hint("unknown") is None
    assert "64 GB" in tonight.larger_model_hint(64)


def _run_notified(q, job, tmp_path, agent, seen):
    run_job(q, job, None, pulled=lambda: {"m:latest": PIN["m"]},
            guard=lambda root, **kw: _guard(tmp_path, FakeMachine(), **kw),
            agents_for=lambda arms: [agent], which=lambda n: "/bin/" + n,
            isolated=lambda bench, config: [], log=lambda m: None,
            wrap_up=lambda bench, j: tonight.wrap_up(bench, j, notify=lambda *a: seen.append(a)))


def test_a_tonight_job_leaves_a_morning_report_and_says_so(mined, tmp_path):
    q = Queue(mined.dir.parent)
    job = q.add(str(mined.repo), ["fake:m"], "blind", pinned=PIN, notify=True)
    seen: list = []
    _run_notified(q, job, tmp_path, FakeAgent("m", apply_gold), seen)
    text = tonight.morning_path(mined).read_text()
    assert "the queue: done, all 1 cells counted" in text
    assert "mahoraga audit verdict" in text and "--arm fake:m --cond blind" in text
    assert "--tasks-per-month <how many" in text and "VERDICT" not in text
    [(title, message)] = seen
    assert title == f"Mahoraga: {mined.repo.name}" and message.startswith("m resolved 1 of 1")


def test_with_usage_saved_the_morning_carries_the_verdict(mined, tmp_path):
    from mahoraga.audit import usage

    usage.save(mined.root, usage.Usage(tasks_per_month=200, api_spend=150))
    q = Queue(mined.dir.parent)
    job = q.add(str(mined.repo), ["fake:m"], "both", pinned=PIN, notify=True)
    seen: list = []
    _run_notified(q, job, tmp_path, FakeAgent("m", apply_gold), seen)
    text = tonight.morning_path(mined).read_text()
    assert "for 200 tasks a month, $150 a month of API:" in text
    assert text.count("VERDICT:") == 2 and "--tasks-per-month <how many" not in text
    [(_, message)] = seen
    assert message.count("m resolved 1 of 1, ") == 2


def test_a_tonight_job_that_cannot_start_still_says_why_by_morning(mined, tmp_path):
    q = Queue(mined.dir.parent)
    job = q.add(str(mined.repo), ["fake:m"], "blind", pinned={"m": "sha256:" + "f" * 64},
                notify=True)
    seen: list = []
    _run_notified(q, job, tmp_path, FakeAgent("m", apply_gold), seen)
    text = tonight.morning_path(mined).read_text()
    assert "the night didn't run:" in text and "mahoraga audit tonight" in text
    [(_, message)] = seen
    assert message.startswith("the night didn't run:") and "audit report" not in message


def test_a_job_nobody_asked_about_writes_nothing(mined, tmp_path):
    q = Queue(mined.dir.parent)
    job = q.add(str(mined.repo), ["fake:m"], "blind", pinned=PIN)
    seen: list = []
    _run_notified(q, job, tmp_path, FakeAgent("m", apply_gold), seen)
    assert not tonight.morning_path(mined).exists() and seen == []


@pytest.fixture
def tonight_env(tmp_path, monkeypatch):
    """`tonight` on a machine that passes every check, with the worker faked."""
    monkeypatch.setenv("MAHORAGA_AGENTBENCH_ROOT", str(tmp_path / "cli-state"))
    checks = [Check("power", True, "AC"), Check("aider", True, "/bin/aider"),
              Check("ollama", True, "1 models")]
    monkeypatch.setattr(Guard, "preflight", lambda self, agents: list(checks))
    monkeypatch.setattr("mahoraga.agentbench.isolation.check",
                        lambda bench, config: [Check("isolation: source", True, "hidden")])
    monkeypatch.setattr("mahoraga.agentbench.ollama.pulled_models",
                        lambda: {"qwen3.5:latest": "sha256:0123456789abcdef"})
    monkeypatch.setattr(manifest, "machine", lambda: {"memory_gb": 16})
    monkeypatch.setattr(manifest, "agent_versions",
                        lambda agents: {"aider": f"aider {tonight.MEASURED['aider']}"})
    workers: list = []
    monkeypatch.setattr(ab_cli, "_ensure_worker", lambda: workers.append(1))
    return {"checks": checks, "workers": workers, "root": tmp_path / "cli-state"}


def test_tonight_mines_queues_and_starts_the_worker_once(repo, tonight_env):
    runner = CliRunner()
    args = ["tonight", str(repo["path"]), "--python", sys.executable]
    r = runner.invoke(agentbench_app, args)
    assert r.exit_code == 0, r.output
    assert "1 tasks in the bench" in r.output and "in the morning: mahoraga audit report" in r.output
    [job] = Queue(tonight_env["root"]).jobs()
    assert job.notify and job.window == "21:00-08:00" and job.arms == ["aider:qwen3.5:latest@ctx=131072"]
    assert job.pinned == {"qwen3.5:latest": "sha256:0123456789abcdef"}
    r = runner.invoke(agentbench_app, args)
    assert r.exit_code == 0 and f"already queued as {job.id}" in r.output
    assert len(Queue(tonight_env["root"]).jobs()) == 1 and len(tonight_env["workers"]) == 2


def test_tonight_counts_the_jobs_queued_ahead_of_it(repo, tonight_env):
    Queue(tonight_env["root"]).add(str(repo["path"]), ["aider:other:1b"], "blind", pinned={},
                                   window="21:00-08:00")
    args = ["tonight", str(repo["path"]), "--python", sys.executable]
    r = CliRunner().invoke(agentbench_app, args)
    assert r.exit_code == 0, r.output
    assert "behind 1 attempt already queued (~0.2 h)" in r.output
    # Run again, it's the same job, and only what is queued before it counts.
    r = CliRunner().invoke(agentbench_app, args)
    assert "already queued as" in r.output and "behind 1 attempt" in r.output


def test_tonight_says_when_the_commands_it_prints_wont_run(tmp_path):
    assert tonight.cli_missing(which=lambda name: "/usr/local/bin/mahoraga") is None
    gone = lambda name: None  # noqa: E731
    assert "uv tool install mahoraga-audit" in tonight.cli_missing(which=gone, here=tmp_path)
    (tmp_path / "mahoraga").touch()
    note = tonight.cli_missing(which=gone, here=tmp_path)
    assert f"Add {tmp_path} to your PATH" in note and str(tmp_path / "mahoraga") in note


def test_tonight_queues_nothing_when_something_needs_fixing(repo, tonight_env):
    tonight_env["checks"][1] = Check("aider", False, "aider not on PATH")
    r = CliRunner().invoke(agentbench_app, ["tonight", str(repo["path"]), "--python", sys.executable])
    assert r.exit_code == 1 and "install aider: uv tool install" in r.output
    assert Queue(tonight_env["root"]).jobs() == [] and tonight_env["workers"] == []


def test_the_measured_aider_is_the_one_every_claim_ran():
    claims = json.loads((Path(__file__).resolve().parents[2] / "experiments" / "claims.json").read_text())
    ran = {c["config"]["agent"].split(",")[0] for c in claims["claims"] if "agent" in c.get("config", {})}
    # The cloud arm's claims ran Claude Code, which has no measured install to offer.
    assert {a for a in ran if a.startswith("aider ")} == {f"aider {tonight.MEASURED['aider']}"}


def test_an_agent_the_log_did_not_measure_gets_a_note():
    measured = tonight.MEASURED["aider"]
    assert tonight.version_note("aider", f"aider {measured}") is None
    assert tonight.version_note("aider", "error: aider not on PATH") is None
    assert tonight.version_note("opencode", "opencode 1.0.0") is None  # no measured version
    note = tonight.version_note("aider", "aider 0.85.1")
    assert "aider here is aider 0.85.1" in note and f"measured aider {measured}" in note
    assert note.endswith(f"aider-chat=={measured}")


def test_doctor_says_how_to_install_what_is_missing(repo, tonight_env, monkeypatch):
    tonight_env["checks"][1] = Check("aider", False, "aider not on PATH")
    tonight_env["checks"][2] = Check("ollama", False, "not reachable at http://localhost:11434")
    which = ab_cli.shutil.which
    monkeypatch.setattr(ab_cli.shutil, "which", lambda name, *a, **k: None if name == "ollama" else which(name, *a, **k))
    r = CliRunner().invoke(agentbench_app, ["doctor", str(repo["path"]), "--arm", "aider:qwen3.5:latest"])
    assert r.exit_code == 1
    assert f"install aider: {tonight.INSTALL['aider']}" in r.output
    assert "install Ollama from https://ollama.com/download" in r.output


def test_doctor_notes_an_aider_the_log_did_not_measure(repo, tonight_env, monkeypatch):
    monkeypatch.setattr(manifest, "agent_versions", lambda agents: {"aider": "aider 0.85.1"})
    r = CliRunner().invoke(agentbench_app, ["doctor", str(repo["path"])])  # the arm tonight runs
    assert "Missing option" not in r.output
    assert "aider here is aider 0.85.1" in r.output
    assert f"aider-chat=={tonight.MEASURED['aider']}" in r.output


def test_tonight_waits_out_a_machine_on_battery(repo, tonight_env):
    tonight_env["checks"][0] = Check("power", False, "on battery (40%)", waits=True)
    r = CliRunner().invoke(agentbench_app, ["tonight", str(repo["path"]), "--python", sys.executable])
    assert r.exit_code == 0, r.output
    assert "the run waits these out" in r.output and len(Queue(tonight_env["root"]).jobs()) == 1


def test_tonight_saves_how_you_use_the_cloud_once(repo, tonight_env):
    from mahoraga.audit import usage

    runner = CliRunner()
    base = ["tonight", str(repo["path"]), "--python", sys.executable]
    r = runner.invoke(agentbench_app, base)
    assert r.exit_code == 0 and "skipped: pass --tasks-per-month" in r.output
    assert usage.load(tonight_env["root"]) is None
    r = runner.invoke(agentbench_app, base + ["--tasks-per-month", "120", "--plan", "claude-pro"])
    assert r.exit_code == 0, r.output
    assert "saved: 120 tasks a month, claude-pro" in r.output
    assert "--cond blind\n" in r.output and "--tasks-per-month <how many" not in r.output
    r = runner.invoke(agentbench_app, base)
    assert "120 tasks a month, claude-pro, as saved" in r.output
    r = runner.invoke(agentbench_app, base + ["--plan", "claude-max-20x"])
    assert r.exit_code != 0 and usage.load(tonight_env["root"]).plan == "claude-pro"


def test_tonight_asks_in_a_terminal_and_asks_again_on_a_bad_answer(repo, tonight_env, monkeypatch):
    from mahoraga.audit import usage

    monkeypatch.setattr(ab_cli, "_interactive", lambda: True)
    r = CliRunner().invoke(agentbench_app, ["tonight", str(repo["path"]), "--python", sys.executable],
                           input="lots\n80\nclaude-max-20x\nclaude-max-20x 200\n")
    assert r.exit_code == 0, r.output
    assert "a count of tasks, like 120" in r.output and "pass --plan-price" in r.output
    assert usage.load(tonight_env["root"]) == usage.Usage(80, plan="claude-max-20x", plan_price=200.0)
    skipped = CliRunner().invoke(agentbench_app, ["tonight", str(repo["path"]), "--python",
                                                  sys.executable, "--window", "22:00-07:00"])
    assert "as saved" in skipped.output


# ── The cloud arm, where it meets the guard, the CLI and the export ──────────


class FakeCloudAgent(FakeAgent):
    name, local, vendor, hosts = "cloudfake", False, "Somebody", ("api.example.com:443",)

    def attempt(self, *a, **k):
        run = super().attempt(*a, **k)
        run.cost_usd = 0.25
        return run


def test_the_guard_never_asks_ollama_about_a_cloud_arm(tmp_path):
    def ollama(*a, **k):
        raise AssertionError("asked Ollama")

    m = FakeMachine()
    g = Guard(tmp_path / "guard", power=m.power, idle=lambda: m.idle, speed=ollama, pulled=ollama,
              loaded=ollama, sizes=ollama, release=ollama, wait_quiet=True, memory_floor=10,
              load_room=11 << 30, free_pct=lambda: 50, mem_total=lambda: 16 << 30,
              pressure=lambda: None, sleep=lambda s: None, sample_every=0.01)
    agent = FakeCloudAgent("model-1")
    assert g.problems(agent) == []
    m.on_ac = False
    assert g.problems(agent) == ["on battery (80%)"]  # the machine's own checks still hold
    m.on_ac = True
    assert [c.name for c in g.preflight([agent])] == ["power", "memory", "cloudfake"]
    with g.watch(agent) as watch:
        pass
    assert watch.slow == "" and not watch.degraded


def test_a_cloud_attempt_keeps_its_cost_in_the_export(mined):
    from mahoraga.agentbench import export

    run_matrix(mined, [FakeCloudAgent("model-1", apply_gold)], ["blind"])
    [a] = load_attempts(mined)
    assert a.cost_usd == 0.25
    [row] = export.rows(mined)
    assert row["cost_usd"] == 0.25 and row["arm"] == "cloudfake:model-1"


def test_cli_run_sends_nothing_to_the_cloud_unless_told(mined, repo, monkeypatch):
    monkeypatch.setenv("MAHORAGA_AGENTBENCH_ROOT", str(mined.dir.parent))
    r = CliRunner().invoke(agentbench_app, ["run", str(repo["path"]),
                                            "--arm", "claude:claude-sonnet-5-5"])
    assert r.exit_code == 1
    assert "would send" in r.output and "--allow-cloud" in r.output and "Anthropic" in r.output


def test_the_queue_never_holds_a_cloud_arm(mined, repo, monkeypatch):
    monkeypatch.setenv("MAHORAGA_AGENTBENCH_ROOT", str(mined.dir.parent))
    r = CliRunner().invoke(agentbench_app, ["queue", "add", str(repo["path"]),
                                            "--arm", "claude:claude-sonnet-5-5"])
    assert r.exit_code == 1 and "not from the queue" in r.output


def test_the_export_writes_models_only_when_the_agent_said(mined):
    from mahoraga.agentbench import export

    run_matrix(mined, [FakeAgent("m", apply_gold)], ["blind"])
    [a] = load_attempts(mined)
    assert "models" not in export.rows(mined)[0]
    with_models = dataclasses.replace(a, models=["claude-opus-5-5"])
    runner_mod._artifact(mined, a.arm, a.cond, a.sha, a.rep, "json", None).write_text(
        json.dumps(dataclasses.asdict(with_models)))
    assert export.rows(mined)[0]["models"] == ["claude-opus-5-5"]
