# SPEC.md

# datally

A local dataset inventory and access tool for exploratory data work.

---

# 1. Purpose

`datally` is a local-first tool for managing tabular datasets collected during exploratory
research work.

The tool addresses a common workflow in data analysis projects:

- many files are downloaded during exploration,
- many are discarded,
- some become long-term research assets,
- later it becomes difficult to remember:
  - what variables a file contains,
  - where it came from,
  - whether it can be reused,
  - what preprocessing was required,
  - what related documents belong to the dataset,
  - whether continued use remains permitted.

`datally` provides:

- lightweight metadata registration,
- preview without opening heavy spreadsheet software,
- stable naming for reusable datasets,
- reproducible transformation profiles,
- seamless reuse from Python scripts,
- management of related documents,
- visibility of expiry and retention constraints.

The metaphor is **tally (付札)**:

- datasets are first **attached** with a temporary tally,
- then **fixed** when adopted as research assets.

---

# 2. Product Principles

## 2.1 API-first

`datally` is built around a Python core library.

CLI and browser UI are thin interfaces over the same core.

All registered datasets must be accessible from Python code.

---

## 2.2 Local-first

The system must work without cloud services.

All metadata are stored locally.

---

## 2.3 Original files are preserved

`datally` does not overwrite original source files.

Transformations are applied at read time or recorded separately.

---

## 2.4 Exploration and curation are distinct phases

Temporary exploration files and fixed research assets are treated differently.

---

## 2.5 Metadata and executable code are separated

Transformation code is never stored as executable objects inside the catalog database.

---

## 2.6 Dataset package as management unit

A managed dataset may include:

- primary tabular data,
- related documents,
- access conditions,
- retention constraints.

The fixed unit is therefore a **dataset package**, not merely a single file.

---

# 3. User Workflow

## Typical workflow

1. Download dataset
2. Attach temporarily
3. Inspect / preview
4. Decide whether useful
5. Fix if adopted
6. Read again from Python
7. Apply transformation
8. Analyze

---

## Workflow in datally

```bash
datally attach ~/Downloads/foo.xlsx
datally inspect foo
datally preview foo
datally fix foo --slug estat-population
````

Python:

```python
import datally

cat = datally.catalog()

draft = cat.attach("~/Downloads/foo.xlsx")
draft.preview()

ds = draft.fix(slug="estat-population")
df = ds.read()
```

---

# 4. Core Concepts

## 4.1 Attached dataset

Temporary dataset with provisional metadata.

Properties:

* file path
* checksum
* detected format
* inferred schema
* preview snapshot
* temporary identifier

Status:

```text
attached
```

---

## 4.2 Fixed dataset

Stable registered dataset package.

Properties:

* slug
* provider
* source URL
* license info
* canonical storage path
* schema metadata
* optional transformation history
* related attachments
* retention metadata

Status:

```text
fixed
```

---

## 4.3 Slug

Human-readable stable identifier.

Example:

```text
estat-population
labor-force-survey-2024
```

Used in:

CLI:

```bash
datally show estat-population
```

Python:

```python
cat.get("estat-population")
```

---

# 5. Command Model

## 5.1 attach

Attach a temporary tally.

```bash
datally attach PATH
```

Effects:

* create attached record
* infer metadata
* create preview info

---

## 5.2 inspect

Show metadata summary.

```bash
datally inspect ID
```

Shows:

* format
* size
* sheets/resources
* inferred columns
* provider candidates
* expiry metadata if present

---

## 5.3 preview

Show tabular preview.

```bash
datally preview ID
```

Shows:

* first rows
* detected header
* sheet selection if needed

Optional snapshot image may be shown if available.

---

## 5.4 fix

Fix tally and register permanently.

```bash
datally fix ID --slug NAME
```

Effects:

* assign slug
* copy or move file into research library
* finalize metadata
* optionally include attachments
* optionally set retention constraints

Optional:

```bash
datally fix ID \
  --slug estat-population \
  --provider e-Stat \
  --source URL \
  --with questionnaire.pdf \
  --expires 2027-03-31
```

---

## 5.5 list

List fixed datasets.

```bash
datally list
```

Optional filters:

```bash
datally list --expired
datally list --expiring
```

---

## 5.6 show

Show registered metadata.

```bash
datally show SLUG
```

---

## 5.7 drop

Remove attached record.

```bash
datally drop ID
```

Optional file deletion:

```bash
datally drop ID --delete-file
```

---

## 5.8 purge

Delete fixed dataset package.

```bash
datally purge SLUG
```

This operation may remove:

* primary data files,
* attachments,
* metadata records.

Used mainly for expired datasets when deletion is required.

---

## 5.9 browse

Launch local browser interface.

```bash
datally browse
```

Starts local browser-based exploration of the catalog.

No external network access is required.

---

# 6. Python API

## Catalog entry point

```python
import datally

cat = datally.catalog()
```

Optional explicit path:

```python
cat = datally.catalog(path=".datally/main")
```

---

## Attach

```python
draft = cat.attach("foo.xlsx")
```

---

## Fix

```python
ds = draft.fix(slug="estat-population")
```

With attachments and expiry:

```python
ds = draft.fix(
    slug="jgss-2021",
    attachments=["questionnaire.pdf", "codebook.pdf"],
    access_expires_at="2027-03-31",
)
```

---

## Get dataset

```python
ds = cat.get("estat-population")
```

---

## Read

```python
df = ds.read()
```

Returns:

```text
pandas.DataFrame
```

Default engine is pandas.

---

## Metadata access

```python
ds.metadata()
ds.fields()
ds.preview()
ds.snapshot()
ds.attachments()
```

---

## Expiry checks

```python
ds.is_expired()
ds.is_expiring_soon()
```

---

# 7. Storage Model

## Catalog backend

MVP backend is SQLite.

Relational entities are stored in normalized tables.

Flexible metadata may be stored in JSON fields.

---

## Config file

User-level configuration lives at the platform config directory:

* macOS/Linux: `~/.config/datally/config.toml`
* Windows: user config directory equivalent via platformdirs

Example config:

```toml
default_catalog = "default"

search_paths = [
    "~/.local/share/datally",
    "/Volumes/team-drive/datally",
]
```

`search_paths` is an ordered list of catalog root directories.
The first writable path is used when creating a new catalog.

---

## Catalog roots and named catalogs

Each entry in `search_paths` is a root that may contain one or more named catalogs.
A catalog is any subdirectory that contains a `catalog.db` file.

Default catalog name is `default`.

Example layout across two roots:

```text
~/.local/share/datally/
  default/
    catalog.db
    e-Stat/
      estat-population/
  testing/
    catalog.db
    e-Stat/
      test-dataset/

/Volumes/team-drive/datally/
  shared/
    catalog.db
    e-Stat/
      shared-dataset/
```

---

## Catalog discovery

A catalog listing command scans all configured `search_paths`.

Discovery rules:

* A catalog is a directory containing `catalog.db` one level below a root.
* Only one level of subdirectory is scanned (no recursive descent).
* Missing or unreadable paths are skipped with a warning.
* Symlinks are not followed to avoid loops.
* If the same catalog name appears in multiple roots, both are shown with their full path.

---

## Catalog contents

Each catalog is a self-contained directory.

Fixed datasets are copied or moved under that catalog, organized by provider and slug.

Example layout:

```text
~/.local/share/datally/default/
  catalog.db
  e-Stat/
    estat-population/
      data/
        source.xlsx
      attachments/
        questionnaire.pdf
      metadata.json
      snapshot/
```

---

# 8. Metadata Model

## Dataset fields

* id
* slug
* status
* title
* provider
* source_url
* license_name
* local_path
* checksum
* format
* created_at
* fixed_at

---

## Resource fields

For sheet/table level:

* resource_name
* row_count
* column_count
* schema_summary

---

## Field metadata

* field_name
* inferred_type
* label
* sample_values

---

# 9. Attachments

## Purpose

Related non-tabular documents are stored as attachments.

Typical examples:

* questionnaire PDF
* codebook
* terms of use
* README
* application copy

---

## Attachment metadata

* id
* dataset_id
* path
* kind
* title
* mime_type
* checksum
* notes

---

## Attachment kinds

Recommended initial kinds:

* questionnaire
* codebook
* terms
* readme
* application
* supplement
* other

---

# 10. Preview Model

Two preview modes:

## Structured preview

* rows
* columns
* inferred schema

---

## Snapshot preview

Optional visual snapshot:

* image representation of original spreadsheet layout

Used for visually complex Excel files.

Snapshot is supplementary, not primary preview.

---

# 11. Transformation Profiles

## Goal

Support reproducible preprocessing, especially for difficult spreadsheet formats.

---

## Two profile types

## 11.1 Declarative profiles

Stored as structured definitions.

Example:

```yaml
name: estat-basic
steps:
  - op: drop_empty_rows
  - op: fill_merged_cells
  - op: detect_header
```

---

## 11.2 Python-backed profiles

Stored as implementation reference.

Example:

```yaml
name: estat-special
implementation: custom.transforms:fix_special_layout
```

---

## Principle

Database stores:

* definition
* implementation reference
* parameters
* execution history

Database never stores executable callable objects.

---

# 12. Transformation Execution

Read with profile:

```python
df = ds.read(profile="estat-basic")
```

---

## Built-in operations (initial set)

* drop_empty_rows
* drop_top_rows
* drop_bottom_rows
* fill_merged_cells
* select_sheet
* combine_header_rows
* normalize_missing
* rename_columns
* melt
* filter_rows

---

# 13. Retention and Expiry

## Purpose

Some datasets have contractual or legal expiry conditions.

These must be tracked explicitly.

---

## Retention fields

* access_granted_at
* access_expires_at
* expiry_action
* renewal_possible
* renewal_contact
* expiry_notes

---

## Expiry actions

Recommended initial values:

* delete
* request_renewal
* review

---

## Status categories

Derived states:

* active
* expiring_soon
* expired

---

## Expiry policy

No automatic deletion in MVP.

The system must:

* detect expiry,
* warn clearly,
* support explicit purge.

---

# 14. Frictionless Integration

`datally` may internally use Frictionless for:

* schema inference
* resource description
* metadata normalization

But Frictionless is not exposed as the main user model.

---

# 15. Supported Formats (MVP)

## Initial targets

* CSV
* TSV
* XLSX
* XLS
* XLSB
* DTA

---

# 16. Out of Scope (MVP)

Not included initially:

* cloud sync
* collaboration
* automatic legal license determination
* full data lineage
* distributed database integration
* automatic expiry deletion
* automatic attachment content extraction

---

# 17. Design Direction for MVP

Priority:

1. attach / fix workflow
2. Python API
3. SQLite metadata catalog
4. preview
5. attachments
6. expiry visibility
7. transformation profiles
8. browse UI


