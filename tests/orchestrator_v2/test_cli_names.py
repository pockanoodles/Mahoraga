"""Tests for the CLI's product names: `mahoraga`, `audit` beside `agentbench`
and `version`. The router's half (`serve --headless`, the `orch` script) left
with the app in 2026-12."""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

import typer.main
from typer.testing import CliRunner

from mahoraga.cli.agentbench import app as agentbench_app
from mahoraga.cli.main import app

WIDE = {"COLUMNS": "200"}  # so help isn't wrapped mid-sentence
PYPROJECT = Path(__file__).resolve().parents[2] / "pyproject.toml"


def _text(output: str) -> str:
    """Help as a person reads it: no colour codes, no box borders, no wrapping."""
    plain = re.sub(r"\x1b\[[0-9;]*m", "", output)
    return " ".join(re.sub(r"[│╭╮╰╯─]", " ", plain).split())


def _run(*args: str, **kw):
    return CliRunner(env=WIDE).invoke(app, list(args), **kw)


def test_the_cli_says_what_the_product_is_for():
    out = _run("--help")
    assert out.exit_code == 0
    assert "Is local coding AI worth it for your code? Measure it on your own commits." in _text(out.output)
    commands = typer.main.get_command(app).commands
    for name in ("version", "demo", "audit", "agentbench", "bench", "verify"):
        assert name in commands
    assert "serve" not in commands  # the server is the router's


def test_audit_is_the_agentbench_commands_under_the_product_name():
    out = _run("audit", "--help")
    assert out.exit_code == 0
    assert "Measure local agents on your own repo" in _text(out.output)
    commands = typer.main.get_command(app).commands
    audit, legacy = commands["audit"], commands["agentbench"]
    expected = set(typer.main.get_command(agentbench_app).commands)
    assert expected >= {"mine", "preflight", "doctor", "run", "report", "verdict"}
    assert set(audit.commands) == set(legacy.commands) == expected
    for name in expected:  # the same command, not a copy that drifts
        assert audit.commands[name].help == legacy.commands[name].help
        assert [p.name for p in audit.commands[name].params] == [p.name for p in legacy.commands[name].params]


def test_the_old_name_is_kept_and_marked_as_the_old_name():
    out = _run("agentbench", "--help")
    assert out.exit_code == 0 and "mine" in _text(out.output)
    assert "Same as `audit`" in _text(_run("--help").output)


def test_both_names_run_the_same_command(tmp_path, monkeypatch):
    monkeypatch.setenv("MAHORAGA_AGENTBENCH_ROOT", str(tmp_path / "state"))
    repo = tmp_path / "some-repo"
    via_audit = _run("audit", "report", str(repo))
    via_old_name = _run("agentbench", "report", str(repo))
    assert via_audit.exit_code == via_old_name.exit_code == 0
    assert via_audit.output == via_old_name.output and "no attempts yet" in via_audit.output
    assert not (tmp_path / "state").exists()  # reading a bench that isn't there makes nothing


def test_version_prints_the_package_version_and_nothing_else():
    from mahoraga.__version__ import __version__

    out = _run("version")
    assert out.exit_code == 0
    assert out.output == __version__ + "\n"


def test_the_version_is_the_one_the_package_declares():
    """One source (mahoraga/__version__.py), whatever the distribution is
    called on PyPI and whether or not it is installed. Moved from
    test_audit_api.py."""
    from mahoraga import version
    from mahoraga.__version__ import __version__

    assert version.package_version() == __version__


def test_the_one_console_script_starts_the_study():
    scripts = tomllib.loads(PYPROJECT.read_text())["project"]["scripts"]
    assert scripts == {"mahoraga": "mahoraga.cli.main:main"}  # `orch` is the router's


def test_the_demo_prints_the_packaged_benchs_report(tmp_path, monkeypatch):
    """It reads the bench inside the package and writes nothing, so it runs
    with an empty home and no bench root of the user's."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("MAHORAGA_HOME", str(tmp_path / "state"))
    monkeypatch.delenv("MAHORAGA_AGENTBENCH_ROOT", raising=False)
    out = _run("demo")
    assert out.exit_code == 0, out.output
    assert "recorded run of 18 real commits" in out.output
    assert "aider:qwen3.5:latest" in out.output and "5/18" in out.output
    assert list(tmp_path.iterdir()) == []
