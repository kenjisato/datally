from __future__ import annotations

from typer.testing import CliRunner

from datally.cli import app


def test_cli_help_is_available() -> None:
    runner = CliRunner()
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "Local-first dataset inventory" in result.stdout


def test_cli_scaffold_todo_command() -> None:
    runner = CliRunner()
    result = runner.invoke(app, ["todo"])
    assert result.exit_code == 0
    assert "not implemented" in result.stdout
