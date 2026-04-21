from __future__ import annotations

from typing import Annotated

import typer
from rich.console import Console

app = typer.Typer(
    no_args_is_help=True,
    add_completion=False,
    help="Local-first dataset inventory (CLI scaffold; commands are not implemented yet).",
)
console = Console()


@app.callback()
def common_options(
    ctx: typer.Context,
    catalog_dir: Annotated[
        str | None,
        typer.Option("--catalog", help="Path to the catalog directory."),
    ] = None,
) -> None:
    # Store shared options for future command implementations.
    ctx.obj = {
        "catalog": catalog_dir,
    }


@app.command()
def todo() -> None:
    """Show current CLI implementation status."""
    console.print("[yellow]CLI scaffolding is in place; command behavior is not implemented yet.[/yellow]")
