"""Where Ollama is. The study's one setting outside `paths`.

The app's saved settings (`MahoragaConfig`, the routing mode, the workdir) left
with the router in 2026-12; the study never read them.
"""
from __future__ import annotations

import os

DEFAULT_OLLAMA_URL = "http://localhost:11434"


def ollama_base_url(default: str | None = None) -> str:
    """Where Ollama is: OLLAMA_BASE_URL if set, else `default`, else the local server.

    The one place that variable is read, so every Ollama call agrees. It is read
    on each call, because a constant built at import would freeze it. The result
    has no trailing slash, so callers can append a path.
    """
    url = os.environ.get("OLLAMA_BASE_URL", "").strip() or default or DEFAULT_OLLAMA_URL
    return url.rstrip("/")
