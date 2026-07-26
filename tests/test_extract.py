"""Tests for extract resume/cache behaviour (no live API)."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

from src.extract import extract, save_raw_cache


def test_extract_uses_cache_when_present(tmp_path: Path):
    cache = tmp_path / "mort_200.json"
    rows = [{"Id": 1, "SpatialDim": "TZA", "TimeDim": 2010}]
    save_raw_cache(rows, cache)

    with patch("src.extract.fetch_from_api") as mock_fetch:
        result = extract(min_year=None, force=False, cache_path=cache)
        mock_fetch.assert_not_called()

    assert result == rows


def test_extract_fetches_when_forced(tmp_path: Path):
    cache = tmp_path / "mort_200.json"
    save_raw_cache([{"Id": 1}], cache)
    fresh = [{"Id": 2, "TimeDim": 2020}]

    with patch("src.extract.fetch_from_api", return_value=fresh) as mock_fetch:
        result = extract(min_year=None, force=True, cache_path=cache)
        mock_fetch.assert_called_once()

    assert result == fresh
    assert json.loads(cache.read_text(encoding="utf-8")) == fresh


def test_extract_incremental_bypasses_full_cache(tmp_path: Path):
    cache = tmp_path / "mort_200.json"
    save_raw_cache([{"Id": 1, "TimeDim": 2010}], cache)
    new_rows = [{"Id": 2, "TimeDim": 2021}]

    with patch("src.extract.fetch_from_api", return_value=new_rows) as mock_fetch:
        result = extract(min_year=2020, force=False, cache_path=cache)
        mock_fetch.assert_called_once_with(min_year=2020)

    assert result == new_rows
    merged = json.loads(cache.read_text(encoding="utf-8"))
    assert {r["Id"] for r in merged} == {1, 2}
