# Quickstart

## Install

```bash
pip install git+https://github.com/kenjisato/datally.git
```

For development (editable install):

```bash
git clone https://github.com/kenjisato/datally.git
cd datally
pip install -e .
```

## Python API

### Open a catalog

```python
import datally

cat = datally.catalog()
```

This opens the default catalog under `~/.local/share/datally/default/`.
To use a specific location:

```python
cat = datally.catalog(path="./my-catalog")
```

### Attach a dataset

```python
dataset_id = cat.attach("~/Downloads/population.csv")
```

This registers the file with status `attached` and computes:
- file checksum (SHA-256)
- detected format
- preview (first 20 rows, for CSV/TSV)

### Inspect and preview

```python
cat.inspect(dataset_id)
# {'id': 1, 'status': 'attached', 'format': 'csv', 'checksum': '...', ...}

cat.preview(dataset_id)
# {'columns': ['year', 'population'], 'rows': [['2020', '126000000'], ...]}

cat.preview(dataset_id, max_rows=5)  # limit rows
```

### Fix a dataset

When a dataset is worth keeping, fix it with a stable slug:

```python
cat.fix(dataset_id, slug="estat-population")
```

With provider and attachments:

```python
cat.fix(
    dataset_id,
    slug="estat-population",
    provider="e-Stat",
    attachments=["questionnaire.pdf", "codebook.pdf"],
)
```

Files are copied into the catalog directory:

```
~/.local/share/datally/default/
  e-Stat/
    estat-population/
      data/
        population.csv
      attachments/
        questionnaire.pdf
        codebook.pdf
```

If no provider is given, files go under `_uncategorized/`.

### Retrieve a fixed dataset

```python
cat.get("estat-population")
# {'id': 1, 'slug': 'estat-population', 'status': 'fixed', 'provider': 'e-Stat', ...}

cat.show("estat-population")  # same as get() but includes attachments list

cat.list()  # all fixed datasets
```

### View attachments

```python
cat.attachments(dataset_id)
# [{'id': 1, 'dataset_id': 1, 'path': '...', 'kind': 'other'}, ...]
```

### Remove datasets

Drop an attached (unfixed) dataset:

```python
cat.drop(dataset_id)                    # remove record only
cat.drop(dataset_id, delete_file=True)  # also delete the source file
```

Purge a fixed dataset (removes files, attachments, and DB records):

```python
cat.purge("estat-population")
```

## Configuration

Optional. Create `~/.config/datally/config.toml`:

```toml
default_catalog = "default"

search_paths = [
    "~/.local/share/datally",
    "/Volumes/team-drive/datally",
]
```

`search_paths` is an ordered list of catalog roots.
The first writable path is used when creating a new catalog.

## Supported formats

CSV, TSV, XLSX, XLS, XLSB, DTA

Preview is currently available for CSV and TSV only.
