from __future__ import annotations

from pathlib import Path

from platformdirs import user_config_path, user_data_path


def _config_path() -> Path:
	return Path(user_config_path("datally")) / "config.toml"


def _default_root() -> Path:
	return Path(user_data_path("datally"))


class Catalog:
	"""Minimal catalog shell; behavior will be added incrementally."""

	def __init__(self, path: str | Path | None = None) -> None:
		self.path = Path(path).expanduser() if path else _default_root()


def catalog(path: str | Path | None = None) -> Catalog:
	"""Return a catalog instance for the given path."""
	return Catalog(path=path)

