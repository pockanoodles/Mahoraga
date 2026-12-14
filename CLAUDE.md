# Mahoraga — CLAUDE.md

## Project
A dated map of where local AI has caught up with cloud AI (direction 2026-11-08, ADR `brain/decisions/2026-11-08-the-map.md`, refining `2026-10-29-long-term-study.md`). A row is one kind of work with local and cloud (every Claude tier) on the same tasks, and local has caught up with a tier when the cloud's lead on those tasks stays under a fixed 10-point margin across its 95% interval (ADR `2026-11-08-caught-up-by-capability.md`; the break-even line is the price column, not the test). Since 2026-12-05 a row is one kind of work on one machine class (16, 32, 64 GB), local is one configuration nominated and frozen before the tasks it is judged on, and every rule lives in `PROTOCOL.md`, versioned: a rule changes only through a new ADR and a new version (ADR `2026-12-05-machine-class-protocol.md`). Coding comes first because commits grade themselves with their tests. The README is the study. The stay / split / switch verdict is the reader's tool for placing their own repo on the map. Pooled results across users wait for the conditions in the 10-29 ADR. GitHub: pockanoodles/Mahoraga

**This repo is the study only (split 2026-12, plan step 1).** The router, the HTTP app, the MCP server and the web UI left for `pockanoodles/mahoraga-router` (`~/Projects/mahoraga-router`, script `orch`), which depends on this package at a pinned commit. The study never imports the router. Routing stays the last stage, built there only once a row has crossed.

**Stack:** Python 3.12, httpx, typer. Distribution `mahoraga-audit`, script `mahoraga` only.  
**Trunk:** `main` — trunk-based flow: short-lived `feat/`/`fix/`/`chore/` branches → PR → CI (`pytest -m "not slow"`, `mahoraga bench verify`) → merge. Releases are tags (`v2.0`, …), not branches; `release.yml` publishes on every `v*` tag.  
**Worktrees (2026-10-28, path 2026-12-09):** work on a branch in `.claude/worktrees/<name>` (`git worktree add -b <branch> .claude/worktrees/<name> origin/main`), the path every repo uses and `bin/check` enforces, never in the main checkout. That checkout stays on `main`: launchd runs the audit worker (`com.mahoraga.audit-worker`, `mahoraga agentbench worker`) from its working tree, so any branch checked out there becomes its code at the next restart. After a merge, `git pull` there and `launchctl kickstart -k gui/501/com.mahoraga.audit-worker`. Until the split's deploy (plan step 4), both `com.mahoraga.orch` and the worker still run the old `orch` entry point from here, so pulling the split onto main breaks both: stop them first, and let step 4 move the daemon to the router's checkout and reinstall the worker as `mahoraga`.  
**Tests:** `pytest -m "not slow"` from project root. **Claims:** `mahoraga bench verify` recomputes every number in `experiments/claims.json` from committed results.

## Repo Layout
- `mahoraga/agentbench/` — mining tasks from a repo's commits, running agents on them, grading by the repo's tests, run manifests, the queue worker
- `mahoraga/audit/` — capability, evidence, pricing, usage, the stay / split / switch verdict, claims
- `mahoraga/verify.py`, `mahoraga/pass_claims.py` — recompute the claims in `experiments/claims.json`
- `mahoraga/cli/` — the `mahoraga` command; `service.py` and `systemd.py` are the background-job machinery (the router imports them for its server)
- `mahoraga/demo/` — the packaged demo bench and its reader
- `mahoraga/paths.py`, `version.py`, `config.py` — state home (`$MAHORAGA_HOME`, else `~/.mahoraga-v2`), version, `ollama_base_url`
- `experiments/` (claims and committed results), `scripts/` (site export, demo data), `site/`, `docs/`, `packaging/homebrew`, `tests/`

## Running
- `mahoraga audit mine|preflight|run|report|verdict <repo>` — the audit (`agentbench` is the old name, same commands)
- `mahoraga audit service install` — the queue worker as a launchd job / systemd unit
- `mahoraga bench verify` — recompute every claim
- `pytest -m "not slow"` — run tests

## Hardware
MacBook Pro (Nov 2024), M-series, 16 GB unified memory. Qwen3.5 9.7B Q4_K_M generates at ~14.5 t/s idle on AC, 10–11 t/s while the machine is in use (measured 2026-09-30, Ollama 0.34.4, 32k context; the earlier "~30 t/s" never held on this setup).

## Brain / Journal

The repo-local brain lives at `brain/` in the project root. After completing a major feature, making an architectural decision, or hitting a significant tradeoff — write to the brain.

**For session journals:** write a new file at `brain/journal/YYYY-MM-DD-<slug>.md` using the format in the spec.

**For architecture decisions:** write a new file at `brain/decisions/YYYY-MM-DD-<title>.md` using the ADR format.

**For state changes:** update `brain/state/current_state.md`.

Do this once per meaningful chunk of work, not per file edit. The goal is a searchable record of *why* decisions were made, not a commit log.

## Brain Capture (Automatic)

At the start of every conversation, call `mcp__obsidian-brain__get_session_briefing` silently to load context from the Obsidian vault. Mention it only if something directly relevant surfaces.

During conversation, proactively call obrain MCP tools when:
- **Decision** (architecture, routing, tradeoff) → `mcp__obsidian-brain__auto_file` with `context="decision"`
- **Idea / design / concept** → `mcp__obsidian-brain__auto_file` with `context="concept"`
- **End of meaningful work chunk** → `mcp__obsidian-brain__write_journal` with a summary
- **Routine notable exchange** → `mcp__obsidian-brain__append_to_note` on today's daily note (one-liner)

Filter rule: decision = would go in a commit message or ADR. Concept = something you'd want to find in 3 months. Everything else = one-liner on daily note.

On demand: when the user references past work, call `mcp__obsidian-brain__search_brain` and surface the result inline.
