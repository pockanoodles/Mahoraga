"""One place decides the Ollama URL: OLLAMA_BASE_URL, read when a call is made.

The conftest clears the variable for every test, so each test here sets it
itself and checks that the call goes where it points. The tests that follow the
URL into the router's planner, workers, adapters, roster and saved settings
left with the app in 2026-12; these are the study's.
"""
from __future__ import annotations

import importlib

from mahoraga.config import DEFAULT_OLLAMA_URL, ollama_base_url

STUDIO = "http://studio:11434"


# ── The function ────────────────────────────────────────────────────────────


def test_the_default_is_the_local_server():
    assert ollama_base_url() == DEFAULT_OLLAMA_URL == "http://localhost:11434"


def test_the_variable_wins_and_loses_its_trailing_slash(monkeypatch):
    monkeypatch.setenv("OLLAMA_BASE_URL", STUDIO + "/")
    assert ollama_base_url() == STUDIO
    assert ollama_base_url("http://roster:11434") == STUDIO


def test_a_blank_variable_is_not_a_url(monkeypatch):
    monkeypatch.setenv("OLLAMA_BASE_URL", "  ")
    assert ollama_base_url() == DEFAULT_OLLAMA_URL
    assert ollama_base_url("http://roster:11434/") == "http://roster:11434"


def test_it_is_read_on_every_call(monkeypatch):
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://one:11434")
    assert ollama_base_url() == "http://one:11434"
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://two:11434")
    assert ollama_base_url() == "http://two:11434"


# ── The audit ─────────────────────────────────────────────────────────────────


def test_the_audit_keeps_its_loopback_default_and_reads_the_variable(monkeypatch):
    from mahoraga.agentbench import ollama

    try:
        monkeypatch.delenv("OLLAMA_BASE_URL", raising=False)
        importlib.reload(ollama)
        assert ollama.BASE_URL == "http://127.0.0.1:11434"
        monkeypatch.setenv("OLLAMA_BASE_URL", STUDIO + "/")
        importlib.reload(ollama)
        assert ollama.BASE_URL == STUDIO
    finally:
        monkeypatch.delenv("OLLAMA_BASE_URL", raising=False)
        importlib.reload(ollama)
