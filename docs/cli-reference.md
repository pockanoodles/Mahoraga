# CLI reference

The Python install exposes the `mahoraga` command:

```bash
python -m pip install -e .
mahoraga --help
```

This page maps the command tree and its runtime prerequisites. Use
`mahoraga <group> <command> --help` for the complete option list and defaults. The
router and app, with their `orch` command, live in
[pockanoodles/mahoraga-router](https://github.com/pockanoodles/mahoraga-router).

## Command tree

```text
mahoraga
├── version
├── demo                 (prints a recorded run's report: 18 commits, two local models)
├── verify
├── bench
│   └── verify
└── audit                (also agentbench, its name before the product)
    ├── tonight
    ├── mine
    ├── preflight
    ├── doctor
    ├── run
    ├── queue {add, ls, cancel, retry}
    ├── worker
    ├── service {install, uninstall, start, stop, status}
    ├── report
    ├── export
    ├── verdict
    └── reseal
```

## Claim verification

`mahoraga bench verify` recomputes every published benchmark figure from the
committed per-case artifact it was derived from, and requires it to round to
exactly the value declared in `experiments/claims.json`. It needs no models,
network, API key, or GPU, exits nonzero on any mismatch, and runs in CI — so a
headline number in the README cannot drift from its data. `--json` emits the
per-metric results. See [Results](RESULTS.md).

## The audit

`mahoraga audit` (also `mahoraga agentbench`, its name before the product) measures which
coding agent and model can fix bugs in a given repository, using that repository's own
history. The repository must be a git repository with a pytest suite, and its tests run
under its own `.venv/bin/python` when there is one (pass `--python` otherwise, since
Mahoraga's own interpreter has no pytest). Mahoraga only reads the repository, apart from
the `git fetch` a `--follow --fetch` job runs in it, and all state lives under
`~/.mahoraga-v2/agentbench/`, which `MAHORAGA_HOME` or `MAHORAGA_AGENTBENCH_ROOT` moves.

```bash
mahoraga audit tonight [REPO] [--arm aider:qwen3.5:latest@ctx=131072] [--window 21:00-08:00]
    [--tasks-per-month N] [--plan claude-max-5x | --api-spend USD] [--timeout SECS]
mahoraga audit mine [REPO] [--limit 25] [--max-lines 250] [--rev HEAD] [--commit SHA ...]
    [--python PATH] [--pytest-arg ARG ...] [--gate-runs K]
mahoraga audit preflight [REPO] --arm aider:qwen3.5:latest [--arm ...]
mahoraga audit doctor [REPO] [--arm aider:qwen3.5:latest] [--cond feedback|blind|both] [--repeats K]
mahoraga audit run [REPO] --arm aider:qwen3.5:latest [--arm ...]
    [--cond blind|feedback|both] [--repeats K] [--task SHA ...] [--timeout SECS]
    [--until HH:MM] [--wait-idle MIN] [--wait-quiet] [--memory-floor PCT]
    [--min-speed 0.5] [--no-guard] [--force] [--allow-cloud]
mahoraga audit queue add [REPO] [--arm ...] [--window HH:MM-HH:MM] [--wait-quiet]
    [--follow [--fetch] [--gate-runs K]]
mahoraga audit queue ls | cancel JOB | retry JOB
mahoraga audit worker [--once] [--poll 5] [--memory-floor PCT]
mahoraga audit service install | uninstall | start | stop | status
mahoraga audit report [REPO] [--since YYYY-MM-DD] [--json]
mahoraga audit export REPO [REPO ...] --out FILE.jsonl [--arm ...] [--cond ...]
mahoraga audit verdict REPO [REPO ...] --arm aider:qwen3.5:latest [--cloud-arm claude:MODEL]
    [--tasks-per-month N] [--api-spend USD | --plan claude-pro|claude-max-5x|...
    [--plan-price USD] [--usage-of-cap 1.0]] [--cond feedback] [--deferrable 0.25]
    [--hourly 50] [--triage-min 3] [--watts 40] [--kwh 0.30] [--json]
mahoraga audit reseal [REPO]
```

- **tonight** goes from a repository to an answer by morning. It mines up to `--limit`
  tasks if the repository has none, checks the agent, Ollama and the model, sizes the
  attempt time limit to this machine's measured speed, queues the run for the window,
  and starts the worker. It asks once for your monthly task count and how you pay, and
  saves them in `usage.json` beside the benches. When the job ends, `morning.txt` in the
  bench directory holds the report and, once your usage is saved, the verdict, and on
  macOS a notification gives the call.
- **mine** takes commits that changed both source and a test module. The task is the
  parent plus the commit's test changes. Gate A keeps a commit only if its tests pass at
  the commit, and gate B only if at least one of them fails at the base. The gold check
  then applies the commit's real fix to the sealed task clone, grades it the way an
  attempt is graded, and requires its tests to give the results they gave at the commit.
  The pass-to-pass baseline is the set of tests that pass at the base and also with the
  fix, so a test the fix itself breaks is recorded in `gold_fails` and never held against
  an attempt. `--gate-runs K` runs gate B and the gold check K times (gate A runs once). A
  target whose result changes with the fix applied drops the task, a test whose result
  changes between runs is left out of the pass-to-pass baseline, and both are recorded in
  `flaky`. Every dropped commit is printed with its reason.
- **run** resets each task, lets the agent edit, restores the test files, and grades. An
  attempt is resolved when the commit's tests pass and no pass-to-pass test regressed.
  `feedback` also passes the task's test command to the agent. It is resumable, and
  `--repeats` above 1 records separate attempts per cell. On a machine someone else
  uses, `--memory-floor` keeps that percent of memory free for its owner, waiting for it
  and stopping an attempt that eats into it.
- **doctor** runs preflight's machine checks, then checks the bench (tasks mined, test
  interpreter present, task clones in place, disk space), then estimates the attempts
  left, the nights they'll take, and the interval they'll buy. It uses this bench's own
  median attempt time once there is one.
- **queue** holds runs that wait for their window and start on their own. Each job pins
  its models' digests when it is added, waits for its window (and, with `--wait-quiet`,
  for an Ollama nobody else is using), and always says why it waits or why it ended in
  `queue ls`. A `--follow` job never finishes, since it mines the repository's new commits
  each window (`--fetch` runs `git fetch` in the repository first and mines the upstream
  branch, leaving your checkout alone) and runs them, so each new model meets work
  that postdates it. A `--follow` job with no `--arm` only mines, which suits a machine
  that runs no models. The queue refuses cloud arms, so nothing unattended sends code out.
- **worker** runs queued jobs as their windows open, and **service** keeps it running in
  the background as a launchd job on macOS or a systemd user unit on Linux, restarted if
  it dies. `service status` shows whether it runs, its last log lines and the queue.
- **report** prints resolve rates, multi-file resolve rates, regressions, failure modes
  (`no-edit`, `wrong-file`, `broke-other`, `partial+broke`, `partial`, `wrong-fix`),
  stability across repeats, and a per-task matrix. Rates are weighted by task, with 95%
  Wilson intervals over *tasks*, because repeats of one task aren't independent, so only
  more tasks narrow an interval. A precision line says how many tasks and nights ±10%
  would take. `--since` counts only the tasks committed on or after a date, such as a
  model's release, which is work the model can't have trained on.
- **export** writes the counted attempts one line each, which is what `mahoraga bench
  verify` recomputes the published rates and verdicts from.
- **verdict** pools one arm's evidence across repos and answers *stay*, *split* or
  *switch* for your billing. On API billing it weighs cloud cost per task against
  electricity and your time to triage a failed local attempt. On a subscription the only
  gains are a lower tier or headroom under a cap you hit. The call is made at both ends
  of the interval, so it is marked not yet decided when the interval spans the
  threshold. Every unmeasured input is printed with it. Prices come from the dated,
  sourced `mahoraga/audit/pricing.json`, and a plan whose price wasn't read
  from the vendor's page is refused unless you pass `--plan-price`. Without billing flags
  it uses what `tonight` saved in `usage.json`. With `--cloud-arm` on API billing, each
  task local resolves is priced at what that cloud arm spent on the same task, and on a
  subscription the cloud's row is printed without changing the call. The verdict refuses
  a cloud arm unless it ran every task the local arm ran, under the same `--cond`, with a
  recorded cost for each attempt. It also refuses when the local arm's attempts come from
  two machines (the cloud arm's may come from another).
- **reseal** takes the answer out of task clones mined before 2026-10-13 and keeps their
  attempts.
- Every **run** writes a manifest (`runs/<run_id>.json`) recording model digests, Ollama
  and agent versions, the harness commit, hashes of the tasks and prompts, the machine
  and its power state. Every attempt records the `run_id` it came from and the grading
  tier that decided it.

**The guard** (on by default for `run`) keeps results from measuring the
machine instead of the agent. A throttled local model is slow enough to time
out the agent's calls, and those failures look exactly like model failures.

- **preflight** checks the charger (AC, at least 60W), the agent binary,
  Ollama, that each model is pulled, and each model's current generation speed.
  `run` refuses to start if a check fails, unless `--force` is given.
- **Before each attempt**, the run waits while the machine is on battery, while
  it generates under `--min-speed` (default half) of its reference speed, or,
  with `--wait-idle`, while someone is using it.
- **After each attempt**, it is marked *degraded* if AC was lost or speed fell
  under the bar. Degraded attempts go to `attempts/degraded/`: they're kept
  for audit, excluded from every rate, counted in `report`, and the cell is
  retried up to twice.
- **Speed** comes from a fixed 128-token generation, timed by Ollama's eval
  counters. The reference is the best reading for that model digest taken
  while the machine had been idle 5+ minutes on AC. Until one exists, speed is
  recorded but not judged.

`run` holds off sleep with `caffeinate` for its lifetime; closing the lid
still sleeps the machine. `--until 07:30` starts no attempt after 07:30.

Arms are `<agent>:<model>[@ctx=N]`, e.g. `aider:qwen3.5:latest@ctx=131072` or
`opencode:qwen3.5:latest`. The context defaults to 32,768 tokens. Both local agents get
the same prompt and the same generation budget (8,192 tokens per call), so a difference
between two arms on the same model is the agent's.

- **aider** edits with search/replace blocks over a repo map. `feedback` uses
  its `--auto-test`.
- **opencode** is a tool loop (read, grep, edit, bash). Ollama's
  OpenAI-compatible endpoint ignores per-request options, so the model is
  served as a derived tag (`agentbench/<model>:<tag>-num_ctx…-num_predict…`)
  that shares the base weights. Only the ollama provider is enabled and web
  fetch is denied. `feedback` names the test command in the prompt, and the
  agent runs it itself.
- **claude** is the cloud arm (`claude:claude-opus-5-5`). It runs Claude Code headless
  with its own file tools and Bash and with its web tools off, in an empty home each
  attempt, and it runs only when `run` gets `--allow-cloud`. Its one way out is a proxy
  that allows api.anthropic.com alone and logs every connection, and each attempt
  records the CLI's own cost at API list prices. It reads the task's copy of your
  repository and sends what it reads to Anthropic, as [`DATAFLOW.md`](../DATAFLOW.md)
  describes. It signs in with a Claude Code token read from
  `~/.config/mahoraga/claude-token`, or from the file `MAHORAGA_CLAUDE_TOKEN_FILE` names.

**Containment** is enforced by the operating system, not requested of the agent. Each
agent runs with its own HOME under the bench root, so it never sees your config or
provider credentials, and the folders under your home that hold keys and logins are
hidden from it. On macOS it runs under `sandbox-exec`, and on Linux under bubblewrap
when `bwrap` is installed. Either way the agent and its children can write only inside
the task's checkout, that HOME and a temp area, and nothing they run can reach past this
machine. On Linux a local agent gets its own network namespace with no route out, its
own `/tmp` and its own `/run`, and reaches only Ollama through a relay. On macOS a local
agent can reach any port on localhost, which includes Ollama, and nothing off the
machine. The cloud arm reaches only its proxy on either system. Your repository is
read-only to the agent.

**Grading** runs under the same sandbox, with no network at all. The tests may run
code the agent wrote, so they get an allowlisted environment (`PATH`, the locale, and a
`HOME` and `TMPDIR` made fresh for each run and deleted after it) and can write only to
the task's checkout and that HOME. The source repository and the bench root are hidden
from them as from the agent. Mining's gate runs the same way, so a task is gated exactly
as it is graded. Each attempt starts from a checkout reset to the task base with every
untracked and ignored file removed. Before the harness itself runs git in a checkout, its
`.git` is replaced by a clean copy holding only the task base and its history, so no
config, hook, branch or stash an agent wrote there runs or reaches the next attempt. Where no sandbox can apply, including when Mahoraga
itself runs inside another sandbox, the tests run bare under the environment allowlist
alone. Reads of world-readable system files and kernel-level escapes are outside what
this covers.

Without a sandbox the isolation checks fail. `tonight` then queues nothing, a queued job
fails, and `run` stops unless you pass `--force`, which leaves local arms only their own
HOME. The cloud arm refuses to start even then.

Local arms use local Ollama models only. Ollama `-cloud` models are refused, since they
would send code off the machine outside the audited egress client.
