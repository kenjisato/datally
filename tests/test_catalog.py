from __future__ import annotations

from pathlib import Path

from datally.catalog import Catalog, _config_path, _default_root
from platformdirs import user_config_path, user_data_path


def test_config_path_shape() -> None:
	cp = _config_path()
	expected = Path(user_config_path("datally")) / "config.toml"
	assert cp == expected
	assert cp.name == "config.toml"


def test_default_root_path_shape() -> None:
	root = _default_root()
	expected = Path(user_data_path("datally"))
	assert root == expected


def test_catalog_init_resolves_default_and_explicit_path() -> None:
	default_catalog = Catalog()
	assert default_catalog.path == _default_root()

	explicit_catalog = Catalog(path="~/my-catalog")
	assert explicit_catalog.path == Path("~/my-catalog").expanduser()

