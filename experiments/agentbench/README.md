# Audit attempts behind the October report

One line per counted attempt, so the report's rates and verdicts can be
recomputed without the benches they came from. `orch bench verify` does that
for every claim in `experiments/claims.json` of kind `agentbench`, and CI runs it.

| File | Machine | What |
| --- | --- | --- |
| `studio-2026-10.jsonl` | Mac Studio M5 Max, 64 GB | qwen3.5 and qwen3.6 under aider, blind, on Mahoraga, more-itertools, click and attrs (2026-10-05 to 2026-10-07), and qwen3.5 at a 131k context on the three outside repositories (2026-10-13 to 2026-10-14) |
| `laptop-2026-09.jsonl` | 16 GB MacBook Pro | qwen3.5 and granite 4.1 under aider on Mahoraga (the probe in `../agent_edit/`), and qwen3.5 on the ops repository |
| `laptop-2026-10.jsonl` | 16 GB MacBook Pro (M4, Mac16,1) | qwen3.5 at 131k under aider, blind, on more-itertools and attrs, before the request-timeout fix: the 20-minute night of 2026-10-14 and the 90-minute nights of 2026-10-17, 2026-10-19 and 2026-10-28. Kept as the record of what section 6 describes, not as a result |
| `laptop-2026-10-131k.jsonl` | 16 GB MacBook Pro (M4, Mac16,1) | the clean 131k run: qwen3.5 under aider, blind, 90-minute limit, on the 47 more-itertools and attrs tasks (2026-10-28 to 2026-11-01) |
| `optiplex-2026-11-cloud.jsonl` | Dell OptiPlex 7070, 16 GB | the cloud arm: Claude Code on claude-opus-5-5, blind, 90-minute limit, on the same 47 tasks (2026-11-05). Each line adds `cost_usd`, the CLI's cost at API list prices |
| `optiplex-2026-11-tiers.jsonl` | Dell OptiPlex 7070, 16 GB | the two cheaper cloud tiers, claude-sonnet-5-5 and claude-haiku-5-5, with the Opus run's agent, flags and limit, on the same 47 tasks (2026-11-08) |
| `studio-2026-11-claude-local.jsonl` | Mac Studio M5 Max, 64 GB | the same agent as the cloud: Claude Code 2.1.318 driving qwen3.5 (the laptop's model file) at 131k through Ollama, blind, 90-minute limit, on the same 47 tasks (2026-11-07 to 2026-11-08). 16 cells ran on #100's output cap, including every cell the old 8192 cap had crashed |

`specimen-2026-10.json` is not a ledger. It keeps one attempt whole for the landing page:
the first task of the laptop's clean 131k run (more-itertools `f89d7a3`, picked by its
position in the bench, not by its outcome), with the commit's own fix, the agent's diff,
the grader's counts and the run it came from. `scripts/specimen.py` writes it from the
bench, and `scripts/export_site.py` refuses it if its outcome and its counts disagree.

Each line names the repo, the task's commit and its commit date, the arm,
the condition and repeat, whether the attempt resolved the task, how long it
took, the run it came from, and the machine and model digest that run recorded.

The Studio file is `mahoraga audit export` over those four benches. The
laptop's attempts predate run manifests, so their machine reads `unrecorded`.
Its Mahoraga lines are the probe's own results in `../agent_edit/results/`,
one line per result file with the commit date taken from git, and its ops
lines are `mahoraga audit export` over the ops bench.

`laptop-2026-10.jsonl` is `export.write` over four benches in one file: the
default bench root's attrs and more-itertools benches (the 20-minute night)
and the same two in the long-limit root (the 90-minute nights). Each line also
says whether the attempt ran out of time, the limit its run gave it, and how
many model requests failed, counted from the aider log for attempts recorded
before that count was kept. Its model digest (`6488c96fa5fa`) differs from the
Studio's (`6bac66862d57`) because each is the digest of a machine's own Ollama
manifest. Both manifests point at the same model file, sha256 `dec52a44…`.

A Claude Code line also carries `models`, every model id that answered the attempt, read
from the CLI's own events (each reply's `model` and the result's `modelUsage`). `orch bench
verify` fails a claim whose cloud lines name any model besides the arm's, since such an
attempt measured another model. The two OptiPlex files gained the field on 2026-12-05, read
from the 141 attempts' transcripts on the OptiPlex: each was answered by its arm's model
alone. Lines from agents that don't say (aider, opencode) have no field.

Degraded attempts (a throttled machine, a crashed agent, a cloud attempt another model
answered) didn't measure the agent and are not in these files, as they are in no published
count.
