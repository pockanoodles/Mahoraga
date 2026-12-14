# Mahoraga documentation

These guides describe the behavior of the current `main` branch.

## The study

Mahoraga is a long-term study of where local AI has caught up with cloud AI, measured on real
commits with each repository's own tests and dated because the line is expected to move.

- [The map](../README.md#the-map-so-far) is the current state, one row per kind of work, with
  local and cloud on the same tasks.
- [The report](report/2026-10-local-coding-ai.md) is the full write-up. Every measured figure
  in it links to the attempts it was computed from, every outside one to its source, and the
  site's [Research page](https://kaitosoeno.com/mahoraga/) publishes it one finding at a time.
- [The study's direction](../brain/decisions/2026-11-08-the-map.md) is the decision record
  for the map and what may join it, and [a second record](../brain/decisions/2026-11-08-caught-up-by-capability.md)
  fixes what counts as local having caught up. The first refines
  [the 10-29 record](../brain/decisions/2026-10-29-long-term-study.md), which still sets the
  conditions pooled results from readers wait on.
- [`../DATAFLOW.md`](../DATAFLOW.md) says what each part of Mahoraga sends where, written
  for a reader who doesn't read code.

## Replicate it on your repository

- [Getting started](getting-started.md) installs the audit, checks your machine and
  repository, and queues a night of runs.
- [CLI reference](cli-reference.md#the-audit) covers the audit's commands and their main
  flags, from mining through the queue and its worker, the cloud arm, the report and the
  export to the verdict.
- [Configuration](configuration.md) covers environment variables and local state,
  including `MAHORAGA_HOME`.
- [Experiments and evaluation](experimentation.md) says how a published number is backed by
  committed evidence.
- [Results](RESULTS.md) lists every published number, the artifact behind it, how to
  verify it in one second, and what it does and does not support.

The local app, the HTTP API, the MCP server and the router live in
[pockanoodles/mahoraga-router](https://github.com/pockanoodles/mahoraga-router).

## Understand and extend Mahoraga

- [`../README.md`](../README.md) is the study's overview: the map, the method and how to
  replicate it.
- [`../brain/state/current_state.md`](../brain/state/current_state.md) is the latest
  research and operational state, and [`../brain/decisions/`](../brain/decisions/) holds
  the architecture decision records.

## Common paths

| Path | Purpose |
| --- | --- |
| `mahoraga/agentbench/` | The audit: mining, sandboxes, runner, grader, queue and worker |
| `mahoraga/audit/` | The verdict and its dated prices |
| `site/` | The public site at kaitosoeno.com/mahoraga |
| `experiments/` | Committed attempts and `claims.json`, which `bench verify` checks |
| `tests/` | Pytest suite |
| `~/.mahoraga-v2/` | Local runtime state (moved by `MAHORAGA_HOME`) |
