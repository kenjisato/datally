from __future__ import annotations

from pathlib import Path

from datally.catalog import _default_root
from platformdirs import user_data_path


def test_default_root_path_shape() -> None:
	root = _default_root()
	expected = Path(user_data_path("datally"))
	assert root == expected

