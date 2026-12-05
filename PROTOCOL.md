# The Mahoraga protocol, version 1

This file holds every rule a row on the map is measured under. Each rule names the decision
behind it and the code that enforces it, and the table at the end says which guards are
built and which are pending. Version 1 comes from
[ADR 2026-12-05](brain/decisions/2026-12-05-machine-class-protocol.md), which gathers the
rules of the records before it (listed in section 10).

A rule in sections 1 to 7 changes only through a new ADR and a new version. Every row and
every ledger line names the version it was measured under, so an old row keeps its meaning
when the rules move. Section 8's defaults belong to the reader, and changing them doesn't
change the version.

## 1. What a row measures

A row is one kind of work on one machine class. It asks whether local has caught up with
each cloud tier on the same tasks, on that class of machine.

- **Machine class.** The memory a model can use: 16 GB, 32 GB or 64 GB for now. Each cell
  names the machine it ran on. The class is the axis because architecture changes act on
  what fits a machine, and a row keyed on a model would go stale with each release.
- **Local.** The best frozen configuration measured on the class (section 3).
- **Cloud.** Each Claude tier as shipped, today Opus 5.5, Sonnet 5.5 and Haiku 5.5, under
  Claude Code at a pinned version.
- **Middle column.** The best open-weight model at full size, served by its own vendor,
  under the same Claude Code. It splits a gap into the weights gap (a tier against open
  weights at full size) and the hardware gap (open weights at full size against what fits
  the class).
- **Which work.** A kind of work joins the map only with a mechanical check, meaning one
  that marks an answer right or wrong without a model or a person judging it, and with
  tasks from real work rather than a public benchmark both sides may have trained on. A
  model never grades another model's answer, since the cloud would be grading its
  competitor. Coding is the first kind: a commit is graded by its repository's own tests.
  ([the map](brain/decisions/2026-11-08-the-map.md), decision 3)

## 2. Tasks

### 2.1 Mining

Each task is one real commit with its fix taken out and its tests left in. The task tree is
the commit's parent with the commit's test changes applied and every other change (source,
docs, config) left out. The commit has to change both Python source and a pytest module, and
its source change has to be 250 lines or fewer.

A commit is kept only when every gate passes:

1. **Gate A.** The commit's own tests pass at the commit.
2. **Gate B.** At least one of them fails at the task's base.
3. **Gold check.** With the commit's real fix applied to the sealed task, its tests give the
   results they gave at the commit, graded the way an attempt is graded.
4. **Baseline.** Some tests pass both at the base and with the fix. They become the
   pass-to-pass baseline every attempt is held to, since a test the fix itself breaks can't
   be kept passing by any correct change (SWE-bench's definition).

With `--gate-runs K`, gate B and the gold check run K times. A target whose result changes
with the fix applied drops the task, and a test whose result changes between runs is left
out of the baseline.
(`backend/orchestrator/agentbench/mine.py`)

### 2.2 Sealing

The task's repository is rebuilt so the answer can't be reached: it holds the task's tree
and the history before the commit, with no remote, no shared objects and no reflog of the
old head. `leaks()` checks that the commit is unreadable before any attempt.
(`mine.py:seal`, `mine.py:leaks`)

### 2.3 Batches

Tasks enter the map in batches cut by rule, never chosen.

- **Batch 1** is the published 47 from attrs and more-itertools.
- **Batch 2** is every mined task not yet run whose commit is after June 2026: 127 tasks
  on 2026-12-05.
- **Every later batch** is every task mined since the previous cut.

A batch's list of commits is committed to the repository before any attempt on it runs.

### 2.4 Levels

Every task has a level, fixed by the size of the commit's source change (`gold_lines`):
**small** is 20 changed lines or fewer, **medium** is 21 to 80, and **large** is 81 to 250.

### 2.5 The commit-date split

The tasks committed after the latest stated training cutoff among the cloud models compared
form their own slice: June 2026 at version 1, Opus 5.5's. A small model that remembers a
popular library is the likeliest false crossing, and these tasks can't have been seen in
training. The OptiPlex mines new commits nightly, so the slice grows with the map.

## 3. Arms

### 3.1 Configurations

A configuration is everything that decides an attempt besides the task: the agent and its
version, the model file's digest, the quantization, the engine (llama.cpp or MLX), the
context, the output cap and the flags. It is registered in the repository with the date it
was frozen.

### 3.2 The freeze rule

A crossing (section 7) counts only on tasks that no arm had run when the local
configuration was frozen. A harness tuned on tasks it has already seen can't buy one.

### 3.3 The best on a class

A cell prints the registered configuration with the best standing on the class's tasks.
Every registered configuration's results are published, so the choice is visible. Where the
best configuration isn't Claude Code driving a local model, that one prints beside it, and
the gap between the two is the harness's share. ([ADR 2026-12-05](brain/decisions/2026-12-05-machine-class-protocol.md), decision 3)

### 3.4 The cloud tiers

A tier is a pinned model id (`claude-opus-5-5`), never an alias. Claude Code runs headless
at a pinned version (2.1.318 for the monthly pass) with
`-p --output-format stream-json --permission-mode acceptEdits --allowedTools Bash
--disallowedTools WebFetch,WebSearch --strict-mcp-config`. Every model role Claude Code has
(main, small and fast, subagent) is pinned to the tier.
(`agentbench/agents.py:ClaudeCodeAgent`)

### 3.5 The middle column

The model is chosen by rule on the day a batch is cut: the top open-weight model on
Artificial Analysis's index, with ties broken by SWE-rebench. Its own vendor serves it
through an Anthropic-compatible endpoint, under the tiers' Claude Code version and flags.

### 3.6 Isolation

Every attempt runs in a fresh copy of the task's repository inside the operating system's
sandbox (`sandbox-exec` on macOS, bubblewrap on Linux), with its own home directory and the
user's secrets hidden. A local arm reaches only Ollama on loopback. A cloud arm reaches only
its vendor's hosts, through an egress proxy that refuses everything else and logs every
connection. (`agentbench/agents.py`, `agentbench/egress.py`)

## 4. Running

- **Budget.** Every attempt gets 90 minutes of wall clock, on every arm and class. Without a
  fixed budget, a model that reasons for hours could buy accuracy with time.
- **Attempts.** One attempt a side on each task decides the standing. Repeats measure noise
  and are reported apart.
- **What counts as an outcome.** A timeout and a reply past the output cap are the model's,
  so they are scored.
- **What isn't scored.** A crash (the agent died, or the harness failed: a refused login, a
  usage limit) and a degraded attempt (the machine was throttled or given back) didn't
  measure the model. They are kept under `attempts/degraded/` and retried. An account out of
  usage waits for its reset instead of spending retries.
- **Which model answered.** Every attempt records the models that answered. A cloud attempt
  answered by any model other than its tier's is not a measurement of that tier.
- **The run's record.** Each run writes a manifest: the machine, the operating system, the
  Ollama version and model digest, the harness commit and whether its tree was dirty, and
  the agent's version. (`agentbench/manifest.py`)

## 5. Grading

The task's tests are put back and the full suite runs. An attempt resolves the task when
every fail-to-pass target passes and every test in the baseline still passes. Tests whose
result changed between gate runs are left out of the baseline, so no attempt is graded on a
coin toss. (`agentbench/grade.py`)

## 6. The standing

For each tier on each row, the gap is the cloud's resolve rate minus local's, on the tasks
both ran, one attempt a side. Its 95% interval is Tango's score interval for paired
proportions (Fagerland, Lydersen and Laake, 2014), from `agentbench/stats.py:paired_difference`.
Against a margin of **10 percentage points**, fixed for the life of the map
(`audit/capability.py:MARGIN`), a row reads one of four standings:

| Standing | When |
| --- | --- |
| behind | the whole interval is above the margin |
| open | the interval straddles the margin |
| caught up | the whole interval is below the margin |
| ahead | the whole interval is below zero |

A row prints its standing pooled, per level, per repository and on the commit-date split.
A kind of work that isn't graded pass or fail fixes its margin in its own units before its
first run (word error rate points for speech to text, for example), and its interval is a
paired bootstrap on the per-item differences.
([caught up by capability](brain/decisions/2026-11-08-caught-up-by-capability.md))

## 7. Printing a crossing

A row is printed as caught up or ahead only when every condition holds:

1. The pooled standing is caught up or ahead.
2. The tasks on the commit-date split don't read behind on their own.
3. It is confirmed: after the next batch is added, the standing still holds on the pooled
   tasks, and the new batch alone doesn't read behind.
4. The tasks it rests on were run after the local configuration was frozen (section 3.2).
5. Every cloud attempt in it was answered by its tier's model alone.
6. It names its levels: a pooled crossing where a level reads behind is printed as a
   crossing on the levels that hold, so a crossing on easy work can't read as one on all
   of it.

The site's build refuses a crossing that doesn't meet them.

## 8. The price column

The break-even verdict answers a different question from the standing: whether moving work
to local pays at today's prices. It sits in its own column and never decides whether local
has caught up. Its defaults, which a reader is meant to change: 25% of cloud tasks can wait
for an overnight run, a failed local attempt costs 3 minutes at $50 an hour, an attempt draws
40 W at $0.30 per kWh, and a saving is material at the larger of $5 and 5% of the monthly
bill. With `--cloud-arm` on API billing, each task local solves is priced at what the cloud
arm spent on the same task. (`audit/verdict.py`)

## 9. Records

- **The ledger.** One line per counted attempt, in `experiments/agentbench/`: the repository,
  the commit and its date, the arm, the condition and repeat, whether it resolved, the
  seconds it took, whether it timed out and under what limit, failed model requests, the
  cost at list prices for a cloud attempt, the models that answered, the run, the machine,
  the model digest and the harness commit.
- **Claims.** Every number the README, the report and the site print is a claim in
  `experiments/claims.json`, recomputed from the ledger by `orch bench verify`, which CI
  runs.
- **Degraded attempts** are kept but never counted.

## 10. Where the rules came from

| Record | What it set |
| --- | --- |
| [2026-10-29 long-term study](brain/decisions/2026-10-29-long-term-study.md) | a long-term study, routing last, and five conditions before results are pooled across users |
| [2026-11-07 gold check and task factory](brain/decisions/2026-11-07-gold-check-and-task-factory.md) | the gold check, and the nightly mining |
| [2026-11-08 the map](brain/decisions/2026-11-08-the-map.md) | a dated map, rows as kinds of work, mechanical checks only, every cloud tier |
| [2026-11-08 caught up by capability](brain/decisions/2026-11-08-caught-up-by-capability.md) | the paired gap, the 10-point margin, the four standings, the commit-date split and the confirmation rule |
| [2026-12-05 machine class and protocol](brain/decisions/2026-12-05-machine-class-protocol.md) | machine classes, the 90-minute budget, frozen configurations, the middle column, levels, the models that answered, batches, this file |

## What enforces each rule

| Rule | Enforced by | Status |
| --- | --- | --- |
| The gates, the gold check and the baseline | `agentbench/mine.py` | built |
| Sealing | `mine.py:seal` and `leaks` | built |
| The sandbox and the egress proxy | `agentbench/agents.py`, `agentbench/egress.py` | built |
| Crashes and degraded attempts unscored | `agentbench/runner.py` | built |
| The paired interval, the margin and the standings | `agentbench/stats.py`, `audit/capability.py` | built |
| Claims recomputed from the ledger in CI | `orch bench verify` | built |
| The 90-minute budget | each run's `limit_s` | recorded on every line; the run accepts other limits |
| The models that answered, and the refusal | `agentbench/agents.py`, `orch bench verify` | pending (`feat/served-model`) |
| Every Claude Code model role pinned on the cloud arm | `ClaudeCodeAgent._env` | pending (`feat/served-model`) |
| Configurations registered and frozen | `experiments/configs/` | pending |
| Batches committed before their runs | `experiments/batches/` | pending |
| Levels, classes and the protocol version on each row | `audit/capability.py`, the ledger | pending |
| The site's build refuses an unqualified crossing | `site/scripts/verify.mjs` | pending: the 11-08 record called for it and it was never built |
| The middle column | `agentbench/agents.py` | pending |
