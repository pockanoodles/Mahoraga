# Where your data goes

Mahoraga works on your source code, so this page says, in plain language, what leaves
your machine, where it goes, and how to stop it. If something here stops being true, the
code is wrong, not this page.

The privacy policy on top of this page, written for visitors, is at
[kaitosoeno.com/mahoraga/privacy](https://kaitosoeno.com/mahoraga/privacy/). A change here
belongs there too (`site/content/privacy.ts`). The router and app, and where their data goes,
are in [pockanoodles/mahoraga-router](https://github.com/pockanoodles/mahoraga-router).

## At a glance

| Where | What | Why |
| --- | --- | --- |
| Nowhere (audit) | Nothing. Mining, runs, grading and the verdict all happen on your machine. | The audit exists to measure local agents on your code without sending it out. |
| Anthropic (the audit's cloud arm, off unless you pass `--allow-cloud`) | What Claude Code reads of the task's repository, the task prompt, and its tool output | A `claude:<model>` arm measures the cloud agent the local ones would replace, on the same tasks. |
| Ollama on `localhost:11434` | Task prompts and the repository context the agent reads | The local model answers the task. This stays on your machine unless you point `OLLAMA_BASE_URL` elsewhere. |
| Your repository's own git remote (only for a `queue add --follow --fetch` job) | A `git fetch`, which sends nothing of yours beyond the request | A followed repository is mined again as others push to it. |
| Ollama's registry | A request for a model name | `ollama pull` fetches the model. |
| GitHub (EvalPlus release) | A request for the HumanEval+ file | Only when you run `experiments/build_humaneval_bank.py fetch` to rebuild the benchmark bank. |
| This project's servers | Nothing | There are none. |

## The audit (`mahoraga audit …`)

The audit measures local coding agents on your own repository. With local arms, which
are the default, it sends nothing anywhere. Only the cloud arm, which you turn on for a
run, sends anything out (below).

- **Your repository is only read.** Mining copies commits into a separate work area
  (`~/.mahoraga-v2/agentbench/`) and every attempt happens in its own copy, so your
  checkout is never written to. The one exception is a `--follow --fetch` job, which runs
  `git fetch` in your repository to pick up new commits and leaves the checkout alone.
- **Agents run in an operating-system sandbox.** On macOS it is `sandbox-exec`, and on
  Linux it is bubblewrap (`apt install bubblewrap`). The agent can write only to its own
  copy, its own home folder and a temporary folder. It can open network connections only
  to the local ports Mahoraga gives it, which are Ollama's for a local arm and the
  cloud arm's proxy for the cloud arm. A request anywhere else is refused by the
  operating system. On Linux the agent gets its own private network with no route out,
  its own `/tmp` and its own `/run`, so it can't reach other programs' sockets either.
- **A local arm's attempts to leave are recorded, and none get through.** A local agent
  also gets a proxy (`agentbench/egress.py`) that allows no host. Anything that follows
  the standard `HTTPS_PROXY` setting asks it first, and it refuses each request and
  records which host was asked for, in the attempt's log and as its `egress_refused`
  count. For example, aider asks GitHub for litellm's price list each time it starts. A
  program that ignores the setting is refused by the sandbox as before, but its
  destination isn't named.
- **Agents can't read your credentials.** The folders under your home that hold keys and
  logins (`.ssh`, `.config`, `.claude`, `.codex`, `.aws` and the like) are hidden from
  every agent.
- **The tests that grade an attempt run sandboxed too.** The code they run may be what
  the agent wrote, so the grader uses the same sandbox with no network at all, not even
  localhost. The tests can write only to the attempt's copy and a home folder made fresh
  for each run and deleted after it. They inherit none of your environment variables
  besides `PATH` and the locale, so an API key in your shell never reaches them. Mining
  runs your repository's own tests the same way, so a task is gated exactly as it's
  graded. Mahoraga's own git commands never run what an agent wrote into its copy's `.git`
  (a hook, a config entry), because that folder is replaced by a clean one first. This
  doesn't stop the tests reading system files anyone can read, and it
  doesn't defend against an escape from the kernel or the sandbox itself (`sandbox-exec`
  is deprecated by Apple, though it still works). Where no sandbox can apply (no
  `sandbox-exec` or `bwrap`, or Mahoraga itself running inside another sandbox) the
  tests run without one, and the environment allowlist and fresh home are all that's left.
- **Without a sandbox, nothing runs unless you force it.** On a Linux machine without
  bubblewrap the isolation check fails, so `tonight` queues nothing, a queued job fails,
  and `run` stops unless you pass `--force`. A forced local agent still gets its own home
  folder, and Mahoraga starts it with its update checks and analytics turned off (for
  aider, `--no-check-update --no-analytics`), but nothing stops it opening a connection.
  The cloud arm refuses to start even then.
- **The model runs on your machine.** Ollama answers at `http://127.0.0.1:11434` unless
  you point `OLLAMA_BASE_URL` somewhere else. If you do, task prompts and the code the agent
  reads go to that machine, and each run's manifest records where (`inference`). A tunnel
  hides that behind a loopback address, so name the machine in
  `MAHORAGA_INFERENCE_MACHINE`; a verdict then reports the two machines together and never
  pools them with a run that kept the model at home.
- **Results stay local.** Tasks, attempts, run manifests and verdicts are files under
  `~/.mahoraga-v2/`, and nothing uploads them.

### The cloud arm (`claude:<model>`)

The study compares local agents with the cloud agent they would replace, on the same
tasks, so the audit can run Claude Code as an arm. This is the one part of the audit that
sends your code out.

- **It only runs when you ask, each time.** `mahoraga audit run --arm
  claude:claude-sonnet-5-5 --allow-cloud` starts it. Without `--allow-cloud` the run
  stops before anything is sent, and the queue refuses cloud arms altogether, so nothing
  unattended ever sends code.
- **What leaves.** Claude Code reads files in the task's copy of your repository and runs
  commands there, the same way it would on your own checkout. Everything it reads, the
  task prompt (the commit's message and the names of its test files), and the output of
  the commands it runs go to Anthropic's API. It can't read the original repository or
  the bench's other files, because the sandbox hides them.
- **It sees less than a local arm.** Your whole home folder is hidden from it, apart from
  its own copy of the task, its own empty home, and the programs it runs (the `claude`
  command and the Python that runs the task's tests). It gets only the environment
  variables it needs (`PATH`, locale, `TERM`, `TZ`, your user name, `SHELL`, `TMPDIR`), so a
  token exported in your shell doesn't reach it. On macOS it can connect to the proxy's
  port and no other local port.
- **Where it goes, and the record of it.** The agent's only way out is a proxy Mahoraga
  runs for the attempt (`agentbench/egress.py`). The proxy opens connections to
  `api.anthropic.com` on port 443 and refuses everything else. Every connection it is
  asked for, allowed or refused, is written at the end of the attempt's log with the
  number of bytes each way. The traffic is encrypted, so the log says where and how much,
  not what. Web fetch and web search are turned off, and Claude Code's telemetry, error
  reporting and update checks are switched off.
- **Whose account.** It runs on the login whose token you save with `claude setup-token`
  at `~/.config/mahoraga/claude-token`, or wherever `MAHORAGA_CLAUDE_TOKEN_FILE` points.
  Each attempt starts with an empty home folder, so none of your own Claude Code settings,
  instructions, skills, hooks or memory go with it. An `ANTHROPIC_API_KEY` in your
  environment is not passed on, so the run can't bill your API account by accident.
- **What it costs.** Each attempt records what Claude Code reports it would cost at API
  prices, whether your login is a subscription or not.
- Once the code reaches Anthropic, the terms in "When the cloud arm is Anthropic" below
  apply.

## Downloads

- **Models** come from Ollama's registry when you run `ollama pull`.
- **The benchmark bank** is built from the public EvalPlus release on GitHub when you run
  `experiments/build_humaneval_bank.py fetch`. The committed bank needs no download.

## Local files

The audit's benches, queue and logs live under `~/.mahoraga-v2/`. All of it stays on disk
until you delete it.

## When the cloud arm is Anthropic

The audit's cloud arm sends what Claude Code reads of the task's repository. Once it
reaches Anthropic, how long it is kept and
whether it is used for training are set by Anthropic's terms and your account settings,
not by Mahoraga, and this project can't promise anything about them. Read
[Anthropic's privacy policy](https://www.anthropic.com/legal/privacy) before you send
anything you wouldn't send to Anthropic directly. The audit uses Anthropic only through
its cloud arm, and only when you pass `--allow-cloud`.

## What is never collected

Mahoraga has no telemetry, no analytics and no crash reporting, and it makes no request to
any server run by this project.
