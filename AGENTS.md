# AGENTS.md

## Project

`datally` is a local-first dataset inventory tool.

Main interfaces:

* Python library
* CLI

The browser UI must remain a thin layer over the same core API.

---

## Environment

Use `uv` for all Python environment and package operations.

Examples:

```bash
uv add PACKAGE
uv add --dev PACKAGE
uv run COMMAND
uv run pytest
```

Do not use:

* `pip install`
* `python -m pytest`

unless explicitly required.

---

## Commands

Run before finishing work:

```bash
uv run pytest
```

If lint is configured:

```bash
uv run ruff check .
```

During iterative development, run Ruff periodically (not only at the end) to catch issues early.

---

## Git Safety

Before large refactoring or structural changes:

* check git status
* create a commit before changing multiple files

Do not begin large edits on a dirty working tree unless explicitly instructed.

Prefer small, reversible commits.

---

## Rules

* Prefer small changes.
* Do not introduce destructive file operations silently.
* Keep CLI behavior and Python API aligned.
* Preserve backward compatibility of command names when possible.

---

## When adding features

Prefer extending existing commands before adding new top-level commands.

If structure becomes unclear, add a short note under `design/` before refactoring.
