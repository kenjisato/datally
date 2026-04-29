# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

See `AGENTS.md` for project overview, environment setup, commands, git safety, and development rules.

## Additional references

- `contributing/SPEC.md` — full product spec (attach/fix workflow, storage model, API design)
- `contributing/IMPLEMENTATION_PLAN.md` — phased build plan and commit style (`feat(catalog): ...`)

## Run a single test

```bash
uv run pytest tests/test_catalog.py::test_name
```

## Architecture

- **`src/datally/catalog.py`** — Core module. `Catalog` class (SQLite-backed), config reading, catalog discovery, and the `catalog()` factory exposed as the public API entry point.
- **`src/datally/cli.py`** — Typer-based CLI scaffold. Placeholder only during the API-first phase; will map to `Catalog` methods.
- **`src/datally/__init__.py`** — Re-exports `catalog()` as the public interface.

Storage: each catalog is a directory containing `catalog.db` (SQLite). Location resolved via `~/.config/datally/config.toml` (platformdirs), falling back to the platform data directory. Multiple roots supported; first writable one wins.
