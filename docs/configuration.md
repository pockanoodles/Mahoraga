# Configuration

The study reads a few environment variables and keeps its state under
`~/.mahoraga-v2/`. None of the variables is required. `.env.example` lists them.

## Environment

| Variable | Default | Purpose |
| --- | --- | --- |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama API endpoint for every call |
| `MAHORAGA_HOME` | `~/.mahoraga-v2` | Where all state lives: benches, `machine.json`, the queue. Modules read it when they load, so set it in the shell. A relative path is taken from the directory the command runs in, so give an absolute one |
| `MAHORAGA_AGENTBENCH_ROOT` | `agentbench/` under the state directory | Where the benches live |
| `MAHORAGA_INFERENCE_MACHINE` | Unset | Which machine serves the local model, when it isn't this one; recorded in each run's manifest |
| `MAHORAGA_CLAUDE_TOKEN_FILE` | `~/.config/mahoraga/claude-token` | The token file the cloud arm reads |

A cloud arm (`claude:<model>`) runs only when you pass `--allow-cloud` for that run.
See [`DATAFLOW.md`](../DATAFLOW.md) for what it sends. Do not commit credentials.

## State files

Mahoraga creates state under `~/.mahoraga-v2/`:

| Path | Purpose |
| --- | --- |
| `agentbench/` | One directory per bench: its tasks, attempts and report, plus `queue.json`, `speed.json` and `worker.log` |
| `machine.json` | This machine's terms: the optional overrides the audit reads |

Back up this directory before moving or resetting it.

The agent roster, routing settings, memory and budget variables, and the app's saved
preferences belong to the router and app, which live in
[pockanoodles/mahoraga-router](https://github.com/pockanoodles/mahoraga-router).
