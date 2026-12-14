# ADR 2026-12-13 — Grading runs in the sandbox, and a switch must be priced

## Status
Accepted (2026-12-13). Roadmap item R3 of the December audit (`docs/audit-2026-12.md`, local),
built from scout ad6p's brief in desk job tbbe. Kaito chose R3 for the break.

## Context

Two findings from the December audit and Codex's read of `PROTOCOL.md` (#108) stood between
Mahoraga and anyone else's repository.

**I2: grading ran unconfined.** `proc.run_pytest` ran the tests that grade an attempt with the
harness's whole environment (`{**os.environ, ...}`), no sandbox and a HOME shared across every
run of a bench. The tests import the code the agent wrote, so an attempt's code ran with the
user's API keys in its environment, the network open and write access to the whole account.
The agent itself was sandboxed. The code it left behind was not.

**I1: a switch skipped the price.** `verdict._decide` returned a confident SWITCH whenever
local's interval floor was at least 80% and 90% of the work could wait, before any pricing.
Against Claude Haiku 5.5 at about a cent a task, local at 85% costs more than the cloud in
triage time alone, and the verdict still said switch.

**Found while building it: the harness ran the agent's git.** After an attempt the harness
runs `git status`, `git diff` and `git checkout` in the clone, outside any sandbox and with
its own environment (the cloud arm's token included). The agent can write the clone's `.git`.
A `core.fsmonitor` command in `.git/config` runs on `git status`, and a `post-checkout` hook
runs when the harness checks a touched test file back out. Both were confirmed on a scratch
repository. Stashes, branches and commits an agent left also outlived its attempt, which is
how Opus's 11-05 stash reached Sonnet's and Haiku's attempts on 11-08.

## Decision

1. **The grader uses the agents' sandbox, with no network at all.** `run_pytest` wraps the
   command in `agents.sandboxed()` with `loopback=[]` (macOS `sandbox-exec`, Linux `bwrap`).
   Writes go only to the clone and a HOME made fresh for each run and deleted after it. The
   default grader hides what the agent can't see (`runner.confinement`: the source repo and
   the bench root). Mining's gates run under the same confinement, hidden paths included
   (`mine.confinement`), so a task is gated exactly as it is graded: a test that reads into
   the source repo fails at the gate, not on the gold patch.
2. **The environment is an allowlist**: `PATH`, the locale, and the run's own `HOME` and
   `TMPDIR`, plus `PYTHONDONTWRITEBYTECODE`. `TMPDIR` is beyond the brief's list because
   without it Python's temp files fall back to `/tmp`, which the macOS profile doesn't let
   the tests write.
3. **Where no sandbox can apply, grading runs bare under the allowlist.** That covers machines
   with neither tool and Mahoraga running inside another sandbox (ops' builders), which macOS
   refuses to nest. `agents.sandbox_applies()` probes once by running `true` under the same
   wrapper. Refusing to grade there instead would stop every builder from running the suite,
   and an agent run without a sandbox is already refused unless forced.
4. **A switch is a split that goes all the way, so it clears the same break-even.** The
   strong-rate condition now upgrades only a confident SPLIT that saves money at the
   interval's low end. A subscription split for headroom under the cap saves none and stays a
   split (Codex review 20261213-045550-82513). Anything else keeps its call and gains a sensitivity line saying why it
   isn't a switch. With no price (an API price of $0 per task, or a plan with no tier below or
   no capacities) the call is made unconfident and its reason says a switch can't be priced.

5. **The clone's `.git` is replaced whole before the harness runs git there**
   (`mine.restore_git`): after every attempt, and in each reset. The clean copy is built
   once per task base by fetching `base` into a new repository, so only objects reachable
   from it cross, and none of the clone's config, hooks, refs or stash. It is kept beside
   the clone under the bench root, which the agent can't read or write. The working tree is
   untouched, so an attempt's edits read as changes against `base`. An edit the agent
   committed now counts, where before it read as no edit.

## What this doesn't cover

Reads of world-readable system files; escapes from the kernel or the sandbox itself;
`sandbox-exec` being deprecated by Apple (it still works on macOS 26); any machine where no
sandbox applies, where only the allowlist and the fresh HOME hold.

## Consequences

- Benches mined before today were gated with the old environment, where a pass-to-pass
  test could need the network or a harness variable. Grading them under the new rules
  unchecked would count such a test against the model, and pool old-rule attempts with
  new ones. So the rules carry a label (`proc.grading()`: `v1` from today, `v1-bare` where
  no OS sandbox applies, empty and shown as `v0` before), each task the rules its gates ran
  under (`Task.graded`) and each attempt the rules it was graded under (`Attempt.grading`).
  A task gated bare is checked again on a machine where the sandbox applies. `run_attempt` refuses a task gated under older
  rules. `run_matrix` brings it current first (`mine.bring_current`, Kaito's choice of
  2026-12-13 over refusing until a separate command ran, or shipping the gap): its gates
  run again under the new rules, and its attempts move to `attempts/graded-v0/`, kept and
  out of every count, which opens its cells again. If the real fix still holds, the task
  is stamped current; if not, it leaves for `dropped.json` with the reason. Evidence
  refuses to pool attempts of two gradings, as it already refused two tiers (counting only
  the tasks a verdict reads), and so do exported rows (`grading` is exported) and the claims
  read off them. A bench's summary counts its newest grading only and says how many older
  attempts it left out. A bench that leaves the same rules twice gets a second archive
  (`graded-v0.2/`), never an overwritten one. So a bench
  half re-run has no verdict until the night finishes it. Published rows are recorded
  attempts and don't change; a bench's live view loses its old attempts the first time
  anything new runs on it.
- A test that kept state in HOME across runs no longer can. The harness's own flaky-test
  fixture counted its runs there and now counts in the clone.
- In `PROTOCOL.md`'s table, grading in a sandbox is built, and a fresh copy per attempt is
  partly built: each attempt now starts from a clean `.git`, then `git reset --hard` and
  `git clean -fdx`, but the clone is still reused and aider's and opencode's homes persist.

Tests: `test_graded_code_sees_none_of_the_harness_environment`,
`test_each_graded_run_gets_a_fresh_home`, `test_graded_code_has_no_network_and_cant_read_hidden_paths`,
`test_a_file_attempt_one_leaves_is_gone_in_attempt_two`,
`test_nothing_an_agent_writes_in_git_runs_or_outlives_its_attempt`,
`test_a_switch_must_clear_the_break_even_not_just_a_high_floor`,
`test_an_unpriced_cloud_never_gets_a_switch`, `test_headroom_alone_never_becomes_a_switch`,
`test_a_test_that_reads_the_source_repo_is_gated_as_it_is_graded`,
`test_an_old_task_is_rechecked_and_its_old_attempts_kept_apart`,
`test_an_old_task_whose_gates_no_longer_hold_is_set_aside`,
`test_a_verdict_never_pools_attempts_graded_under_different_rules`,
`test_a_task_gated_without_a_sandbox_is_checked_again_where_one_applies`,
`test_cloud_evidence_checks_the_grading_only_on_the_tasks_it_reads`,
`test_exported_rows_never_pool_two_gradings`,
`test_leaving_the_same_rules_twice_keeps_both_archives`,
`test_a_summary_counts_one_grading_and_says_what_it_left_out`,
`test_tonight_sees_a_finished_old_bench_as_work_left`,
`test_an_interpreter_linked_from_a_hidden_dir_still_grades`.
