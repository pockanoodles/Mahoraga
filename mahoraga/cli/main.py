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
