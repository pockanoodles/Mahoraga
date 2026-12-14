"""Mine a repo's history into gated agent-bench tasks.

Task for commit C = parent(C) + C's test changes. Every other change C made
(source, docs, config) is reverted, so the tree holds the tests but not the
solution.

Two gates drop a candidate, with the reason recorded:
  A. at C, the commit's own test modules pass   (the task is satisfiable)
  B. at the base, >=1 of those tests fails       (the task discriminates)
Then the gold check: the real fix (every change C made outside its tests) is
applied to the sealed task clone and graded the way an attempt would be. Its
targets must give the results they gave at C, and the pass-to-pass baseline
every attempt is held to is the tests that pass at the base AND with the fix.
A test the fix itself fails, skips or removes can't be kept passing by any
correct solution, so it isn't pass-to-pass (SWE-bench's definition; until
2026-11-07 only the base was checked). A base with no such tests can't detect a
regression, so it is dropped too.

`runs` repeats every gate's tests. A test whose result changes between runs is
flaky: a target that flips with the fix drops the task, and a flaky test is
never fail-to-pass or pass-to-pass, so no attempt is graded on a coin toss.

A task clone holds no trace of the answer (`seal`): its base commit's parent
is C's parent, and it has its own objects, fetched up to that parent only.
Until 2026-10-13 the base sat on top of C in a `--shared` clone, so `git log`
showed the solution one commit back, and ornith under opencode ran
`git show` on it in its first attempt.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

from .bank import Bench, Task, SuiteConfig
from .proc import CRASH, git, grading, grading_label, located, passing, run_pytest


def is_test_path(path: str) -> bool:
    parts = path.split("/")
    name = parts[-1]
    return (parts[0] in ("tests", "test") or name == "conftest.py"
            or name.startswith("test_") or name.endswith("_test.py"))


def is_test_module(path: str) -> bool:
    name = path.rsplit("/", 1)[-1]
    # tests_*.py: tqdm's convention; pytest collects it only when configured to.
    return name.endswith(".py") and (name.startswith(("test_", "tests_"))
                                     or name.endswith("_test.py"))


def layout_pytest_args(repo: Path) -> list[str]:
    """Pytest args the repo's layout needs for tests to import the *task's*
    code.

    In a src layout, the package isn't at the repo root, so `python -m pytest`
    in a task clone can't find it there. It falls through to the editable
    install, which points at the original checkout, so every gate quietly tests
    the wrong tree (click and attrs mined 0 of 30 that way). Putting src/ on
    the path makes the clone's own copy win.
    """
    src = repo / "src"
    if src.is_dir() and any((d / "__init__.py").exists() for d in src.iterdir() if d.is_dir()):
        return ["-o", "pythonpath=src"]
    return []


@dataclass
class Candidate:
    sha: str
    subject: str
    src_lines: int
    src_files: int


def find_candidates(repo: Path, rev: str = "HEAD", limit: int = 25,
                    max_src_lines: int = 250) -> list[Candidate]:
    """Newest-first non-merge commits that change both source and a test module.

    Cheap: reads `git log --numstat` only. Whether a candidate is a usable
    task is decided by the gates in `build_task`.
    """
    out = git("log", "--no-merges", "--no-renames", "--numstat",
              "--format=%x00%h%x09%p%x09%s", rev, cwd=repo)
    found: list[Candidate] = []
    for record in out.split("\x00")[1:]:
        header, *stat_lines = record.strip("\n").split("\n")
        sha, parents, subject = (header.split("\t", 2) + ["", ""])[:3]
        if not parents:  # a root commit has no parent to be the task base
            continue
        src_lines = src_files = 0
        has_test = False
        for line in stat_lines:
            added, removed, path = (line.split("\t") + ["", "", ""])[:3]
            if not path or added == "-":
                continue
            if is_test_path(path):
                has_test = has_test or is_test_module(path)
            elif path.endswith(".py"):
                src_lines += int(added) + int(removed)
                src_files += 1
        if has_test and 0 < src_lines <= max_src_lines:
            found.append(Candidate(sha, subject, src_lines, src_files))
            if len(found) >= limit:
                break
    return found


class Drop(Exception):
    """A candidate that can't be a task; the message is the recorded reason."""


def steady(results: list[dict[str, str]]) -> tuple[set[str], set[str]]:
    """Over repeated runs of one pytest call: (the tests that passed in every
    run, the flaky ones that passed in some runs and not others). A run that
    crashed passed nothing."""
    sets = [passing(r) for r in results]
    always = set.intersection(*sets)
    return always, set.union(*sets) - always


def _some(tests: set[str]) -> str:
    """A few of `tests`, for a drop reason that has to stay short."""
    names = sorted(tests)
    return ", ".join(names[:3]) + (f" and {len(names) - 3} more" if len(names) > 3 else "")


def confinement(bench: Bench, config: SuiteConfig) -> tuple[list[Path], list[Path]]:
    """(hidden, readable) for an agent, and for the tests that gate and grade
    its tasks, so a task is gated under exactly what it's graded under. Hidden: the source repo, whose working
    tree and history hold the answer to every task mined from it, and the
    bench root, whose other clones sit at later commits and whose attempts
    hold other arms' patches. Readable again: the test interpreter's
    environment, wherever it lives. The agent's own clone and HOME are
    writable, which keeps them readable too.

    Another checkout of the same repo elsewhere on the machine is not hidden;
    an agent would have to go looking for it."""
    hidden = [bench.repo.resolve(), bench.dir.parent.resolve()]
    # Named even where nothing hides it: an agent that hides more (the cloud
    # arm hides the whole home) still has to run the tests.
    return hidden, [suite_env(config.python)]


def suite_env(python: str) -> Path:
    """The environment a test interpreter runs in: its venv, the dir holding
    pyvenv.cfg, else the install it resolves to. Never just two levels up,
    which for ~/bin/python is the whole home."""
    p = located(python)
    if (p.parent.parent / "pyvenv.cfg").is_file():
        return p.parent.parent.resolve()
    real = p.resolve()
    return real.parent.parent if real.parent.name == "bin" else real.parent


def build_task(bench: Bench, config: SuiteConfig, sha: str, runs: int = 1) -> Task:
    if runs < 1:
        raise ValueError("each gate runs its tests at least once")
    d = bench.clone(sha)
    if d.exists():
        shutil.rmtree(d)
    shutil.rmtree(pristine_git(d), ignore_errors=True)
    d.parent.mkdir(parents=True, exist_ok=True)
    # The clone owns copies of its objects. The gates run with the source repo
    # hidden, and a --shared clone's objects live in it; a hardlinked one's are
    # the source's own files, which code the gates run could rewrite in place.
    git("clone", "-q", "--no-hardlinks", "--no-checkout", str(bench.repo), str(d), cwd=d.parent)
    git("checkout", "-q", sha, cwd=d)
    if not git("rev-list", "--parents", "-n", "1", sha, cwd=d).split()[1:]:
        raise Drop("root commit: no parent to be the task base")

    hidden, readable = confinement(bench, config)

    def pytest(targets=None):
        return run_pytest(d, config.python, bench.home, targets, config.pytest_args,
                          hidden=hidden, readable=readable)

    def repeat(targets=None):
        return [pytest(targets) for _ in range(runs)]

    changes = [line.split("\t") for line in
               git("diff", "--name-status", "--no-renames", f"{sha}^", sha, cwd=d).splitlines()]
    tests = [p for status, p in changes if status != "D" and is_test_module(p)]
    src = [(status, p) for status, p in changes if not is_test_path(p)]
    gold_src = [p for _, p in src if p.endswith(".py")]
    if not tests:
        raise Drop("no test module added or modified")
    if not gold_src:
        raise Drop("no source change")

    at_c = pytest(tests)
    if CRASH in at_c:
        raise Drop(f"gate A: tests do not run at the commit ({at_c[CRASH][-200:]!r})")
    if any(v == "fail" for v in at_c.values()):
        raise Drop("gate A: the commit's own tests fail at the commit")
    passing_c = passing(at_c)
    if not passing_c:
        raise Drop("gate A: every target test skipped")

    # The real fix: every change C made outside its tests, so the base plus
    # this patch is C's tree exactly. Taken now, while the clone still has C,
    # and kept as bytes: decoding it would rewrite CRLF and refuse non-UTF-8.
    fix = subprocess.run(["git", "diff", "--binary", "--no-renames", f"{sha}^", sha, "--",
                          *(p for _, p in src)], cwd=d, capture_output=True, check=True).stdout
    for status, path in src:
        if status == "A":
            git("rm", "-q", "--", path, cwd=d)
        else:
            git("checkout", "-q", f"{sha}^", "--", path, cwd=d)
    git("-c", "user.name=agentbench", "-c", "user.email=agentbench@localhost",
        "commit", "-q", "--no-verify", "--allow-empty", "-m", "agentbench task base", cwd=d)
    numstat = git("diff", "--numstat", f"{sha}^", sha, "--", *gold_src, cwd=d)
    subject = git("log", "-1", "--format=%s", sha, cwd=d).strip()
    body = git("log", "-1", "--format=%b", sha, cwd=d).strip()
    committed = git("log", "-1", "--format=%cI", sha, cwd=d).strip()
    base = seal(d, bench.repo, git("rev-parse", f"{sha}^", cwd=d).strip())

    # Gate B. Fail-to-pass: passes with the fix, and passes in no run without
    # it. A run that can't import the unwritten code crashes, passing nothing.
    without, flaky_without = steady(repeat(tests))
    f2p = sorted(passing_c - without - flaky_without)
    if not f2p:
        if passing_c & flaky_without:
            raise Drop(f"gate B: without the fix, {_some(passing_c & flaky_without)} passed "
                       f"in some of {runs} runs")
        raise Drop("gate B: the tests already pass without the fix")
    passing_base, flaky_base = steady(repeat())
    if not passing_base:
        raise Drop("no pass-to-pass baseline: the suite can't run at the base")

    # Gold check, in the task clone the grader uses: the fix applied to the
    # base, run the way an attempt that reproduced it exactly would be graded.
    try:
        applied = subprocess.run(["git", "apply", "--binary", "-"], cwd=d, input=fix,
                                 capture_output=True)
        if applied.returncode:
            raise Drop(f"gold check: the fix doesn't apply to the task base "
                       f"({applied.stderr.decode(errors='replace')[-200:]!r})")
        targets_fix = repeat(tests)
        suite_fix = repeat()
    finally:
        git("reset", "-q", "--hard", base, cwd=d)
        git("clean", "-qfdx", cwd=d)
    if crashed := sum(CRASH in r for r in targets_fix + suite_fix):
        raise Drop(f"gold check: the tests do not run with the fix applied "
                   f"({crashed} of {2 * runs} runs)")
    # Strict: each target gives the result it gave at the commit, in every run.
    if changed := {t for r in targets_fix for t in r.keys() | at_c.keys()
                   if r.get(t) != at_c.get(t)}:
        raise Drop(f"gold check: with the fix applied, {_some(changed)} gave a different "
                   f"result than at the commit in some of {runs} runs")
    passing_fix, flaky_fix = steady(suite_fix)
    p2p = sorted(passing_base & passing_fix)
    if not p2p:
        raise Drop("gold check: no test that passes at the base also passes with the fix")
    flaky = flaky_base | flaky_fix | (flaky_without & passing_c)
    # Steady at the base and never passing with the fix: failed, skipped or gone.
    gold_fails = passing_base - passing_fix - flaky_fix

    gold_lines = sum(int(a) + int(r) for a, r, *_ in
                     (line.split("\t") for line in numstat.splitlines()) if a != "-")
    return Task(
        sha=sha, base=base, subject=subject, body=body, committed=committed,
        gold_src=gold_src, gold_lines=gold_lines, test_files=tests, f2p=f2p, p2p=p2p,
        gate_runs=runs, flaky=sorted(flaky), gold_fails=sorted(gold_fails),
        graded=grading(),
    )


def bring_current(bench: Bench, config: SuiteConfig, task: Task) -> str | None:
    """Make a task gated under older grading rules gradable under today's.

    Its gates run again under today's rules (`recheck`). Its attempts, graded
    under the old rules, move to `attempts/graded-<old>/` (graded-v0 for none) either way: kept,
    never pooled with attempts graded under today's, and their cells open
    again. If the gates still hold, the task is stamped current and None is
    returned; if not, it leaves the bench for `dropped` with the reason, which
    is returned."""
    why = recheck(bench, config, task)
    set_apart(bench, task)
    tasks = bench.load_tasks()
    if why is None:
        for t in tasks:
            if t.sha == task.sha:
                t.graded = grading()
        task.graded = grading()
        bench.save_tasks(tasks)
        return None
    bench.save_tasks([t for t in tasks if t.sha != task.sha])
    dropped = (json.loads(bench.dropped_path.read_text())
               if bench.dropped_path.exists() else {})
    dropped[task.sha] = f"re-checked under grading {grading()}: {why}"
    bench.dropped_path.write_text(json.dumps(dropped, indent=1))
    return why


def recheck(bench: Bench, config: SuiteConfig, task: Task) -> str | None:
    """Run a task's gates again in its clone under today's grading: None if
    they still hold (every f2p test fails without the real fix and passes with
    it, every p2p test passes both ways, in each of its gate runs), else why
    not. The task's tests and base don't change, so its f2p and p2p don't."""
    d = bench.clone(task.sha)
    if not d.exists():
        return "its clone is gone"
    restore_git(d, task.base)
    git("reset", "-q", "--hard", task.base, cwd=d)
    git("clean", "-qfdx", cwd=d)
    hidden, readable = confinement(bench, config)
    runs = max(1, task.gate_runs)

    def runs_of(targets: list[str] | None) -> list[dict[str, str]]:
        return [run_pytest(d, config.python, bench.home, targets, config.pytest_args,
                           hidden=hidden, readable=readable) for _ in range(runs)]

    def check(results: list[dict[str, str]], when: str, passes: list[str],
              fails: list[str], may_crash: bool = False) -> str | None:
        if not may_crash and (crashed := next((r[CRASH] for r in results if CRASH in r), None)):
            return f"{when}, the tests do not run ({crashed[-200:]!r})"
        if lost := {t for r in results for t in passes if r.get(t) != "pass"}:
            return f"{when}, {_some(lost)} no longer passed"
        if won := {t for r in results for t in fails if r.get(t) == "pass"}:
            return f"{when}, {_some(won)} passed"
        return None

    # At the base, as gate B: the targets may not even import (crash), but
    # none passes; the suite runs, its p2p passing.
    if why := (check(runs_of(task.test_files), "without the fix", [], task.f2p, may_crash=True)
               or check(runs_of(None), "at the base", task.p2p, task.f2p)):
        return why
    # The real fix, from the source repo (the sealed clone no longer holds the
    # commit): every change outside its tests, as build_task applied it.
    changes = [line.split("\t") for line in
               git("diff", "--name-status", "--no-renames", f"{task.sha}^", task.sha,
                   cwd=bench.repo).splitlines()]
    src = [p for _, p in changes if not is_test_path(p)]
    fix = subprocess.run(["git", "diff", "--binary", "--no-renames", f"{task.sha}^", task.sha,
                          "--", *src], cwd=bench.repo, capture_output=True, check=True).stdout
    try:
        applied = subprocess.run(["git", "apply", "--binary", "-"], cwd=d, input=fix,
                                 capture_output=True)
        if applied.returncode:
            return "the real fix no longer applies to the task base"
        targets_fix, suite_fix = runs_of(task.test_files), runs_of(None)
    finally:
        git("reset", "-q", "--hard", task.base, cwd=d)
        git("clean", "-qfdx", cwd=d)
    return (check(targets_fix, "with the real fix", task.f2p, [])
            or check(suite_fix, "with the real fix", task.p2p, []))


def set_apart(bench: Bench, task: Task) -> None:
    """Move a task's attempts, counted and degraded, under
    `attempts/graded-<its grading>/`: kept, and out of every count."""
    files = [f for src in (bench.attempts, bench.attempts / "degraded") if src.exists()
             for f in src.glob(f"*__{task.sha}__r*")]
    # A bench can leave the same rules twice (bare, sandboxed, bare again): a
    # later move takes a fresh folder rather than overwrite an earlier one.
    name, n = f"graded-{grading_label(task.graded)}", 1
    to = bench.attempts / name
    while any((to / f.relative_to(bench.attempts)).exists() for f in files):
        n += 1
        to = bench.attempts / f"{name}.{n}"
    for f in files:
        dest = to / f.relative_to(bench.attempts)
        dest.parent.mkdir(parents=True, exist_ok=True)
        f.rename(dest)


def seal(d: Path, repo: Path, parent: str) -> str:
    """Rebuild the clone `d` around its HEAD tree with nothing of the answer
    in it, and return the new base commit.

    The new clone fetches `parent`'s history alone (by sha, which the source
    has to be told to allow), takes the HEAD tree's objects across without the
    commit that held them, and commits that tree onto `parent`. No remote, no
    alternates, no reflog of the old HEAD: what the agent can reach is the
    task's tree and the history before the change.
    """
    tree = git("rev-parse", "HEAD^{tree}", cwd=d).strip()
    sealed = d.with_name(d.name + ".sealing")
    if sealed.exists():
        shutil.rmtree(sealed)
    git("init", "-q", str(sealed), cwd=d.parent)
    git("fetch", "-q", "--no-tags",
        "--upload-pack", "git -c uploadpack.allowAnySHA1InWant=true upload-pack",
        str(repo), parent, cwd=sealed)
    objects = git("rev-list", "--objects", tree, cwd=d)
    pack = subprocess.run(["git", "pack-objects", "-q", "--stdout"], cwd=d, input=objects.encode(),
                          capture_output=True, check=True).stdout
    subprocess.run(["git", "unpack-objects", "-q"], cwd=sealed, input=pack, check=True)
    base = git("-c", "user.name=agentbench", "-c", "user.email=agentbench@localhost",
               "commit-tree", tree, "-p", parent, "-m", "agentbench task base", cwd=sealed).strip()
    git("update-ref", "HEAD", base, cwd=sealed)
    git("reset", "-q", "--hard", cwd=sealed)
    (sealed / ".git" / "FETCH_HEAD").unlink(missing_ok=True)
    git("reflog", "expire", "--expire=now", "--all", cwd=sealed)
    git("gc", "-q", "--prune=now", cwd=sealed)
    shutil.rmtree(d)
    sealed.rename(d)
    return base


def pristine_git(d: Path) -> Path:
    """Where the clean `.git` for clone `d` is kept: beside it, under the
    bench root, which an agent can neither read nor write."""
    return d.with_name(d.name + ".git-pristine")


def restore_git(d: Path, base: str) -> None:
    """Swap clone `d`'s `.git` for a clean one holding `base` and its history.

    An agent can write anything in its clone, `.git` included: a
    `core.fsmonitor` command, a hook, a `.git` file pointing elsewhere. The
    harness runs git there after the attempt, outside the sandbox, and git
    would run those. So before any of that, `.git` is replaced whole by a copy
    built from `base` alone. The working tree, which holds the attempt's
    edits, is left as it is, and they read as changes against `base`.

    The copy is made once per base, by fetching `base` into a new repository.
    Only objects reachable from it cross, and none of the clone's config,
    hooks, refs or stash."""
    keep = pristine_git(d)
    if not (keep.is_dir() and git(f"--git-dir={keep}", "rev-parse", "HEAD",
                                  cwd=d.parent, check=False).strip() == base):
        building = d.with_name(d.name + ".git-building")
        shutil.rmtree(building, ignore_errors=True)
        git("init", "-q", str(building), cwd=d.parent)
        git("fetch", "-q", "--no-tags",
            "--upload-pack", "git -c uploadpack.allowAnySHA1InWant=true upload-pack",
            str(d), base, cwd=building)
        git("update-ref", "HEAD", base, cwd=building)
        git("read-tree", base, cwd=building)
        (building / ".git" / "FETCH_HEAD").unlink(missing_ok=True)
        shutil.rmtree(keep, ignore_errors=True)
        (building / ".git").rename(keep)
        shutil.rmtree(building)
    dot = d / ".git"
    if dot.is_symlink() or dot.is_file():
        dot.unlink()
    elif dot.exists():
        shutil.rmtree(dot)
    shutil.copytree(keep, dot, symlinks=True)


def leaks(d: Path, sha: str) -> list[str]:
    """How the clone `d` could show an agent commit `sha`, the answer. Empty =
    sealed."""
    out = []
    if subprocess.run(["git", "cat-file", "-e", f"{sha}^{{commit}}"], cwd=d,
                      capture_output=True).returncode == 0:
        out.append(f"commit {sha} is readable")
    if (d / ".git" / "objects" / "info" / "alternates").exists():
        out.append("objects are shared with another repository")
    if git("remote", cwd=d).strip():
        out.append("it has a remote")
    return out


def backfill_dates(bench: Bench) -> int:
    """Commit dates for tasks mined before they were kept. Returns how many."""
    tasks = bench.load_tasks()
    missing = [t for t in tasks if not t.committed]
    for t in missing:
        t.committed = git("log", "-1", "--format=%cI", t.sha, cwd=bench.repo).strip()
    if missing:
        bench.save_tasks(tasks)
    return len(missing)


def full_shas(repo: Path, shas: Iterable[str]) -> dict[str, str]:
    """Each sha as git spells it in full. Short shas lengthen as a repo grows,
    so comparing them as strings would take a known commit for a new one."""
    shas = list(shas)
    if not shas:
        return {}
    out = git("rev-parse", *shas, cwd=repo).split()
    return dict(zip(shas, out))


def mine_new(bench: Bench, config: SuiteConfig, rev: str = "HEAD", *, look_back: int = 200,
             max_new: int = 25, max_lines: int = 250, runs: int = 1,
             progress: Callable[[str, Task | None, str | None], None] = lambda *a: None,
             ) -> list[Task]:
    """Mine commits the bench has never seen, newest first, at most `max_new`
    of them. Known commits, kept or dropped, are never rebuilt, since `mine`
    would delete a rebuilt task's attempts."""
    dropped = json.loads(bench.dropped_path.read_text()) if bench.dropped_path.exists() else {}
    known = set(full_shas(bench.repo, [t.sha for t in bench.load_tasks()] + list(dropped)).values())
    candidates = find_candidates(bench.repo, rev, look_back, max_lines)
    full = full_shas(bench.repo, [c.sha for c in candidates])
    fresh = [c.sha for c in candidates if full[c.sha] not in known][:max_new]
    if not fresh:
        return []
    tasks, _ = mine(bench, config, fresh, progress, runs=runs)
    return [t for t in tasks if t.sha in fresh]


def reseal(bench: Bench, progress: Callable[[str, str], None] = lambda sha, msg: None) -> int:
    """Seal every task clone mined before `seal` existed, keeping its attempts.

    Rebuilding a task with `mine` would delete them, since a new base usually
    means a new task. Here it doesn't: the base tree is carried over object for
    object and checked equal, so every attempt ran on exactly the tree the
    sealed clone holds. Also fills in commit dates mined before they were kept.
    Returns how many clones were sealed.
    """
    backfill_dates(bench)
    tasks = bench.load_tasks()
    n = 0
    for t in tasks:
        d = bench.clone(t.sha)
        if not d.exists():
            progress(t.sha, "no clone: rebuild it with `mahoraga audit mine --commit`")
            continue
        if not leaks(d, t.sha):
            continue
        restore_git(d, t.base)  # attempts ran in this clone: none of their .git runs here
        tree = git("rev-parse", f"{t.base}^{{tree}}", cwd=d).strip()
        git("reset", "-q", "--hard", t.base, cwd=d)
        git("clean", "-qfdx", cwd=d)
        base = seal(d, bench.repo, git("rev-parse", f"{t.sha}^", cwd=bench.repo).strip())
        if git("rev-parse", f"{base}^{{tree}}", cwd=d).strip() != tree:
            raise RuntimeError(f"{t.sha}: the sealed base's tree differs from the mined one")
        t.base = base
        n += 1
        progress(t.sha, "sealed")
    bench.save_tasks(tasks)
    return n


def mine(bench: Bench, config: SuiteConfig, shas: list[str],
         progress: Callable[[str, Task | None, str | None], None] = lambda *a: None,
         runs: int = 1) -> tuple[list[Task], dict[str, str]]:
    """Build each sha into a task, its gates' tests run `runs` times; merge
    into the bench by sha.

    Rebuilding a subset keeps the other tasks. A rebuilt task's base commit is
    new, so its old attempts no longer apply and are removed.
    """
    bench.save_config(config)
    tasks = {t.sha: t for t in bench.load_tasks()}
    dropped: dict[str, str] = (json.loads(bench.dropped_path.read_text())
                               if bench.dropped_path.exists() else {})
    for sha in shas:
        for old in bench.attempts.glob(f"*__{sha}__r*"):
            old.unlink()
        try:
            task = build_task(bench, config, sha, runs)
        except Drop as e:
            tasks.pop(sha, None)
            dropped[sha] = str(e)
            progress(sha, None, str(e))
            continue
        except Exception as e:  # noqa: BLE001 — one bad commit must not end the run
            tasks.pop(sha, None)
            dropped[sha] = f"error: {e}"[:300]
            progress(sha, None, dropped[sha])
            continue
        tasks[sha] = task
        dropped.pop(sha, None)
        progress(sha, task, None)
        bench.save_tasks(list(tasks.values()))
    bench.save_tasks(list(tasks.values()))
    bench.dropped_path.write_text(json.dumps(dropped, indent=1))
    return list(tasks.values()), dropped
