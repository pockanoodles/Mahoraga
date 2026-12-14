"""Tests for finding benches on disk and for the Ollama probes the audit uses.

Moved from test_audit_api.py when the app left the study (2026-12): these
exercise the study's own `bank`, `manifest` and `ollama` modules, not the
app's HTTP view of them, which went with the app.

A temp bench root holds three benches written through the real dataclasses:
`calc` (two arms, both conditions, repeats, one run manifest, one degraded
attempt), `widgets` (two arms, no manifest) and `fresh` (mined, never run).
`agent-home` sits beside them as a directory that is not a bench.
"""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

import httpx
import pytest

from mahoraga.agentbench import bank, manifest, ollama
from mahoraga.agentbench.bank import Bench, SuiteConfig, Task, bench_root, find_benches
from mahoraga.agentbench.runner import Attempt

QWEN, GRANITE = "aider:qwen3.5:latest", "aider:granite4.1:8b"
RUN_ID = "20261001T220000-ab12"
T0 = 1_790_000_000  # a fixed mtime base, so "last activity" is not a race with the test run


def _task(sha: str, *, files: tuple[str, ...] = ("pkg/a.py",), f2p: int = 2, p2p: int = 5) -> Task:
    return Task(sha=sha, base=f"base-{sha}", subject=f"fix {sha}", body=f"why {sha}",
                gold_src=list(files), gold_lines=len(files) * 10,
                test_files=[f"tests/test_{sha}.py"],
                f2p=[f"t{i}" for i in range(f2p)], p2p=[f"u{i}" for i in range(p2p)])


def _attempt(sha: str, arm: str, cond: str, resolved: bool, *, rep: int = 0, secs: float = 600.0,
             run_id: str = "", **over) -> Attempt:
    fields = dict(
        sha=sha, arm=arm, cond=cond, resolved=resolved,
        f2p_pass=2 if resolved else 0, f2p_total=2, regressions=0, regression_ids=[],
        suite_crashed=False, edited_files=["pkg/a.py"], touched_tests=[], hit_gold_file=True,
        secs=secs, timed_out=False, llm_calls=3, tokens_sent=1200.0, tokens_recv=300.0,
        extra={}, rep=rep, run_id=run_id)
    fields.update(over)
    return Attempt(**fields)


def _write(bench: Bench, a: Attempt, *, degraded: bool = False, mtime: float | None = None) -> None:
    folder = bench.attempts / "degraded" if degraded else bench.attempts
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{a.arm.replace(':', '_')}__{a.cond}__{a.sha}__r{a.rep}.json"
    path.write_text(json.dumps(asdict(a)))
    if mtime is not None:
        os.utime(path, (mtime, mtime))


def _manifest(repo: Path, run_id: str = RUN_ID, **over) -> dict:
    """What manifest.build writes, without the probes that need a real machine."""
    m = {
        "run_id": run_id, "started_at": "2026-10-01T22:00:00-0400", "ended_at": None,
        "repo": str(repo), "arms": [QWEN, GRANITE],
        "settings": {"conds": ["blind", "feedback"], "repeats": 2},
        "suite": {"python": "/usr/bin/python3", "pytest_args": []},
        "tasks": {"n": 6, "tasks_sha256": "00", "prompts_sha256": "11", "repo_head": "abc"},
        "machine": {"os": "macOS-15.1-arm64-arm-64bit", "python": "3.12.7",
                    "power": {"on_ac": True, "percent": 100, "watts": 61.0},
                    "model": "Mac16,1", "cpu": "Apple M4 Pro", "memory_gb": 24},
        "harness": {"commit": "a1b2c3d4e5f6", "dirty": False},
        "agents": {"aider": "aider 0.86.1"},
        "models": {"ollama": "0.12.5", "digests": {"qwen3.5": "sha256:aaa", "granite4.1": "sha256:bbb"}},
        "speed_refs": {},
    }
    m.update(over)
    return m


@dataclass
class Root:
    path: Path
    calc: Bench
    widgets: Bench
    fresh: Bench
    repos: dict[str, Path]


# What each arm did on each task, as written below: the expected rates come from
# these lists through stats.task_rate, not from the engine's own report.
CALC_QWEN_BLIND = [True, False, True, False, True, False]
CALC_QWEN_FEEDBACK = [[True, True], [False, True], [True, True], [False, False],
                      [True, False], [False, False]]
WIDGETS_QWEN_BLIND = [True, False, True, True]
WIDGETS_GRANITE_BLIND = [False, False, True, False]
# Why granite failed each calc task, in the order the attempts' fields say it.
GRANITE_FAILURES = [dict(edited_files=[], hit_gold_file=False), dict(hit_gold_file=False),
                    dict(regressions=2), dict(f2p_pass=1), dict(),
                    dict(edited_files=[], hit_gold_file=False)]


@pytest.fixture
def root(tmp_path, monkeypatch) -> Root:
    path = tmp_path / "benches"
    monkeypatch.setenv("MAHORAGA_AGENTBENCH_ROOT", str(path))
    repos = {n: tmp_path / "src" / n for n in ("calc", "widgets", "fresh")}

    calc = Bench(repos["calc"])
    calc.save_config(SuiteConfig(python="/usr/bin/python3", pytest_args=["-o", "pythonpath=src"]))
    shas = [f"c{i}" for i in range(1, 7)]
    calc.save_tasks([_task(s, files=("pkg/a.py", "pkg/b.py") if s in ("c2", "c5") else ("pkg/a.py",))
                     for s in shas])
    calc.dropped_path.write_text(json.dumps({"d1": "gate B: the tests already pass without the fix",
                                             "d2": "no source change"}))
    for s, ok in zip(shas, CALC_QWEN_BLIND):
        _write(calc, _attempt(s, QWEN, "blind", ok, run_id=RUN_ID), mtime=T0 + 100)
    for s, reps in zip(shas, CALC_QWEN_FEEDBACK):
        for rep, ok in enumerate(reps):
            _write(calc, _attempt(s, QWEN, "feedback", ok, rep=rep, secs=720.0, run_id=RUN_ID),
                   mtime=T0 + 200 + rep)
    for s, why in zip(shas, GRANITE_FAILURES):
        _write(calc, _attempt(s, GRANITE, "blind", False, secs=480.0, run_id=RUN_ID, **why),
               mtime=T0 + 300)
    _write(calc, _attempt("c2", QWEN, "blind", False, run_id=RUN_ID,
                          degraded=["contended: a manual smoke test shared the GPU"]),
           degraded=True, mtime=T0 + 250)
    manifest.write(calc, _manifest(repos["calc"], ended_at="2026-10-02T06:10:00-0400",
                                   attempts=24, stopped="completed"))
    os.utime(manifest.path(calc, RUN_ID), (T0 + 400, T0 + 400))

    widgets = Bench(repos["widgets"])
    widgets.save_config(SuiteConfig(python="/usr/bin/python3"))
    wshas = ["w1", "w2", "w3", "w4"]
    widgets.save_tasks([_task(s, f2p=1, p2p=9) for s in wshas])
    for s, ok in zip(wshas, WIDGETS_QWEN_BLIND):
        _write(widgets, _attempt(s, QWEN, "blind", ok, secs=300.0), mtime=T0 + 50)
    for s, ok in zip(wshas, WIDGETS_GRANITE_BLIND):
        _write(widgets, _attempt(s, GRANITE, "blind", ok, secs=400.0), mtime=T0 + 50)

    fresh = Bench(repos["fresh"])
    fresh.save_config(SuiteConfig(python="/usr/bin/python3"))
    fresh.save_tasks([_task("f1")])

    (path / "agent-home" / "aider").mkdir(parents=True)
    (path / "ops.log").write_text("not a bench")
    return Root(path, calc, widgets, fresh, repos)



# ── Finding benches on disk ───────────────────────────────────────────────────


def test_bench_root_follows_the_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("MAHORAGA_AGENTBENCH_ROOT", str(tmp_path / "elsewhere"))
    assert bench_root() == tmp_path / "elsewhere"
    monkeypatch.delenv("MAHORAGA_AGENTBENCH_ROOT")
    assert bench_root() == bank.DEFAULT_ROOT  # under the session home, not ~/.mahoraga-v2


def test_found_benches_are_the_directories_holding_a_config_or_tasks(root):
    found = find_benches()
    assert [b.dir.name for b in found] == sorted(
        [root.calc.dir.name, root.widgets.dir.name, root.fresh.dir.name])
    assert [b.name for b in found] == ["calc", "fresh", "widgets"]  # no agent-home, no ops.log
    assert all(b.repo is None for b in found)


def test_a_found_bench_reads_what_the_bench_it_was_made_from_wrote(root):
    found = Bench.from_dir(root.calc.dir)
    assert found.dir == root.calc.dir and found.name == "calc"
    assert found.load_tasks() == root.calc.load_tasks()
    assert found.load_config() == root.calc.load_config()
    assert manifest.load_all(found) == manifest.load_all(root.calc)


def test_a_bench_named_without_a_hash_keeps_its_whole_name(tmp_path):
    d = tmp_path / "handmade"
    d.mkdir()
    (d / "tasks.jsonl").write_text("")
    assert Bench.from_dir(d).name == "handmade"
    assert find_benches(tmp_path)[0].dir == d


def test_a_missing_root_has_no_benches_and_is_not_created(tmp_path, monkeypatch):
    monkeypatch.setenv("MAHORAGA_AGENTBENCH_ROOT", str(tmp_path / "nothing-here"))
    assert find_benches() == []
    assert not (tmp_path / "nothing-here").exists()


# ── The Ollama probes ─────────────────────────────────────────────────────────


def _ollama_says(monkeypatch, status: int = 200, **body):
    """Stand in for Ollama's HTTP server; returns the (url, timeout) calls made."""
    calls: list[tuple[str, float]] = []

    def get(url, timeout=None, **_):
        calls.append((url, timeout))
        return httpx.Response(status, json=body, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "get", get)
    return calls


def test_the_version_probe_asks_ollama_and_keeps_to_its_timeout(monkeypatch):
    calls = _ollama_says(monkeypatch, version="0.12.5")
    assert ollama.version("http://ollama:11434", timeout=1.5) == "0.12.5"
    assert calls == [("http://ollama:11434/api/version", 1.5)]


def test_the_version_probe_fails_loudly_when_ollama_is_not_what_answered(monkeypatch):
    _ollama_says(monkeypatch, status=500)
    with pytest.raises(httpx.HTTPStatusError):
        ollama.version("http://x")
    monkeypatch.setattr(httpx, "get", lambda url, timeout=None, **_: httpx.Response(
        200, text="<html>not ollama</html>", request=httpx.Request("GET", url)))
    with pytest.raises(ValueError):
        ollama.version("http://x")


def test_a_derived_tag_is_recognised_by_the_name_derive_gives_it(monkeypatch):
    class Everything(dict):
        def __contains__(self, name):  # as if Ollama already has the tag, so nothing is created
            return True

    monkeypatch.setattr(ollama, "pulled_models", lambda base_url=None, timeout=10: Everything())
    name = ollama.derive("qwen3.5:latest", {"num_ctx": 32768})
    assert ollama.is_derived(name) and name == "agentbench/qwen3.5:latest-num_ctx32768"
    assert not ollama.is_derived("qwen3.5:latest") and not ollama.is_derived("library/agentbench")


def test_the_model_list_takes_a_timeout_too(monkeypatch):
    calls = _ollama_says(monkeypatch, models=[{"name": "qwen3.5:latest", "digest": "sha256:aaa"}])
    assert ollama.pulled_models("http://x", timeout=1.5) == {"qwen3.5:latest": "sha256:aaa"}
    assert calls == [("http://x/api/tags", 1.5)]
