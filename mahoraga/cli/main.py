from __future__ import annotations

import typer

from .agentbench import app as agentbench_app
from .bench import app as bench_app
from .bench import bench_verify

app = typer.Typer(
    name="mahoraga",
    help="Is local coding AI worth it for your code? Measure it on your own commits.",
    no_args_is_help=True,
)


@app.command("version")
def version() -> None:
    """Print the Mahoraga version."""
    from mahoraga.version import package_version
    typer.echo(package_version())


@app.command("demo")
def demo() -> None:
    """Print the report of a recorded run: 18 real commits, two local models."""
    from mahoraga import demo as demo_bench
    from mahoraga.agentbench import manifest
    from mahoraga.agentbench.runner import load_attempts, load_degraded
    from mahoraga.agentbench.report import render

    info = demo_bench.meta()
    bench = demo_bench.open_bench()
    typer.echo(f"Demo bench: {info['source']}, {info['dates']}, {info['machine']}.")
    typer.echo(info["note"] + "\n")
    typer.echo(render(bench.load_tasks(), load_attempts(bench), load_degraded(bench),
                      manifest.load_all(bench)))
    typer.echo("\nTo measure your own repo: mahoraga audit --help")


app.add_typer(agentbench_app, name="audit",
              help="Measure local agents on your own repo: mine tasks, run, grade, and get a verdict.")
app.add_typer(agentbench_app, name="agentbench",
              help="Same as `audit`, under the name it had before the product did.")
app.add_typer(bench_app, name="bench")
app.command("verify")(bench_verify)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
