from __future__ import annotations

from pathlib import Path

from platformdirs import user_data_path


def _default_root() -> Path:
	return Path(user_data_path("datally"))


class Catalog:
	"""Minimal catalog shell; behavior will be added incrementally."""

	def __init__(self, path: str | Path | None = None) -> None:
		self.path = Path(path).expanduser() if path else None


def catalog(path: str | Path | None = None) -> Catalog:
	"""Return a catalog instance for the given path."""
	return Catalog(path=path)

