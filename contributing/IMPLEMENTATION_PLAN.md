# Datally Gradual Implementation Plan

This plan is intended to be portable across sessions and agents.

## Phase Rules

1. One function per commit.
2. One small test per commit.
3. No signature changes unless explicitly requested.
4. No SPEC or README edits until core behavior stabilizes.
5. CLI remains scaffold-only during API-first phase.
6. Prefer readable code over clever code.

## API-First Roadmap

### Step 1: Minimal module skeleton

- Recreate minimal structure in src/datally/catalog.py.
- Add imports needed for the first function only.
- Add catalog(...) factory and minimal Catalog shell.
- Keep behavior intentionally narrow.

### Step 2: Root path helper

- Implement _default_root() only.
- Add one focused test for returned path behavior.

### Step 3: Catalog initialization

- Implement Catalog.__init__ only.
- Ensure catalog directory setup is explicit and readable.
- Add one test for directory and catalog.db path setup.

### Step 4: SQLite connection helper

- Implement _connect() only.
- Add one test that verifies connection opens and row access setup.

### Step 5: Schema bootstrap

- Implement _init_db() only.
- Add one test asserting required tables are created.

### Step 6: Format utility

- Implement _detect_format() only.
- Add tests for lowercase, uppercase extension, and no suffix.

### Step 7: Attach workflow (minimal)

- Implement attach(...) only with minimal metadata insertion.
- Add one end-to-end test for attach success.

### Step 8: Readback APIs

- Implement inspect(...) only, then test.
- Implement preview(...) only, then test.

### Step 9: Fix workflow in slices

- Implement slug validation helper and test.
- Implement fix(...) minimal copy/update and test.
- Add provider and attachments as separate follow-up commits.

### Step 10: Remaining APIs one by one

- get(...)
- show(...)
- list(...)
- drop(...)
- purge(...)
- attachments(...)

For each method:
- implement one method
- add one focused test
- commit

### Step 11: Stabilization

- Run uv run pytest.
- Fix only failing tests.
- Keep fixes minimal and readable.

### Step 12: CLI implementation phase (later)

- Begin command behavior only after API stabilizes.
- Keep Typer and Rich UX, but map directly to stable API methods.

## Commit Style Guidance

Use small commits with titles like:

- feat(catalog): add _default_root helper
- test(catalog): add root path behavior test
- feat(catalog): add sqlite schema bootstrap

## Scope Control Checklist

Before each commit:

1. Did I touch only one function?
2. Did I add or update only the smallest necessary test?
3. Did I avoid signature churn?
4. Did I avoid docs/spec updates?
5. Is the change easy to read in one pass?
