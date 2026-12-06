# ADR 2026-12-05 — The map is drawn by machine class, under a versioned protocol

## Status
Accepted in direction on 2026-12-05. Kaito asked how Mahoraga stands in the field, said the
method of comparison is the product, and answered "ok start working" to the recommendations
in decisions 1 to 4 and 8. The rest, and the numbers fixed here (the time budget, the
levels, the batch rule), came out of writing the protocol and its review the same day, and
they bind once the PR that adds this record merges.

**Supersedes:** decision 3 of `2026-11-08-caught-up-by-capability.md` (the same agent on both
sides as the standing), and its decision 5 where this record's crossing conditions are
stricter. **Refines:** decision 1 of `2026-11-08-the-map.md` (what a row is). **Stands:** the
10-point margin, Tango's interval, the four standings and the price column.

## Context

**1. Architecture changes act on what fits a machine.** Mixture-of-experts models with 2.5B
to 3B active parameters, distillation onto 9B bases, expert streaming from SSD, speculative
decoding and the MLX engine all change what a given machine can run, and how fast. A row
keyed on a model goes stale with each release. A row keyed on a machine stays the same
question while the answer moves.

**2. The field measures the weights gap, not the hardware one.** Epoch AI puts the best
open-weight models about four months behind the closed frontier, and Artificial Analysis
puts them 12 to 26 points behind, but both measure models that need datacenter hardware.
Epoch's estimate for models that fit one consumer GPU dates from August 2025 and had no
refresh as of the 2026-11-07 landscape pass (`brain/research/2026-11-07-landscape.md`). No
source found puts a tier, open weights at full size and the best that fits a machine on the
same tasks.

**3. The same-agent standing ties a crossing to Anthropic's harness.** Claude Code is tuned
for Claude. Holding it fixed on both sides makes a crossing wait for local models to do well
inside it, while the map asks where local AI, a whole system, has caught up. Harness effects
are large: trimming old tool results under a 20k window took Qwen3.6 from 43 to 72 complete
solutions on 169 SWE-bench Verified tasks (arXiv 2608.26218). Today the best local setup
measured is the same agent (Claude Code and qwen3.5 beat aider and qwen3.5, 34 to 18 of 47 on
the Studio), so the two rules agree on every published row.

**4. The test has never said "caught up" for a model that isn't Anthropic's.** Haiku 5.5
against Opus 5.5 reads caught up (a gap of 0 with an interval of −7.6 to +7.6 points,
`paired_difference(0, 0, 47)`), but only because both solved all 47 tasks.

**5. Nothing recorded which model answered.** RuBench (arXiv 2607.06411) caught Claude Code
substituting the model on 20% of tasks. On 12-05 the 141 published cloud attempts (47 a
tier) were read from their transcripts on the OptiPlex, and each was answered by its tier's
pinned model alone.

**6. Time already bounds every result.** Every published attempt ran under a 90-minute limit,
and every solve finished inside 46 minutes: aider and qwen3.5 on the laptop at most 45.6,
Claude Code and qwen3.5 on the Studio at most 22.2, the cloud tiers at most 2.5.

**7. The mined tasks spread by size.** Of the 537 tasks mined by 12-05, 291 have a fix of 20
changed lines or fewer, 200 have 21 to 80 and 46 have 81 to 250.

**8. The rules lived in seven ADRs**, and a reader had to apply the supersessions in order.

**9. Codex's read of the draft protocol found the harness weaker than the draft said** (run
20261205-171708-44884, 13 findings, all kept after checking the code):
- Grading runs pytest outside the sandbox with the harness's environment, and pytest
  imports the agent's code (`agentbench/proc.py`).
- Each task's clone is reset and reused across attempts and arms. aider's and opencode's
  homes persist, they inherit the environment, and on macOS they can reach any loopback
  port.
- An arm's identity is the agent, the model tag and the context, so a change of output cap,
  agent version, engine or weights behind a tag can resume onto old results.
- Rebuilding a task deletes its attempts.
- A reply the agent can't act on is retried when nothing was edited, which gives a
  configuration that can't work extra chances.
- The draft's confirmation rule passed when a one-task batch read "open".
- Picking the configuration with the best standing on the tasks it is judged on is
  selection on the evaluation.
- Machines with the same memory differ in speed under a time budget.
- The middle column and the best local configuration differ in more than the hardware.
- The commit-date split uses the committer date and the cloud's cutoff for every model.
- The crossing guard the 11-08 record describes was never built.

**10. The clone reuse left traces.** 96 of the 407 clones on the OptiPlex held leftovers,
mostly clones of dropped commits that no attempt runs in. In more-itertools `842a2b1`, a
dangling commit from Opus's `git stash` on 11-05 sat in the clone Sonnet and Haiku used on
11-08. No clone holds a stash entry or an extra branch, and none of the 141 transcripts ran
a command that reaches unreachable objects, so the published cloud rows stand. The same
scan showed tasks that revert an earlier commit can be solved by reading that commit
(`93c1cf8`, where Sonnet ran `git revert`).

## Decision

1. **A row is one kind of work on one machine class.** A cell is one machine, named with its
   chip, its memory and the memory the model could use. Cells are grouped by the memory a
   model can use (16 GB, 32 GB and 64 GB for now). A model served from another machine is
   never local. The model is an entry in a cell, not an axis of the map.
2. **Every attempt gets 90 minutes of wall clock, on every arm and every class.** Every
   published run used this limit, so no row changes. Without a fixed budget, a model that
   reasons for hours could buy accuracy with time.
3. **One nominated configuration stands for local on a class.** A configuration is the agent
   and its version, the model file's digest, the quantization, the engine, the context, the
   output cap and the flags. It is registered with its freeze date and an id derived from
   its contents, and the id is part of every attempt's identity. Before a batch runs, each
   class has one nominee, chosen on tasks already run and frozen before the cut. The class's
   standing on the batch is the nominee's. Other configurations may run the batch and are
   published as exploratory, and a crossing is never read off whichever did best. Claude Code
   driving a local model stays as a controlled comparison where the model is held fixed,
   which is what can pin part of a gap on the harness.
4. **Each row adds a middle column: open weights at full size.** The model is the top
   open-weight model on Artificial Analysis's index, on the day a batch is cut, whose
   weights can be downloaded that day and whose own vendor serves an Anthropic-compatible
   endpoint, with ties broken by SWE-rebench. (Index v5 lists Kimi K3.1 Pro as the top open
   model at 46 before its weights are out. Among models with downloadable weights, DeepSeek
   V4.1 Flash and GLM-5.3 lead at 32.) It runs
   under the tiers' Claude Code version and flags, through the same egress proxy. The three
   columns are comparisons between whole systems. Pinning a gap on the weights, the
   hardware or the harness takes a comparison that changes one thing. The middle column is
   also the first positive control, since it gives the test a model that isn't Anthropic's
   that plausibly can read "caught up".
5. **Every row prints its standing at three levels, fixed now.** Small is a fix of 20 changed
   lines or fewer, medium is 21 to 80, and large is 81 to 250, counted on the commit's source
   change (`gold_lines`).
6. **Every attempt records the models that answered.** A cloud attempt answered by any model
   other than its tier's is not a measurement of that tier. The cloud arm pins every model
   role Claude Code has to the tier, as the local path already does.
7. **Batches are cut by rule, and the cut is published first.** Batch 1 is the published 47.
   Batch 2 is every mined task not yet run whose commit is after June 2026, the stated
   training cutoff of Opus 5.5: 127 tasks on 12-05. Every later batch is cut on the first day
   of a month and holds every task mined since the previous cut. A batch's list of task
   versions is committed before any attempt on it runs, and no arm runs a task outside a
   committed batch.
8. **The rules live in one versioned protocol.** `PROTOCOL.md` holds every rule, with the
   record behind each and the code that enforces it. This record makes it version 1. A
   change to a rule in its sections 1 to 7 takes a new ADR and a new version, and every row
   and ledger line names the version it was measured under.
9. **The harness is held to the protocol before batch 2 runs.** Every attempt starts from a
   fresh copy and a fresh home with an allowlisted environment, grading runs in a sandbox,
   rebuilding a task makes a new version without deleting attempts, and a reply the agent
   can't act on is scored as the configuration's failure. Retries are only for failures of
   the infrastructure identified apart from the attempt's output. Repeat 0 is the primary
   attempt.
10. **A crossing needs every condition in section 7 of the protocol.** On top of the pooled
    standing: the next batch reads caught up or ahead on its own, as do the tasks after every
    compared model's cutoff (by author and committer date both). Every task was unrun when
    the nominee was frozen, every arm has a scored attempt on every task, and every cloud
    attempt was answered by its tier. It must hold without the tasks that revert an earlier
    commit, and it is printed only for the levels that read caught up or ahead on their own.
    One check in `audit/` decides it, and both `orch bench verify` and the site's export call
    it.

## Alternatives considered

- **Keep rows keyed on a model.** Rejected for context 1.
- **Keep the same agent as the standing.** Rejected for context 3. It stays as a controlled
  comparison.
- **The best configuration on the batch's own results.** The first draft. Rejected for
  context 9: it is selection on the evaluation, however many candidates are published.
- **No time budget.** Rejected for decision 2's reason.
- **A 60-minute budget.** It would change no published result either, since every solve so
  far took under 46 minutes. 90 is what every run already used, so changing it buys nothing.
- **Levels by what the cloud spent on a task.** Rejected: the cost depends on the cloud model
  being compared, so the levels would move with the thing they help measure.
- **Rebalance batch 2 across repositories.** Rejected: batch 2 leans on tomlkit (58 of 127),
  but choosing tasks is what the batch rule exists to prevent. Standings print per
  repository as well.
- **Confirmation as "the new batch doesn't read behind".** The 11-08 rule. Rejected for
  context 9: a batch too small to settle anything passed it.
- **Drop revert tasks.** Rejected: a developer has the history too. They are flagged, and a
  crossing has to hold without them.
- **Speech to text first, as the positive control.** Deferred. The middle column tests the
  same pipeline the coding row uses, and the speech-to-text row moves up if the middle
  column can't read "caught up" against any tier.

## Consequences

- The published rows stand as standings: the 90-minute limit, one attempt a side, and the
  models that answered (checked 12-05). None is a crossing, so the conditions that guard a
  crossing have nothing to test on them. They carry version 1 once their ledger lines record
  their models.
- The laptop rows are the 16 GB class and the Studio rows are the 64 GB class. The Studio's 34
  of 47 is a 64 GB result with a 9.7B model, which is not the best that fits 64 GB.
- Harness work comes before batch 2: a fresh copy and home per attempt, sandboxed grading,
  configuration ids, task versions, batch admission, the primary attempt, and the crossing
  check. No crossing can print until those guards exist.
- The 16 GB class runs batch 2 on the laptop under a nominee frozen before the cut (Kaito
  agreed on 12-05). The middle column needs a vendor account, opened once the rule names the
  model on the day of the cut. The 64 GB class's best
  nominee needs Studio time, so it waits for Adly.
- `docs/specs/research-protocol.md` is the April protocol for the router's research
  questions, and `brain/state/findings.md` scores against it. It belongs to the app, so it
  stays where it is and moves with the app if the study is split out.
- `CLAUDE.md` and the README point to `PROTOCOL.md`.
