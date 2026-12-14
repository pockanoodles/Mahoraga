# Mahoraga — CLAUDE.md

## Project
A dated map of where local AI has caught up with cloud AI (direction 2026-11-08, ADR `brain/decisions/2026-11-08-the-map.md`, refining `2026-10-29-long-term-study.md`). A row is one kind of work with local and cloud (every Claude tier) on the same tasks, and local has caught up with a tier when the cloud's lead on those tasks stays under a fixed 10-point margin across its 95% interval (ADR `2026-11-08-caught-up-by-capability.md`; the break-even line is the price column, not the test). Since 2026-12-05 a row is one kind of work on one machine class (16, 32, 64 GB), local is one configuration nominated and frozen before the tasks it is judged on, and every rule lives in `PROTOCOL.md`, versioned: a rule changes only through a new ADR and a new version (ADR `2026-12-05-machine-class-protocol.md`). Coding comes first because commits grade themselves with their tests. The README is the study; the app, HTTP API, MCP server and router are documented apart in `docs/app.md`, and routing stays the last stage, built only once a row has crossed. The stay / split / switch verdict is the reader's tool for placing their own repo on the map. Pooled results across users wait for the conditions in the 10-29 ADR. FastAPI backend, Python 3.12, React and Vite app in `frontend/`. GitHub: pockanoodles/Mahoraga

**Stack:** Python 3.12, FastAPI, aiosqlite, anthropic SDK, httpx  
**Trunk:** `main` — trunk-based flow: short-lived `feat/`/`fix/`/`chore/` branches → PR → CI (`pytest -m "not slow"`) → merge. Releases are tags (`v2.0`, …), not branches. Semantic-augmented routing spec: `docs/specs/semantic-routing.md`.  
**Worktrees (2026-10-28, path 2026-12-09):** work on a branch in `.claude/worktrees/<name>` (`git worktree add -b <branch> .claude/worktrees/<name> origin/main`), the path every repo uses and `bin/check` enforces, never in the main checkout. That checkout stays on `main`: launchd runs the daemon (`com.mahoraga.orch`) and the audit worker (`com.mahoraga.audit-worker`) from its working tree, so any branch checked out there becomes their code at the next restart. After a merge, `git pull` there and `launchctl kickstart -k gui/501/<label>` both.  
**Tests:** `pytest` from project root

## Repo Layout
- `backend/orchestrator/adapters/` — AgentAdapter shims (registration, capabilities, health checks)
- `backend/orchestrator/workers/` — Worker implementations (actual task execution via subprocess/API)
- `backend/orchestrator/routing/` — LinUCB bandit, quality scoring, reward calc, episodic memory, decision log
- `backend/orchestrator/service/` — FastAPI app and endpoints
- `backend/orchestrator/verifier/` — Output verification / retry gating
- `backend/orchestrator/planning/` — Task classifier and planner
- `backend/orchestrator/domain/` — Data models (Task, TaskAttempt, Mission, Run)
- `frontend/` — Vanilla JS/HTML frontend
- `tests/` — pytest suite

## Key Architecture
- Two-stage routing: keyword classifier → capability bucket → LinUCB bandit picks agent within bucket
- 9-dimensional context vector (`routing/context.py`); feature 9 (`queue_depth_norm`) is live pool depth from ExecutionPool
- dLinUCB (γ=0.98): discounted updates in `routing/strategies/linucb.py` `update()`
- Composite reward: success/quality/speed/cost (per-bucket weights, learnable via OLS)
- Spawn penalty fires when `agent_spawn_time_ms > 500`
- State: `~/.mahoraga-v2/bandit_state.json` (bandit), `~/.mahoraga-v2/routing_decisions.db` (SQLite log)

## Running
- `orch serve` — backend at localhost:8000
- `pytest` — run tests
- `orch benchmark simulate` — strategy comparison (200 synthetic tasks)
- `orch bench run --mode force-explore --prompts <bank.jsonl> --agents <roster>` — forced round-robin live batch

## Agents
Active (2 arms, local only): ollama:qwen3.5 (9.7B Q4_K_M, code/reasoning; also the escalation judge), ollama:granite4.1-8b (IBM, test/review/structured output)  
Disabled in agents.yaml: qwen3-14b (dropped 2026-07-26 — Phase 4 bench put it mid-pack behind granite at ~2× the RAM), gemma4-e4b (lowest reward in every bucket, bench 2026-05-20), deepseek-r1 (unblocks at 32 GB), lfm2, claude, claude-cli (Phase 4 cost-bench arm — runs the `claude` CLI on Max-subscription auth, reports real cost; enable only for head-to-head bench runs), codex, gemini, aider, opencode, goose  
Roster source of truth: `agents.yaml`; current snapshot in `brain/state/current_state.md`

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
