from __future__ import annotations

import importlib
from pathlib import Path

import pytest

from datally.catalog import Catalog, _Config, _config_path, _default_root, _detect_format, _file_checksum, _list_catalogs, _read_config, _validate_slug
from platformdirs import user_config_path, user_data_path


def test_config_path_shape() -> None:
	cp = _config_path()
	expected = Path(user_config_path("datally")) / "config.toml"
	assert cp == expected
	assert cp.name == "config.toml"


def test_read_config_missing_returns_defaults(tmp_path) -> None:
	cfg = _read_config(config_path=tmp_path / "config.toml")
	assert cfg.default_catalog == "default"
	assert cfg.search_paths == []


def test_read_config_parses_values(tmp_path) -> None:
	config_file = tmp_path / "config.toml"
	config_file.write_text(
		'default_catalog = "work"\nsearch_paths = ["~/datally", "/mnt/data"]\n',
		encoding="utf-8",
	)
	cfg = _read_config(config_path=config_file)
	assert cfg.default_catalog == "work"
	assert cfg.search_paths[0] == Path("~/datally").expanduser()
	assert cfg.search_paths[1] == Path("/mnt/data")


def test_default_root_path_shape() -> None:
	root = _default_root()
	expected = Path(user_data_path("datally"))
	assert root == expected


def test_catalog_init_resolves_explicit_path() -> None:
	explicit_catalog = Catalog(path="~/my-catalog")
	assert explicit_catalog.path == Path("~/my-catalog").expanduser()


def test_catalog_init_resolves_default_from_config(tmp_path, monkeypatch) -> None:
	module = importlib.import_module("datally.catalog")
	root_a = tmp_path / "root-a"
	root_b = tmp_path / "root-b"
	original_mkdir = Path.mkdir

	# Simulate first root not writable and second root writable.
	def fake_read_config() -> _Config:
		return _Config(default_catalog="work", search_paths=[root_a, root_b])

	def fake_mkdir(self: Path, *args, **kwargs) -> None:
		if self == root_a:
			raise OSError("read-only")
		original_mkdir(self, *args, **kwargs)

	monkeypatch.setattr(module, "_read_config", fake_read_config)
	monkeypatch.setattr(Path, "mkdir", fake_mkdir)

	default_catalog = Catalog()
	assert default_catalog.path == root_b / "work"


def test_catalog_connect_opens_sqlite_with_row_access(tmp_path) -> None:
	c = Catalog(path=tmp_path / "catalog")
	with c._connect() as conn:
		row = conn.execute("SELECT 1 AS n").fetchone()
	assert row is not None
	assert row["n"] == 1


def test_catalog_init_db_creates_required_tables(tmp_path) -> None:
	c = Catalog(path=tmp_path / "catalog")
	c._init_db()
	with c._connect() as conn:
		rows = conn.execute(
			"SELECT name FROM sqlite_master WHERE type='table' AND name IN ('datasets', 'attachments')"
		).fetchall()
	names = {row["name"] for row in rows}
	assert names == {"datasets", "attachments"}


def test_list_catalogs_finds_catalogs(tmp_path) -> None:
	root = tmp_path / "datally"
	(root / "default").mkdir(parents=True)
	(root / "default" / "catalog.db").touch()
	(root / "work").mkdir()
	(root / "work" / "catalog.db").touch()
	(root / "empty").mkdir()  # no catalog.db — should be skipped

	entries = _list_catalogs([root])
	names = [e.name for e in entries]
	assert names == ["default", "work"]
	assert all(e.root == root for e in entries)


def test_list_catalogs_skips_missing_root(tmp_path) -> None:
	missing = tmp_path / "does-not-exist"
	with pytest.warns(UserWarning, match="cannot read search path"):
		entries = _list_catalogs([missing])
	assert entries == []


def test_list_catalogs_skips_symlinks(tmp_path) -> None:
	root = tmp_path / "datally"
	real = tmp_path / "real"
	real.mkdir()
	(real / "catalog.db").touch()
	root.mkdir()
	link = root / "linked"
	link.symlink_to(real)

	entries = _list_catalogs([root])
	assert entries == []


@pytest.mark.parametrize(
    "filename, expected",
    [
        ("data.csv", "csv"),
        ("data.CSV", "csv"),
        ("data.Xlsx", "xlsx"),
        ("archive.tsv", "tsv"),
        ("stata.dta", "dta"),
        ("report.pdf", None),
        ("noext", None),
    ],
)
def test_detect_format(filename: str, expected: str | None) -> None:
    assert _detect_format(filename) == expected


@pytest.mark.parametrize(
    "slug, valid",
    [
        ("estat-population", True),
        ("labor-force-survey-2024", True),
        ("simple", True),
        ("a1-b2", True),
        ("UPPER", False),
        ("has_underscore", False),
        ("trailing-", False),
        ("-leading", False),
        ("", False),
        ("has space", False),
    ],
)
def test_validate_slug(slug: str, valid: bool) -> None:
    if valid:
        assert _validate_slug(slug) == slug
    else:
        with pytest.raises(ValueError):
            _validate_slug(slug)


def test_attach_creates_record(tmp_path) -> None:
    cat = Catalog(path=tmp_path / "catalog")
    data_file = tmp_path / "sample.csv"
    data_file.write_text("a,b\n1,2\n", encoding="utf-8")

    row_id = cat.attach(data_file)
    assert isinstance(row_id, int)

    with cat._connect() as conn:
        row = conn.execute("SELECT * FROM datasets WHERE id = ?", (row_id,)).fetchone()
    assert row["status"] == "attached"
    assert row["format"] == "csv"
    assert row["checksum"] == _file_checksum(data_file)
    assert row["local_path"] == str(data_file.resolve())
    assert row["created_at"] is not None


def test_inspect_returns_metadata(tmp_path) -> None:
    cat = Catalog(path=tmp_path / "catalog")
    data_file = tmp_path / "sample.csv"
    data_file.write_text("a,b\n1,2\n", encoding="utf-8")
    row_id = cat.attach(data_file)

    info = cat.inspect(row_id)
    assert info["id"] == row_id
    assert info["status"] == "attached"
    assert info["format"] == "csv"


def test_preview_returns_stored_rows(tmp_path) -> None:
    cat = Catalog(path=tmp_path / "catalog")
    data_file = tmp_path / "sample.csv"
    data_file.write_text("a,b,c\n1,2,3\n4,5,6\n", encoding="utf-8")
    row_id = cat.attach(data_file)

    result = cat.preview(row_id)
    assert result is not None
    assert result["columns"] == ["a", "b", "c"]
    assert result["rows"] == [["1", "2", "3"], ["4", "5", "6"]]


def test_preview_respects_max_rows(tmp_path) -> None:
    cat = Catalog(path=tmp_path / "catalog")
    data_file = tmp_path / "big.csv"
    lines = ["x"] + [str(i) for i in range(50)]
    data_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    row_id = cat.attach(data_file)

    result = cat.preview(row_id, max_rows=5)
    assert result is not None
    assert len(result["rows"]) == 5


def test_preview_returns_none_for_unsupported_format(tmp_path) -> None:
    cat = Catalog(path=tmp_path / "catalog")
    data_file = tmp_path / "data.xlsx"
    data_file.write_bytes(b"\x00")  # dummy binary
    row_id = cat.attach(data_file)

    assert cat.preview(row_id) is None


def test_fix_copies_file_and_updates_record(tmp_path) -> None:
    cat = Catalog(path=tmp_path / "catalog")
    data_file = tmp_path / "sample.csv"
    data_file.write_text("a,b\n1,2\n", encoding="utf-8")
    row_id = cat.attach(data_file)

    cat.fix(row_id, slug="my-dataset")

    info = cat.inspect(row_id)
    assert info["status"] == "fixed"
    assert info["slug"] == "my-dataset"
    assert info["fixed_at"] is not None
    # File was copied into catalog
    dest = Path(info["local_path"])
    assert dest.exists()
    assert dest.parent.parent == tmp_path / "catalog" / "_uncategorized" / "my-dataset"
    assert info["provider"] == "_uncategorized"


def test_fix_with_provider(tmp_path) -> None:
    cat = Catalog(path=tmp_path / "catalog")
    data_file = tmp_path / "sample.csv"
    data_file.write_text("a,b\n1,2\n", encoding="utf-8")
    row_id = cat.attach(data_file)

    cat.fix(row_id, slug="estat-population", provider="e-Stat")

    info = cat.inspect(row_id)
    assert info["provider"] == "e-Stat"
    dest = Path(info["local_path"])
    assert dest.exists()
    assert dest.parent.parent == tmp_path / "catalog" / "e-Stat" / "estat-population"


def test_fix_with_attachments(tmp_path) -> None:
    cat = Catalog(path=tmp_path / "catalog")
    data_file = tmp_path / "sample.csv"
    data_file.write_text("a,b\n1,2\n", encoding="utf-8")
    questionnaire = tmp_path / "questionnaire.pdf"
    questionnaire.write_bytes(b"%PDF-fake")
    row_id = cat.attach(data_file)

    cat.fix(row_id, slug="my-dataset", attachments=[questionnaire])

    with cat._connect() as conn:
        rows = conn.execute(
            "SELECT * FROM attachments WHERE dataset_id = ?", (row_id,)
        ).fetchall()
    assert len(rows) == 1
    assert Path(rows[0]["path"]).exists()
    assert rows[0]["kind"] == "other"


def test_fix_rejects_invalid_slug(tmp_path) -> None:
    cat = Catalog(path=tmp_path / "catalog")
    data_file = tmp_path / "sample.csv"
    data_file.write_text("a,b\n1,2\n", encoding="utf-8")
    row_id = cat.attach(data_file)

    with pytest.raises(ValueError, match="Invalid slug"):
        cat.fix(row_id, slug="BAD SLUG")


def test_fix_rejects_already_fixed(tmp_path) -> None:
    cat = Catalog(path=tmp_path / "catalog")
    data_file = tmp_path / "sample.csv"
    data_file.write_text("a,b\n1,2\n", encoding="utf-8")
    row_id = cat.attach(data_file)
    cat.fix(row_id, slug="first-fix")

    with pytest.raises(ValueError, match="not in 'attached' status"):
        cat.fix(row_id, slug="second-fix")


def test_get_returns_fixed_dataset(tmp_path) -> None:
    cat = Catalog(path=tmp_path / "catalog")
    data_file = tmp_path / "sample.csv"
    data_file.write_text("a,b\n1,2\n", encoding="utf-8")
    row_id = cat.attach(data_file)
    cat.fix(row_id, slug="my-dataset")

    result = cat.get("my-dataset")
    assert result["slug"] == "my-dataset"
    assert result["status"] == "fixed"


def test_attachments_returns_list(tmp_path) -> None:
    cat = Catalog(path=tmp_path / "catalog")
    data_file = tmp_path / "sample.csv"
    data_file.write_text("a,b\n1,2\n", encoding="utf-8")
    q = tmp_path / "q.pdf"
    q.write_bytes(b"%PDF-fake")
    cb = tmp_path / "codebook.pdf"
    cb.write_bytes(b"%PDF-fake2")
    row_id = cat.attach(data_file)
    cat.fix(row_id, slug="my-dataset", attachments=[q, cb])

    result = cat.attachments(row_id)
    assert len(result) == 2
    assert all(r["dataset_id"] == row_id for r in result)


def test_attachments_empty_for_no_attachments(tmp_path) -> None:
    cat = Catalog(path=tmp_path / "catalog")
    data_file = tmp_path / "sample.csv"
    data_file.write_text("a,b\n1,2\n", encoding="utf-8")
    row_id = cat.attach(data_file)
    cat.fix(row_id, slug="my-dataset")

    assert cat.attachments(row_id) == []


def test_purge_removes_fixed_dataset(tmp_path) -> None:
    cat = Catalog(path=tmp_path / "catalog")
    data_file = tmp_path / "sample.csv"
    data_file.write_text("a,b\n1,2\n", encoding="utf-8")
    questionnaire = tmp_path / "q.pdf"
    questionnaire.write_bytes(b"%PDF-fake")
    row_id = cat.attach(data_file)
    cat.fix(row_id, slug="my-dataset", provider="test-provider", attachments=[questionnaire])

    # Verify package dir exists before purge
    assert (tmp_path / "catalog" / "test-provider" / "my-dataset").exists()

    cat.purge("my-dataset")

    # DB records gone
    with pytest.raises(KeyError):
        cat.get("my-dataset")
    # Package dir gone
    assert not (tmp_path / "catalog" / "test-provider" / "my-dataset").exists()


def test_drop_removes_attached_record(tmp_path) -> None:
    cat = Catalog(path=tmp_path / "catalog")
    data_file = tmp_path / "sample.csv"
    data_file.write_text("a,b\n1,2\n", encoding="utf-8")
    row_id = cat.attach(data_file)

    cat.drop(row_id)

    with pytest.raises(KeyError):
        cat.inspect(row_id)


def test_drop_with_delete_file(tmp_path) -> None:
    cat = Catalog(path=tmp_path / "catalog")
    data_file = tmp_path / "sample.csv"
    data_file.write_text("a,b\n1,2\n", encoding="utf-8")
    row_id = cat.attach(data_file)

    cat.drop(row_id, delete_file=True)

    assert not data_file.exists()


def test_drop_rejects_fixed_dataset(tmp_path) -> None:
    cat = Catalog(path=tmp_path / "catalog")
    data_file = tmp_path / "sample.csv"
    data_file.write_text("a,b\n1,2\n", encoding="utf-8")
    row_id = cat.attach(data_file)
    cat.fix(row_id, slug="my-dataset")

    with pytest.raises(ValueError, match="use purge"):
        cat.drop(row_id)


def test_list_returns_fixed_datasets(tmp_path) -> None:
    cat = Catalog(path=tmp_path / "catalog")
    f1 = tmp_path / "a.csv"
    f1.write_text("x\n1\n", encoding="utf-8")
    f2 = tmp_path / "b.csv"
    f2.write_text("y\n2\n", encoding="utf-8")
    id1 = cat.attach(f1)
    id2 = cat.attach(f2)
    cat.fix(id1, slug="alpha")
    cat.fix(id2, slug="beta")
    # attach a third without fixing — should not appear
    f3 = tmp_path / "c.csv"
    f3.write_text("z\n3\n", encoding="utf-8")
    cat.attach(f3)

    result = cat.list()
    slugs = [r["slug"] for r in result]
    assert slugs == ["alpha", "beta"]


def test_show_includes_attachments(tmp_path) -> None:
    cat = Catalog(path=tmp_path / "catalog")
    data_file = tmp_path / "sample.csv"
    data_file.write_text("a,b\n1,2\n", encoding="utf-8")
    questionnaire = tmp_path / "questionnaire.pdf"
    questionnaire.write_bytes(b"%PDF-fake")
    row_id = cat.attach(data_file)
    cat.fix(row_id, slug="my-dataset", attachments=[questionnaire])

    result = cat.show("my-dataset")
    assert result["slug"] == "my-dataset"
    assert len(result["attachments"]) == 1
    assert result["attachments"][0]["dataset_id"] == row_id


def test_get_raises_for_unknown_slug(tmp_path) -> None:
    cat = Catalog(path=tmp_path / "catalog")
    cat._init_db()
    with pytest.raises(KeyError, match="No fixed dataset"):
        cat.get("nonexistent")


def test_inspect_raises_for_unknown_id(tmp_path) -> None:
    cat = Catalog(path=tmp_path / "catalog")
    cat._init_db()
    with pytest.raises(KeyError):
        cat.inspect(999)


def test_attach_raises_for_missing_file(tmp_path) -> None:
    cat = Catalog(path=tmp_path / "catalog")
    with pytest.raises(FileNotFoundError):
        cat.attach(tmp_path / "nope.csv")


def test_list_catalogs_duplicate_names_across_roots(tmp_path) -> None:
	root_a = tmp_path / "a"
	root_b = tmp_path / "b"
	for root in (root_a, root_b):
		(root / "shared").mkdir(parents=True)
		(root / "shared" / "catalog.db").touch()

	entries = _list_catalogs([root_a, root_b])
	assert len(entries) == 2
	assert entries[0].root == root_a
	assert entries[1].root == root_b
	assert entries[0].name == entries[1].name == "shared"

