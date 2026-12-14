# The Mahoraga protocol, version 1

This file holds every rule a row on the map is measured under. Each rule names the decision
behind it, and the table at the end says which code enforces it, or that the guard is still
pending. Version 1 comes from
[ADR 2026-12-05](brain/decisions/2026-12-05-machine-class-protocol.md), which gathers the
rules of the records before it (section 10).

A rule in sections 1 to 7 changes only through a new ADR and a new version. Every row and
every ledger line names the version it was measured under, so an old row keeps its meaning
when the rules move. Section 8's defaults belong to the reader, and changing them doesn't
change the version.

## 1. What a row measures

A row is one kind of work on one machine class. It asks whether local has caught up with
each cloud tier on the same tasks, on that class of machine.

- **Machine.** A cell is one machine, named with its chip, its memory and the memory the
  model could use. The experiment has a time budget, so compute and memory bandwidth decide
  results as much as memory size does.
- **Machine class.** Cells are grouped by the memory a model can use (16 GB, 32 GB and 64 GB
  for now), counting unified memory or the accelerator's own memory. A model served from
  another machine is never local. Offloading layers to the CPU is allowed only when the run
  records it. The class groups cells for reading; it doesn't make two machines
  interchangeable.
- **Local.** The configuration nominated for the class before the tasks it is judged on
  (section 3).
- **Cloud.** Each Claude tier as shipped, today Opus 5.5, Sonnet 5.5 and Haiku 5.5, under
  Claude Code at a pinned version.
- **Middle column.** The best open-weight model at full size, served by its own vendor,
  under the same Claude Code. Each row then holds three systems on the same tasks: a tier,
  open weights at full size, and the best that fits a machine. These are comparisons
  between whole systems. Pinning a gap on the weights, the hardware or the harness takes a
  controlled comparison that changes one thing, such as one model at full size and
  quantized, or one model under two agents.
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
out of the baseline. (`backend/orchestrator/agentbench/mine.py`)

### 2.2 Task identity

A commit doesn't fully identify a task. Its tree, its targets, its baseline, its prompt and
its test environment do. Each version of a task carries a fingerprint over all five, every
attempt names the fingerprint it ran against, and rebuilding a task makes a new version
without deleting the old one's attempts.

### 2.3 Sealing

The task's repository holds the task's tree and the history before the commit, with no
remote, no shared objects and no reflog of the old head. `leaks()` checks that the commit is
unreadable before any attempt. (`mine.py:seal`, `mine.py:leaks`)

The history stays, as a developer's would. A commit that undoes an earlier one can be solved
by reading that earlier commit, so mining flags a task whose fix reverses a change already
in its history. A crossing has to hold with those tasks left out.

### 2.4 Batches

Tasks enter the map in batches cut by rule, never chosen.

- **Batch 1** is the published 47 from attrs and more-itertools.
- **Batch 2** is every mined task not yet run whose commit is after June 2026: 127 tasks
  on 2026-12-05.
- **Every later batch** is cut on the first day of a month and holds every task mined since
  the previous cut.

A batch's list of task versions is committed to the repository before any attempt on it
runs, and no arm runs a task outside a committed batch.

### 2.5 Levels

Every task has a level, fixed by the size of the commit's source change (`gold_lines`):
**small** is 20 changed lines or fewer, **medium** is 21 to 80, and **large** is 81 to 250.

### 2.6 The commit-date split

Tasks whose author date and committer date both fall after a model's stated training cutoff
are that model's post-cutoff tasks. Each compared model's cutoff is recorded where its maker
states one, the local model's included. Both dates are used because a rebased or
cherry-picked commit can carry a committer date later than the day its code became public.
The split is a proxy: it makes training on the answer unlikely, not impossible. A small
model that remembers a popular library is the likeliest false crossing, which is why a
crossing needs this slice to hold on its own.

## 3. Arms

### 3.1 Configurations

A configuration is everything that decides an attempt besides the task: the agent and its
version, the model file's digest, the quantization, the engine (llama.cpp or MLX), the
context, the output cap and the flags. It is registered in the repository with the date it
was frozen and an id derived from its contents. The id is part of every attempt's identity
(its storage, the runner's resume check, the ledger and every claim), and before a run
starts, the runner checks that the installed agent and the model file match it.

### 3.2 Nomination and freezing

Before a batch is run, each class has one nominated configuration, chosen on tasks already
run and frozen before the cut. The class's standing on that batch is the nominee's, and the
nominee stays fixed through the batch that confirms it. Other configurations may run the
same batch and are published as exploratory, but a crossing is never read off whichever one
did best on the tasks it is judged on.

A crossing counts only on tasks that no arm had run when the nominee was frozen.

### 3.3 The cloud tiers

A tier is a pinned model id (`claude-opus-5-5`), never an alias. Claude Code runs headless
at a pinned version (2.1.318 for the monthly pass) with
`-p --output-format stream-json --permission-mode acceptEdits --allowedTools Bash
--disallowedTools WebFetch,WebSearch --strict-mcp-config`. Every model role Claude Code has
(main, small and fast, subagent) is pinned to the tier.
(`agentbench/agents.py:ClaudeCodeAgent`)

### 3.4 The middle column

The model is chosen by rule on the day a batch is cut: the top open-weight model on
Artificial Analysis's index that its own vendor serves through an Anthropic-compatible
endpoint, with ties broken by SWE-rebench. Open weight means the weights can be downloaded
that day: the index lists some models as open before their weights are out, and those are
passed over. A model with no such endpoint is passed over for the next one. Every model
passed over, and the version of the index used, is recorded. It runs under the tiers'
Claude Code version and flags.

### 3.5 Isolation

Every attempt starts from a fresh copy of the task's repository and its own fresh home
directory, inside the operating system's sandbox (`sandbox-exec` on macOS, bubblewrap on
Linux), with an allowlisted environment and the user's secrets hidden. A local arm reaches
only Ollama on loopback. A cloud arm reaches only its vendor's hosts, through an egress proxy
that refuses everything else and logs every connection. Grading runs the agent's code, so it
runs in a sandbox too, with a clean environment and no access to the source repository.

## 4. Running

- **Budget.** Every attempt gets 90 minutes of wall clock, on every arm and class. Without a
  fixed budget, a model that reasons for hours could buy accuracy with time.
- **The primary attempt.** Repeat 0 of a configuration on a task version decides the
  standing. Repeats measure noise and are read through their own claims.
- **Outcomes.** A timeout, a reply past the output cap, and a reply the agent can't act on
  are the configuration's, so they are scored. A configuration whose model and agent don't
  understand each other is a worse configuration.
- **What isn't scored.** A failure of the infrastructure, identified apart from the
  attempt's output: a refused login, a usage limit, an agent that died before any model
  call, a machine that was throttled or given back. Such attempts are kept under
  `attempts/degraded/` and retried. An account out of usage waits for its reset instead of
  spending retries.
- **Which model answered.** Every attempt records the models that answered. A cloud attempt
  answered by any model other than its tier's is not a measurement of that tier.
- **The run's record.** Each run writes a manifest: the machine, the operating system, the
  Ollama version and model digest, the harness commit and whether its tree was dirty, and
  the agent's version. (`agentbench/manifest.py`)

## 5. Grading

The task's tests are put back and the full suite runs on the attempt's working tree,
commits included. An attempt resolves the task when every fail-to-pass target passes and
every test in the baseline still passes. Tests whose result changed between gate runs are
left out of the baseline, so no attempt is graded on a coin toss. (`agentbench/grade.py`)

## 6. The standing

For each tier on each row, the gap is the cloud's resolve rate minus local's, on the tasks
both ran, one primary attempt a side. Its 95% interval is Tango's score interval for paired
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
"Open" means the evidence hasn't settled the question either way. A kind of work that isn't
graded pass or fail fixes its margin in its own units before its first run (word error rate
points for speech to text, for example), and its interval is a paired bootstrap on the
per-item differences. ([caught up by capability](brain/decisions/2026-11-08-caught-up-by-capability.md))

## 7. Printing a crossing

A row is printed as caught up or ahead only when every condition holds:

1. **Pooled.** The standing on all the row's tasks is caught up or ahead.
2. **Confirmed.** The next batch, run after the standing was first reached, reads caught up
   or ahead on its own. A small or one-sided batch can't confirm, since it can't narrow its
   own interval below the margin.
3. **After the cutoff.** The tasks after every compared model's cutoff read caught up or
   ahead on their own.
4. **Unseen.** Every task it rests on was unrun by any arm when the nominee was frozen.
5. **Complete.** Every arm has a scored primary attempt on every task it rests on, so tasks
   one side crashed on can't drop out of the comparison.
6. **The right model.** Every cloud attempt in it was answered by its tier's model alone.
7. **Not from history.** It holds with the tasks flagged as reverting an earlier commit
   left out.
8. **Its levels.** It is printed for each level that reads caught up or ahead on its own,
   and only those, so a crossing on small fixes can't read as one on all of coding.

One check in `backend/orchestrator/audit/` decides whether a standing may be printed as a
crossing, with "unconfirmed" as its own state apart from the number. `orch bench verify`
and the site's export both call it, and the site builds only from verified output.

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
  the commit and its dates, the task version, the configuration, the arm, the condition and
  repeat, whether it resolved, the seconds it took, whether it timed out and under what
  limit, failed model requests, the cost at list prices for a cloud attempt, the models that
  answered, the run, the machine, the model digest, the harness commit and the protocol
  version.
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
| [2026-11-08 caught up by capability](brain/decisions/2026-11-08-caught-up-by-capability.md) | the paired gap, the 10-point margin and the four standings |
| [2026-12-05 machine class and protocol](brain/decisions/2026-12-05-machine-class-protocol.md) | machines and classes, the 90-minute budget, nominated configurations, the middle column, levels, task versions, isolation, the models that answered, batches, the stricter crossing conditions, this file |

## What enforces each rule

Version 1 describes the rules the map runs under from batch 2 on. Where the code doesn't
enforce a rule yet, the table says so, and no crossing can be printed until every guard in
section 7's path is built.

| Rule | Enforced by | Status |
| --- | --- | --- |
| The gates, the gold check and the baseline | `agentbench/mine.py` | built |
| Sealing | `mine.py:seal` and `leaks` | built |
| The paired interval, the margin and the standings | `agentbench/stats.py`, `audit/capability.py` | built |
| Claims recomputed from the ledger in CI | `orch bench verify` | built |
| Infrastructure failures unscored | `agentbench/runner.py` | built, but a reply the agent can't act on is still retried when nothing was edited; version 1 scores it |
| The 90-minute budget | each run's `limit_s` | recorded on every line; the runner still accepts other limits |
| A fresh copy and home per attempt | `agentbench/runner.py`, `agentbench/agents.py` | partly: each attempt starts from the clone's pristine `.git`, reset and cleaned, and the cloud arm and grading get a fresh home, but the clone itself is reused, and aider's and opencode's homes persist |
| An allowlisted environment and loopback limits for every arm | `agentbench/agents.py` | pending: aider and opencode inherit the environment and, on macOS, any loopback port |
| Grading in a sandbox | `agentbench/proc.py` | built: the tests that grade an attempt and the gates that mine a task run under the agent's confinement; a task gated under older rules is re-checked before it is graded again, and its old attempts are kept apart |
| Task versions, kept on rebuild | `agentbench/mine.py` | pending: rebuilding a task deletes its attempts |
| Revert tasks flagged | `agentbench/mine.py` | pending |
| Configurations registered, in every attempt's identity, checked before a run | `experiments/configs/`, `agentbench/runner.py` | pending |
| Batches committed first, and no run outside one | `experiments/batches/`, `agentbench/worker.py` | pending: the worker can mine and run at once |
| The primary attempt (repeat 0) in claims | `audit/claims.py` | pending: claims refuse a task with more than one attempt |
| The models that answered, and the refusal | `agentbench/agents.py`, `orch bench verify` | built |
| Every Claude Code model role pinned on the cloud arm | `ClaudeCodeAgent._env` | built |
| Levels, machines and the protocol version on each row | `audit/capability.py`, the ledger | pending |
| The crossing check, shared by verify and the site | `audit/` | pending: the 11-08 record called for a guard that was never built |
| The middle column | `agentbench/agents.py` | pending |

On 2026-12-05, 96 of the 407 clones on the OptiPlex held something an earlier attempt or
the miner had left. Most were clones of commits that mining had dropped, which no attempt
runs in. Some task clones kept a dangling commit from an earlier attempt's `git stash`: in
more-itertools `842a2b1`, Opus's stash from 11-05 sat in the clone Sonnet and Haiku used on
11-08. No clone holds a stash entry or an extra branch, so `git log --all` reached only the
task's own history, and none of the 141 published cloud transcripts ran a command that
reaches unreachable objects (`fsck`, `reflog`, `cat-file` on a foreign id). The published
cloud rows stand. The local arms' clones on the laptop and the Studio weren't read this way;
aider runs with `--no-auto-commits`, so it leaves no commits behind. The fresh copy per
attempt closes the route.
