# Agent notes — Mahoraga

## Cursor Cloud specific instructions

Cloud agents and Slack automations use `.cursor/environment.json` (Dockerfile + install script). After boot:

- Prefer `.venv/bin/pytest` or `pytest` (symlinked onto `PATH` by install).
- Prefer `.venv/bin/python` / `.venv/bin/mahoraga` the same way.
- Do **not** expect Ollama on the cloud VM. Unit tests are fine; runs against local models will not work here.
- The cloud install already does venv + `pip install -r requirements.txt` + editable package install.
