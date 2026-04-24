from __future__ import annotations

import csv
import hashlib
import json
import re
import shutil
import sqlite3
import tomllib
import warnings
from dataclasses import dataclass, field
from datetime import datetime, timezone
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

	def _init_db(self) -> None:
		with self._connect() as conn:
			conn.execute("PRAGMA foreign_keys = ON")
			conn.executescript(
				"""
				CREATE TABLE IF NOT EXISTS datasets (
					id INTEGER PRIMARY KEY,
					slug TEXT,
					status TEXT NOT NULL,
					title TEXT,
					provider TEXT,
					source_url TEXT,
					license_name TEXT,
					local_path TEXT,
					checksum TEXT,
					format TEXT,
					created_at TEXT,
					fixed_at TEXT,
					preview_json TEXT
				);

				CREATE TABLE IF NOT EXISTS attachments (
					id INTEGER PRIMARY KEY,
					dataset_id INTEGER NOT NULL,
					path TEXT NOT NULL,
					kind TEXT,
					title TEXT,
					mime_type TEXT,
					checksum TEXT,
					notes TEXT,
					FOREIGN KEY(dataset_id) REFERENCES datasets(id)
				);
				"""
			)


	def attach(self, filepath: str | Path) -> int:
		"""Attach a file to the catalog and return the new dataset id."""
		p = Path(filepath).expanduser().resolve()
		if not p.is_file():
			raise FileNotFoundError(f"No such file: {p}")

		self._init_db()
		fmt = _detect_format(p)
		cksum = _file_checksum(p)
		now = datetime.now(timezone.utc).isoformat()
		preview_json = _compute_preview(p, fmt)

		with self._connect() as conn:
			cur = conn.execute(
				"""
				INSERT INTO datasets (status, local_path, checksum, format, created_at, preview_json)
				VALUES (?, ?, ?, ?, ?, ?)
				""",
				("attached", str(p), cksum, fmt, now, preview_json),
			)
			return cur.lastrowid  # type: ignore[return-value]

	def get(self, slug: str) -> dict:
		"""Return metadata for a fixed dataset by slug."""
		with self._connect() as conn:
			row = conn.execute(
				"SELECT * FROM datasets WHERE slug = ? AND status = 'fixed'",
				(slug,),
			).fetchone()
		if row is None:
			raise KeyError(f"No fixed dataset with slug {slug!r}")
		return dict(row)

	def attachments(self, dataset_id: int) -> list[dict]:
		"""Return attachments for a dataset."""
		with self._connect() as conn:
			row = conn.execute(
				"SELECT id FROM datasets WHERE id = ?", (dataset_id,)
			).fetchone()
		if row is None:
			raise KeyError(f"No dataset with id {dataset_id}")
		with self._connect() as conn:
			rows = conn.execute(
				"SELECT * FROM attachments WHERE dataset_id = ?", (dataset_id,)
			).fetchall()
		return [dict(r) for r in rows]

	def purge(self, slug: str) -> None:
		"""Delete a fixed dataset package: files, attachments, and DB records."""
		info = self.get(slug)
		dataset_id = info["id"]
		provider = info["provider"] or self._DEFAULT_PROVIDER

		# Remove package directory
		pkg_dir = self.path / provider / slug
		if pkg_dir.exists():
			shutil.rmtree(pkg_dir)

		with self._connect() as conn:
			conn.execute("DELETE FROM attachments WHERE dataset_id = ?", (dataset_id,))
			conn.execute("DELETE FROM datasets WHERE id = ?", (dataset_id,))

	def drop(self, dataset_id: int, *, delete_file: bool = False) -> None:
		"""Remove an attached dataset record. Optionally delete the source file."""
		with self._connect() as conn:
			row = conn.execute(
				"SELECT * FROM datasets WHERE id = ?", (dataset_id,)
			).fetchone()

		if row is None:
			raise KeyError(f"No dataset with id {dataset_id}")
		if row["status"] != "attached":
			raise ValueError(f"Dataset {dataset_id} is not in 'attached' status; use purge for fixed datasets")

		if delete_file:
			p = Path(row["local_path"])
			if p.exists():
				p.unlink()

		with self._connect() as conn:
			conn.execute("DELETE FROM datasets WHERE id = ?", (dataset_id,))

	def list(self) -> list[dict]:
		"""Return all fixed datasets."""
		with self._connect() as conn:
			rows = conn.execute(
				"SELECT * FROM datasets WHERE status = 'fixed' ORDER BY slug"
			).fetchall()
		return [dict(r) for r in rows]

	def show(self, slug: str) -> dict:
		"""Return full metadata for a fixed dataset, including attachments."""
		info = self.get(slug)
		with self._connect() as conn:
			rows = conn.execute(
				"SELECT * FROM attachments WHERE dataset_id = ?", (info["id"],)
			).fetchall()
		info["attachments"] = [dict(r) for r in rows]
		return info

	def inspect(self, dataset_id: int) -> dict:
		"""Return metadata for a dataset."""
		with self._connect() as conn:
			row = conn.execute(
				"SELECT * FROM datasets WHERE id = ?", (dataset_id,)
			).fetchone()
		if row is None:
			raise KeyError(f"No dataset with id {dataset_id}")
		return dict(row)


	def preview(self, dataset_id: int, *, max_rows: int = 20) -> dict | None:
		"""Return the stored preview for a dataset, or None if unavailable."""
		with self._connect() as conn:
			row = conn.execute(
				"SELECT preview_json FROM datasets WHERE id = ?", (dataset_id,)
			).fetchone()
		if row is None:
			raise KeyError(f"No dataset with id {dataset_id}")
		if row["preview_json"] is None:
			return None
		preview = json.loads(row["preview_json"])
		return {
			"columns": preview["columns"],
			"rows": preview["rows"][:max_rows],
		}


	_DEFAULT_PROVIDER = "_uncategorized"

	def fix(
		self,
		dataset_id: int,
		*,
		slug: str,
		provider: str | None = None,
		attachments: list[str | Path] | None = None,
	) -> int:
		"""Fix an attached dataset: validate slug, copy file, update record."""
		_validate_slug(slug)
		provider = provider or self._DEFAULT_PROVIDER

		with self._connect() as conn:
			row = conn.execute(
				"SELECT * FROM datasets WHERE id = ?", (dataset_id,)
			).fetchone()

		if row is None:
			raise KeyError(f"No dataset with id {dataset_id}")
		if row["status"] != "attached":
			raise ValueError(f"Dataset {dataset_id} is not in 'attached' status")

		source = Path(row["local_path"])
		pkg_dir = self.path / provider / slug
		dest_dir = pkg_dir / "data"
		dest_dir.mkdir(parents=True, exist_ok=True)
		dest = dest_dir / source.name
		shutil.copy2(source, dest)

		now = datetime.now(timezone.utc).isoformat()
		with self._connect() as conn:
			conn.execute(
				"""
				UPDATE datasets
				SET slug = ?, status = 'fixed', local_path = ?, fixed_at = ?,
				    provider = ?
				WHERE id = ?
				""",
				(slug, str(dest), now, provider, dataset_id),
			)

			if attachments:
				att_dir = pkg_dir / "attachments"
				att_dir.mkdir(parents=True, exist_ok=True)
				for att_path in attachments:
					att = Path(att_path).expanduser().resolve()
					if not att.is_file():
						raise FileNotFoundError(f"Attachment not found: {att}")
					att_dest = att_dir / att.name
					shutil.copy2(att, att_dest)
					conn.execute(
						"""
						INSERT INTO attachments (dataset_id, path, kind)
						VALUES (?, ?, ?)
						""",
						(dataset_id, str(att_dest), "other"),
					)

		return dataset_id


_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def _validate_slug(slug: str) -> str:
	"""Return the slug if valid, otherwise raise ValueError."""
	if not _SLUG_RE.match(slug):
		raise ValueError(
			f"Invalid slug {slug!r}: must be lowercase alphanumeric separated by hyphens"
		)
	return slug


def _compute_preview(path: Path, fmt: str | None, max_rows: int = 20) -> str | None:
	"""Read the first rows of a file and return a JSON string, or None."""
	if fmt not in ("csv", "tsv"):
		return None
	delimiter = "\t" if fmt == "tsv" else ","
	with path.open(newline="", encoding="utf-8") as f:
		reader = csv.reader(f, delimiter=delimiter)
		header = next(reader, None)
		if header is None:
			return None
		rows = []
		for row in reader:
			rows.append(row)
			if len(rows) >= max_rows:
				break
	return json.dumps({"columns": header, "rows": rows})


def _file_checksum(path: Path) -> str:
	"""Return the SHA-256 hex digest of a file."""
	h = hashlib.sha256()
	with path.open("rb") as f:
		for chunk in iter(lambda: f.read(8192), b""):
			h.update(chunk)
	return h.hexdigest()


_SUPPORTED_FORMATS = {"csv", "tsv", "xlsx", "xls", "xlsb", "dta"}


def _detect_format(filename: str | Path) -> str | None:
    """Return a normalised format string based on the file extension, or None."""
    suffix = Path(filename).suffix.lower().lstrip(".")
    return suffix if suffix in _SUPPORTED_FORMATS else None


def catalog(path: str | Path | None = None) -> Catalog:
	"""Return a catalog instance for the given path."""
	return Catalog(path=path)

