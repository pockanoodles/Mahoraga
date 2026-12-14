"""The harness block of a run manifest says which Mahoraga measured the run."""
from __future__ import annotations

from mahoraga.agentbench import manifest
from mahoraga.version import package_version


def test_outside_a_checkout_it_records_the_version_and_no_commit(monkeypatch, tmp_path):
    monkeypatch.setattr(manifest, "HARNESS_ROOT", tmp_path)  # like site-packages: no .git
    assert manifest.harness() == {"version": package_version(), "commit": None, "dirty": None}


def test_in_this_checkout_it_also_records_the_commit():
    h = manifest.harness()
    assert h["version"] == package_version()
    assert h["commit"] and not str(h["commit"]).startswith("error")


def test_the_commit_is_this_checkouts_own():
    """HARNESS_ROOT is the repository this package sits in, not one above it: a
    worktree under .claude/worktrees/ sits inside the main checkout, so a wrong
    parents[] depth would record the main checkout's commit, and the check above
    would still see a commit."""
    import subprocess
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    assert manifest.HARNESS_ROOT == root
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True,
                          text=True, check=True).stdout.strip()
    assert manifest.harness()["commit"] == head
