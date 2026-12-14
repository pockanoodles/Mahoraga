# Getting started

The audit measures local coding agents on your own repository and gives a stay, split or
switch verdict. It needs Ollama, an agent and an environment that runs the repository's
tests. The router and app live in
[pockanoodles/mahoraga-router](https://github.com/pockanoodles/mahoraga-router).

## Run the audit on your repository

You need Python 3.12 or newer, Git, [Ollama](https://ollama.com/download), and a
repository with a pytest suite. The repository's tests run under its own
`.venv/bin/python`, so that environment needs pytest and the project's dependencies, or
pass `--python` to name another interpreter. Mahoraga's own interpreter has no pytest,
and without one of these, mining finds no task it can run. Install aider in an
environment of its own, at the version the published log measured, because its pins
would clash with Mahoraga's. On Linux, install bubblewrap too, since it is the sandbox
every agent runs in there, and the audit won't run without it.

```bash
uv tool install --python 3.12 aider-chat==0.86.2
uv tool install git+https://github.com/pockanoodles/Mahoraga   # until the first release
sudo apt install bubblewrap                                     # Linux only
ollama pull qwen3.5:latest
```

Then queue a night of runs:

```bash
mahoraga audit tonight ~/code/app --tasks-per-month 200 --plan claude-max-5x
```

`tonight` mines up to 25 tasks from commits that changed both code and a test, checks the
agent, Ollama, the model and the sandbox, queues the run for 21:00 to 08:00, and starts
the background worker (launchd on macOS, systemd on Linux). It asks once for how many tasks you give cloud agents a month and how you pay,
since the verdict is priced for your bill. The next morning, read the result:

```bash
mahoraga audit report ~/code/app
mahoraga audit verdict ~/code/app --arm aider:qwen3.5:latest@ctx=131072 --cond blind
```

On the published 16 GB laptop an attempt at a 131k context took 28 minutes at the median,
so its 47 tasks took four nights. Once tasks are mined, `mahoraga audit doctor ~/code/app`
checks the bench and estimates the nights left on your own machine. The audit's commands
and their main flags are in the [CLI reference](cli-reference.md#the-audit), and
[`DATAFLOW.md`](../DATAFLOW.md) says what each part sends where.

## Troubleshooting

### `mahoraga` is not found

If you installed from a clone, activate the virtual environment and install the package:

```bash
source .venv/bin/activate
python -m pip install -e .
```

### Ollama is not reachable

Check the Ollama server and verify the exact model tag:

```bash
curl http://127.0.0.1:11434/api/tags
ollama pull qwen3.5:latest
```
