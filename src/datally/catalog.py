from __future__ import annotations

import sqlite3
import tomllib
import warnings
from dataclasses import dataclass, field
from pathlib import Path

from platformdirs import user_config_path, user_data_path


@dataclass
class _Config:
	default_catalog: str = "default"
	search_paths: list[Path] = field(default_factory=list)


def _config_path() -> Path:
	return Path(user_config_path("datally")) / "config.toml"


def _read_config(config_path: Path | None = None) -> _Config:
	cp = config_path or _config_path()
	if not cp.exists():
		return _Config()
	with cp.open("rb") as f:
		data = tomllib.load(f)
	return _Config(
		default_catalog=data.get("default_catalog", "default"),
		search_paths=[Path(p).expanduser() for p in data.get("search_paths", [])],
	)


@dataclass(frozen=True)
class _CatalogEntry:
	name: str
	path: Path
	root: Path


def _list_catalogs(roots: list[Path]) -> list[_CatalogEntry]:
	"""Scan each root one level deep for directories containing catalog.db."""
	entries: list[_CatalogEntry] = []
	for root in roots:
		try:
			children = list(root.iterdir())
		except OSError:
			warnings.warn(f"datally: cannot read search path {root}", stacklevel=2)
			continue
		for child in sorted(children):
			if not child.is_dir() or child.is_symlink():
				continue
			if (child / "catalog.db").exists():
				entries.append(_CatalogEntry(name=child.name, path=child, root=root))
	return entries


def _default_root() -> Path:
	return Path(user_data_path("datally"))


class Catalog:
	"""Minimal catalog shell; behavior will be added incrementally."""

	def __init__(self, path: str | Path | None = None) -> None:
		if path is not None:
			self.path = Path(path).expanduser()
			return

		cfg = _read_config()
		roots = cfg.search_paths or [_default_root()]
		selected_root = roots[0]
		for root in roots:
			try:
				root.mkdir(parents=True, exist_ok=True)
				probe = root / ".datally-write-check"
				probe.touch(exist_ok=False)
				probe.unlink()
				selected_root = root
				break
			except OSError:
				continue

		self.path = selected_root / cfg.default_catalog

	def _connect(self) -> sqlite3.Connection:
		self.path.mkdir(parents=True, exist_ok=True)
		conn = sqlite3.connect(self.path / "catalog.db")
		conn.row_factory = sqlite3.Row
		return conn


def catalog(path: str | Path | None = None) -> Catalog:
	"""Return a catalog instance for the given path."""
	return Catalog(path=path)

