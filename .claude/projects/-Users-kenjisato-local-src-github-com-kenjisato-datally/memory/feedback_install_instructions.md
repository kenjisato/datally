---
name: Install instructions audience
description: Quickstart/docs should target end users with pip install, not uv add
type: feedback
---

Docs and quickstart guides target end users, so use `pip install` (or `pip install git+...` for pre-release).
For developer setup, recommend editable install (`pip install -e .`).
Reserve `uv` commands for internal development workflows only.

**Why:** End users may not use uv; pip is the universal baseline.
**How to apply:** When writing user-facing documentation, always lead with pip-based instructions.
