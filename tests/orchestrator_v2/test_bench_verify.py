"""Tests for the published-claims verifier (routing.benchmark.verify).

This module exists to stop a published number from drifting away from the file
that produced it, so the tests are mostly about its *failure* behaviour: a
verifier that passes when it should not is worse than no verifier, because it
launders an unbacked claim as a checked one.

The last test in this file checks the real committed manifest. If it fails,
either the README/RESULTS numbers changed without their artifacts, or an
artifact changed without the prose — both are the finding, not a flaky test.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.orchestrator.routing.benchmark.verify import (
    DEFAULT_CLAIMS,
    PROJECT_ROOT,
    _round_half_up,
    compute_metrics,
    render_verification,
    verify_claims,
)


def _row(*, final=True, cloud=True, local=True, escalated=False,
         total_cost=0.0, cloud_cost=0.2, judge_cost=0.0):
    return {
        "final_passed": final,
        "cloud_passed": cloud,
        "local_passed": local,
        "escalated": escalated,
        "total_cost": total_cost,
        "cloud_cost": cloud_cost,
        "judge_cost": judge_cost,
    }


def _write(tmp_path: Path, rows: list[dict], claims: dict) -> Path:
    art = tmp_path / "experiments"
    art.mkdir(exist_ok=True)
    (art / "run.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    path = art / "claims.json"
    path.write_text(json.dumps(claims))
    return path


def _claims(metrics: dict, artifact="experiments/run.jsonl") -> dict:
    return {"claims": [{
        "id": "t", "description": "test claim", "artifact": artifact,
        "metrics": metrics,
    }]}


# ── metric computation ───────────────────────────────────────────────────────


def test_metrics_match_hand_computation():
    rows = [_row(local=True, total_cost=0.0),
            _row(local=False, escalated=True, total_cost=0.3, final=True),
            _row(local=False, escalated=False, final=False)]
    m = compute_metrics(rows)
    assert m["n"] == 3
    assert m["routed_pass_at_1"] == pytest.approx(2 / 3)
    assert m["local_pass_at_1"] == pytest.approx(1 / 3)
    assert m["escalation_rate"] == pytest.approx(1 / 3)
    # 2 genuine local failures, 1 of them escalated
    assert m["judge_fail_recall"] == pytest.approx(0.5)
    assert m["routed_cost_per_1k"] == pytest.approx(0.3 / 3 * 1000)
    assert m["cost_reduction"] == pytest.approx(1 - (0.3 / 0.6))


def test_recall_is_measured_against_ground_truth_not_the_verdict():
    """The judge agreeing with itself proves nothing; recall is vs. real fails."""
    rows = [_row(local=False, escalated=True), _row(local=False, escalated=False),
            _row(local=True, escalated=True)]
    # 2 true failures, 1 escalated -> 0.5, and the escalated pass is ignored
    assert compute_metrics(rows)["judge_fail_recall"] == pytest.approx(0.5)


def test_missing_field_yields_none_not_zero():
    """A run without cloud baselines must not report a 100% cost cut."""
    rows = [{"final_passed": True, "local_passed": True, "escalated": False}]
    m = compute_metrics(rows)
    assert m["cloud_pass_at_1"] is None
    assert m["cost_reduction"] is None
    assert m["routed_cost_per_1k"] is None


def test_no_true_failures_makes_recall_none_not_one():
    rows = [_row(local=True), _row(local=True)]
    assert compute_metrics(rows)["judge_fail_recall"] is None


def test_zero_cloud_cost_does_not_divide_by_zero():
    rows = [_row(cloud_cost=0.0, total_cost=0.0)]
    assert compute_metrics(rows)["cost_reduction"] is None


def test_empty_artifact():
    assert compute_metrics([]) == {"n": 0}


# ── rounding ─────────────────────────────────────────────────────────────────


def test_rounding_is_half_up_not_bankers():
    """Publishing a number must not depend on which side of even it fell."""
    assert _round_half_up(0.6875, 3) == 0.688
    assert _round_half_up(0.6885, 3) == 0.689   # round() gives 0.688 here
    assert _round_half_up(8.465, 2) == 8.47


# ── claim checking ───────────────────────────────────────────────────────────


def test_matching_claim_passes(tmp_path):
    rows = [_row(), _row()]
    path = _write(tmp_path, rows, _claims({"routed_pass_at_1": {"value": 1.0, "decimals": 3}}))
    results = verify_claims(path, root=tmp_path)
    assert results[0].ok


def test_drifted_claim_fails_and_reports_both_numbers(tmp_path):
    rows = [_row(final=True), _row(final=False)]   # actual 0.500
    path = _write(tmp_path, rows, _claims({"routed_pass_at_1": {"value": 0.921, "decimals": 3}}))
    results = verify_claims(path, root=tmp_path)
    assert not results[0].ok
    detail = results[0].checks[0].detail
    assert "0.921" in detail and "0.500" in detail


def test_claim_is_checked_at_the_published_precision(tmp_path):
    """0.9207 backs a published 0.921; it does not back a published 0.9207."""
    rows = [_row(final=True)] * 92 + [_row(final=False)] * 8   # 0.92
    path = _write(tmp_path, rows, _claims({"routed_pass_at_1": {"value": 0.92, "decimals": 2}}))
    assert verify_claims(path, root=tmp_path)[0].ok
    path = _write(tmp_path, rows, _claims({"routed_pass_at_1": {"value": 0.921, "decimals": 3}}))
    assert not verify_claims(path, root=tmp_path)[0].ok


def test_missing_artifact_fails_rather_than_skipping(tmp_path):
    """An unbacked published number is exactly what this must catch."""
    path = _write(tmp_path, [_row()], _claims(
        {"routed_pass_at_1": {"value": 1.0, "decimals": 3}},
        artifact="experiments/does_not_exist.jsonl",
    ))
    result = verify_claims(path, root=tmp_path)[0]
    assert not result.ok
    assert "not found" in (result.error or "")


def test_uncomputable_metric_fails_rather_than_defaulting(tmp_path):
    rows = [{"final_passed": True, "local_passed": True, "escalated": False}]
    path = _write(tmp_path, rows, _claims({"cost_reduction": {"value": 0.765, "decimals": 3}}))
    result = verify_claims(path, root=tmp_path)[0]
    assert not result.ok
    assert "not computable" in result.checks[0].detail


def test_render_names_the_failing_claim(tmp_path):
    rows = [_row(final=False)]
    path = _write(tmp_path, rows, _claims({"routed_pass_at_1": {"value": 0.921, "decimals": 3}}))
    text = render_verification(verify_claims(path, root=tmp_path))
    assert "[FAIL]" in text
    assert "1 of 1 claims FAILED" in text


def test_render_lists_where_the_number_is_published(tmp_path):
    """A failure must point at the prose that needs fixing."""
    manifest = _claims({"routed_pass_at_1": {"value": 1.0, "decimals": 3}})
    manifest["claims"][0]["published_in"] = ["README.md"]
    path = _write(tmp_path, [_row()], manifest)
    assert "README.md" in render_verification(verify_claims(path, root=tmp_path))


# ── kind "pass_at_1": a graded bench run ────────────────────────────────────


def _graded(agent, task, passed, **run):
    return {"agent": agent, "task": task, "passed": passed, **run}


def _pass_claim(metrics, **extra):
    return {"claims": [{"id": "p", "kind": "pass_at_1", "artifact": "experiments/run.jsonl",
                        "select": {"agent": "a"}, "metrics": metrics, **extra}]}


_RUN = [_graded("a", "t1", True, escalated_to=None, thinking_chars=0),
        _graded("a", "t2", True, escalated_to=None, thinking_chars=0),
        _graded("a", "t3", False, error="timed out", timed_out=True),
        _graded("b", "t1", True), _graded("b", "t2", False), _graded("b", "t3", False)]


def test_pass_claim_recomputes_rate_interval_and_run_counts(tmp_path):
    path = _write(tmp_path, _RUN, _pass_claim({
        "n": {"value": 3, "decimals": 0}, "passed": {"value": 2, "decimals": 0},
        "pass_at_1": {"value": 0.667, "decimals": 3}, "pass_lo": {"value": 0.208, "decimals": 3},
        "errors": {"value": 1, "decimals": 0}, "timed_out": {"value": 1, "decimals": 0},
        "escalated": {"value": 0, "decimals": 0}, "reasoned": {"value": 0, "decimals": 0},
    }))
    [r] = verify_claims(path, root=tmp_path)
    assert r.ok, render_verification([r])


def test_pass_claim_pairs_two_agents_task_by_task(tmp_path):
    path = _write(tmp_path, _RUN, _pass_claim(
        {"pairs": {"value": 3, "decimals": 0}, "only_this": {"value": 1, "decimals": 0},
         "only_versus": {"value": 0, "decimals": 0}, "mcnemar_p": {"value": 1.0, "decimals": 3}},
        versus={"select": {"agent": "b"}}))
    [r] = verify_claims(path, root=tmp_path)
    assert r.ok, render_verification([r])


def test_pass_claim_fails_on_ungraded_rows(tmp_path):
    rows = [{"agent": "a", "task": "t1"}]
    path = _write(tmp_path, rows, _pass_claim({"n": {"value": 1, "decimals": 0}}))
    [r] = verify_claims(path, root=tmp_path)
    assert not r.ok and "grade" in r.error


def test_pass_claim_fails_on_two_answers_to_one_task(tmp_path):
    rows = [_graded("a", "t1", True), _graded("a", "t1", False)]
    path = _write(tmp_path, rows, _pass_claim({"n": {"value": 1, "decimals": 0}}))
    [r] = verify_claims(path, root=tmp_path)
    assert not r.ok and "more than once" in r.error


def test_pass_claim_counts_zero_errors_when_the_run_records_errors(tmp_path):
    # "b" never errored, but "a" did, so the run writes `error` when one happens
    path = _write(tmp_path, _RUN, {"claims": [{
        "id": "p", "kind": "pass_at_1", "artifact": "experiments/run.jsonl",
        "select": {"agent": "b"}, "metrics": {"errors": {"value": 0, "decimals": 0}}}]})
    [r] = verify_claims(path, root=tmp_path)
    assert r.ok, render_verification([r])


def test_pass_claim_reasoning_unreported_is_unknown_not_zero(tmp_path):
    # the bench writes thinking_chars null when the agent has no telemetry for it
    rows = [_graded("a", "t1", True, thinking_chars=0), _graded("a", "t2", True, thinking_chars=None)]
    path = _write(tmp_path, rows, _pass_claim({"reasoned": {"value": 0, "decimals": 0}}))
    [r] = verify_claims(path, root=tmp_path)
    assert not r.ok


def test_pass_claim_without_a_recorded_field_has_no_number(tmp_path):
    rows = [_graded("a", "t1", True)]  # an older run that never wrote escalated_to
    path = _write(tmp_path, rows, _pass_claim({"escalated": {"value": 0, "decimals": 0}}))
    [r] = verify_claims(path, root=tmp_path)
    assert not r.ok


# ── the real manifest ────────────────────────────────────────────────────────


def test_committed_claims_still_match_their_artifacts():
    """The headline numbers in README.md and docs/RESULTS.md are recomputed
    here from the per-case JSONL files in the repo. A failure means the prose
    and the data disagree — fix one of them, do not relax this test."""
    results = verify_claims(DEFAULT_CLAIMS, root=PROJECT_ROOT)
    assert results, "claims manifest is empty"
    failures = [r for r in results if not r.ok]
    assert not failures, render_verification(results)


# ── a cloud line another model answered ──────────────────────────────────────


def _agentbench_claims(tmp_path: Path, **row) -> list:
    line = {"repo": "attrs", "sha": "abc123def456", "arm": "claude:claude-opus-5-5",
            "cond": "blind", "resolved": True, "rep": 0, "machine": "m",
            "tier": "test-verified", "committed": "2026-05-01", "secs": 1.0,
            "timed_out": False, "limit_s": 600, **row}
    claim = {"id": "t", "description": "d", "kind": "agentbench",
             "artifact": "experiments/run.jsonl",
             "select": {"arm": line["arm"], "cond": "blind"},
             "metrics": {"tasks": {"value": 1, "decimals": 0}}}
    return verify_claims(_write(tmp_path, [line], {"claims": [claim]}))


def test_a_cloud_line_another_model_answered_fails_verification(tmp_path):
    [r] = _agentbench_claims(tmp_path, models=["claude-haiku-5", "claude-opus-5-5"])
    assert not r.ok
    assert "attrs abc123def" in r.error and "claude:claude-opus-5-5" in r.error
    assert "claude-haiku-5" in r.error


@pytest.mark.parametrize("row", [
    {"models": ["claude-opus-5-5"]},  # the pinned model alone
    {"arm": "claude:qwen3.5:latest@ctx=131072", "models": ["agentbench/served"]},  # a local arm
    {},  # recorded before the field
])
def test_matching_local_and_older_lines_verify(tmp_path, row):
    [r] = _agentbench_claims(tmp_path, **row)
    assert r.ok, r.error
