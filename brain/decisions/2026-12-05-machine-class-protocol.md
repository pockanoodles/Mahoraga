# ADR 2026-12-05 — The map is drawn by machine class, under a versioned protocol

## Status
Accepted in direction on 2026-12-05. Kaito asked how Mahoraga stands in the field, said the
method of comparison is the product, and answered "ok start working" to the recommendations
below. The numbers fixed here (the time budget, the levels, the batch rule) are new in this
record, and they bind once the PR that adds it merges.

**Supersedes:** decision 3 of `2026-11-08-caught-up-by-capability.md` (the same agent on both
sides as the standing). **Refines:** decision 1 of `2026-11-08-the-map.md` (what a row is).
**Stands:** the 10-point margin, Tango's interval, the four standings, the commit-date split,
the confirmation rule and the price column, all from the two 11-08 records.

## Context

**1. Architecture changes act on what fits a machine.** Mixture-of-experts models with 2.5B
to 3B active parameters, distillation onto 9B bases, expert streaming from SSD, speculative
decoding and the MLX engine all change what a given amount of memory can run, and how fast.
A row keyed on a model goes stale with each release. A row keyed on a machine stays the
same question while the answer moves.

**2. The field measures the weights gap and nobody measures the hardware gap.** Epoch AI puts
the best open-weight models about four months behind the closed frontier, and Artificial
Analysis puts them 12 to 26 points behind, but both measure models that need datacenter
hardware. Epoch's estimate for models that fit one consumer GPU dates from August 2025 and
had no refresh as of the 2026-11-07 landscape pass (`brain/research/2026-11-07-landscape.md`).
No source found measures, on the same tasks, how much of the gap is the weights and how much
is the machine.

**3. The same-agent standing ties a crossing to Anthropic's harness.** Claude Code is tuned
for Claude. Holding it fixed on both sides makes a crossing wait for local models to do well
inside it, while the map asks where local AI, a whole system, has caught up. Harness effects
are large: trimming old tool results under a 20k window took Qwen3.6 from 43 to 72 complete
solutions on 169 SWE-bench Verified tasks (arXiv 2608.26218). Today the best local setup
measured is the same agent (Claude Code and qwen3.5 beat aider and qwen3.5, 34 to 18 of 47 on
the Studio), so the two rules agree on every published row. They will drift apart.

**4. The test has never said "caught up" for a model that isn't Anthropic's.** Haiku 5.5
against Opus 5.5 reads caught up (a gap of 0 with an interval of −7.6 to +7.6 points,
`paired_difference(0, 0, 47)`), but only because both solved all 47 tasks. That shows the
statistics can say yes. It doesn't show the pipeline would notice a level model of another
make.

**5. Nothing records which model answered.** RuBench (arXiv 2607.06411) caught Claude Code
substituting the model on 20% of tasks through a safeguard fallback. On 12-05 every one of
the 141 published cloud attempts (47 a tier) was checked from its transcript on the OptiPlex,
and each was answered by its tier's pinned model alone. The ledger doesn't carry that, so
the next run could differ without anyone seeing it.

**6. Time already bounds every result.** Every published attempt ran under a 90-minute limit.
Every solve finished inside 46 minutes: aider and qwen3.5 on the laptop at most 45.6,
Claude Code and qwen3.5 on the Studio at most 22.2, and the cloud tiers at most 2.5.

**7. The mined tasks spread by size.** Of the 537 tasks mined by 12-05, 291 have a fix of 20
changed lines or fewer, 200 have 21 to 80 and 46 have 81 to 250. On the Studio's same-agent
run, small self-contained functions came close and class machinery did not.

**8. The rules live in seven ADRs.** A reader who wants to know what a row means has to read
them in order and apply the supersessions.

## Decision

1. **A row is one kind of work on one machine class.** A class is the memory a model can use:
   16 GB, 32 GB and 64 GB for now, and each cell names the machine it ran on. The local side
   of a cell is the best frozen configuration measured on that class. The model is an entry
   in a cell, not an axis of the map, so a new architecture enters the map without changing
   what a row asks.
2. **Every attempt gets 90 minutes of wall clock, on every arm and every class.** One attempt
   a side on each task decides the standing. Every published run used this limit, so no row
   changes. Changing it takes a new ADR. Without a fixed budget, a model that reasons for
   hours could buy accuracy with time, and "caught up in nine hours" is not caught up.
3. **The best frozen configuration stands for local, and the same agent becomes the
   decomposition.** A configuration is the agent and its version, the model file's digest,
   the quantization, the engine, the context, the output cap and the flags. It is
   registered in the repository with the date it was frozen. A cell prints the registered
   configuration with the best standing on the class's tasks, and every registered
   configuration's results are published, so the choice is visible. A crossing counts only
   on tasks that no arm had run when the configuration was frozen, so tuning a harness on
   tasks already seen can't buy one. Where the best configuration isn't Claude Code driving
   a local model, that one prints beside it, and the gap between the two is the harness's
   share.
4. **Each row adds a middle column: open weights at full size.** The model is chosen by rule
   on the day a batch is cut: the top open-weight model on Artificial Analysis's index, with
   ties broken by SWE-rebench. It is served by its own vendor through an Anthropic-compatible
   endpoint, under the cloud tiers' Claude Code version and flags, through the same egress
   proxy. It splits every gap in two: the weights gap (a tier against open weights at full
   size) and the hardware gap (open weights at full size against the best that fits a
   class). It is also the first positive control, since it gives the test a model that isn't
   Anthropic's which plausibly can read "caught up".
5. **Every row prints its standing at three levels, fixed now.** Small is a fix of 20 changed
   lines or fewer, medium is 21 to 80, and large is 81 to 250, counted on the commit's source
   change (`gold_lines`). A crossing is printed for the levels it holds on. A pooled crossing
   where a level reads "behind" prints as a crossing on the levels that hold, so a crossing
   on easy work can't read as one on all of it.
6. **Every attempt records the models that answered.** A cloud attempt answered by any model
   other than its tier's is not a measurement of that tier. Verify refuses such a line, and
   the cloud arm pins every model role Claude Code has to the tier, as the local path
   already does.
7. **Batches are cut by rule, and the cut is published first.** Batch 1 is the published 47.
   Batch 2 is every mined task not yet run whose commit is after June 2026, the stated
   training cutoff of Opus 5.5, which comes to 127 tasks on 12-05. After that, each batch is
   every task mined since the last cut. A batch's list of commits is committed to the
   repository before any attempt on it runs.
8. **The rules live in one versioned protocol.** `PROTOCOL.md` holds every rule a row is
   measured under, with the record behind each and the code that enforces it. This record
   makes it version 1. A change to a rule in its sections 1 to 7 takes a new ADR and a new
   version, and every row and ledger line names the version it was measured under.

## Alternatives considered

- **Keep rows keyed on a model.** Rejected for context 1.
- **Keep the same agent as the standing.** Rejected for context 3. It stays as the
  decomposition, where it answers how much of a gap is the harness.
- **No time budget.** Rejected for decision 2's reason.
- **A 60-minute budget.** It would change no published result either, since every solve so
  far took under 46 minutes. 90 is what every run already used, so changing it buys nothing.
- **Levels by what the cloud spent on a task.** Rejected: the cost depends on the cloud model
  being compared, so the levels would move with the thing they help measure.
- **Rebalance batch 2 across repositories.** Rejected: batch 2 leans on tomlkit (58 of 127),
  but choosing tasks is what the batch rule exists to prevent. Standings print per
  repository as well.
- **Speech to text first, as the positive control.** Deferred. The middle column tests the
  same pipeline the coding row uses, and the speech-to-text row moves up if the middle
  column can't read "caught up" against any tier.

## Consequences

- The published rows meet version 1's rules for a standing: the 90-minute limit, one attempt
  a side, and the models that answered (checked 12-05). None is a crossing, so the freeze
  rule has nothing to test on them, and they carry version 1 once their ledger lines record
  their models.
- The laptop rows are the 16 GB class and the Studio rows are the 64 GB class. The Studio's 34
  of 47 is a 64 GB result with a 9.7B model, which is not the best that fits 64 GB. The
  laptop's own run under that configuration ended at its first night (jetsam at 131k).
- The 16 GB class needs the laptop to run batch 2 under a configuration frozen before the
  cut. The middle column needs a vendor account. Both are Kaito's to grant.
- The 64 GB class's best configuration needs Studio time, so it waits for Adly.
- The guard the 11-08 record describes ("the site's build refuses a crossing that has no
  confirmation claim") isn't in the code yet. `PROTOCOL.md` marks it pending with the other
  guards version 1 adds.
- `docs/specs/research-protocol.md` is the April protocol for the router's research
  questions, and `brain/state/findings.md` scores against it. It belongs to the app, so it
  stays where it is and moves with the app if the study is split out.
- `CLAUDE.md` and the README point to `PROTOCOL.md`.
