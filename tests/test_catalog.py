from __future__ import annotations

from pathlib import Path

import pytest

from datally.catalog import Catalog, _config_path, _default_root, _list_catalogs, _read_config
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


def test_catalog_init_resolves_default_and_explicit_path() -> None:
	default_catalog = Catalog()
	assert default_catalog.path == _default_root()

	explicit_catalog = Catalog(path="~/my-catalog")
	assert explicit_catalog.path == Path("~/my-catalog").expanduser()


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

