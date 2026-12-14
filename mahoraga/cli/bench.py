"""mahoraga bench verify: recompute every published number from its artifact."""

from __future__ import annotations

import json
from pathlib import Path

import typer

from mahoraga.verify import DEFAULT_CLAIMS, render_verification, verify_claims

app = typer.Typer(help="Check the published numbers against the committed artifacts.",
                  no_args_is_help=True)


@app.command("verify")
def bench_verify(
    claims: Path = typer.Option(DEFAULT_CLAIMS, "--claims", help="Claims manifest to check"),
    json_out: bool = typer.Option(False, "--json", help="Emit results as JSON"),
) -> None:
    """Recompute every published benchmark number from its committed artifact.

    It reads the per-case files already in the repo, recomputes each headline
    figure, and requires it to round to exactly the published value. No models,
    no network, no API key: it runs in seconds on a fresh clone. Exits nonzero on
    any mismatch, so CI catches a number edited in prose without the artifact to
    support it.
    """
    try:
        results = verify_claims(claims)
    except FileNotFoundError:
        typer.echo(f"Claims manifest not found: {claims}", err=True)
        raise typer.Exit(2)
    except json.JSONDecodeError as exc:
        typer.echo(f"Claims manifest is not valid JSON: {exc}", err=True)
        raise typer.Exit(2)

    if json_out:
        failed = [r for r in results if not r.ok]
        typer.echo(json.dumps({
            "claims": [r.to_dict() for r in results],
            "verified": len(results) - len(failed),
            "failed": len(failed),
        }, indent=2))
    else:
        typer.echo(render_verification(results))

    if any(not r.ok for r in results):
        raise typer.Exit(1)
