"""Extract MORT_200 data from the WHO GHO OData API."""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import requests

from src.config import (
    AGE_GROUP_DIM,
    API_URL,
    PAGE_SIZE,
    RAW_CACHE_FILE,
    REQUEST_TIMEOUT_SECONDS,
    RETRY_ATTEMPTS,
    RETRY_DELAYS_SECONDS,
    SPATIAL_DIM_TYPE,
)

logger = logging.getLogger(__name__)


class ExtractError(Exception):
    """Raised when extraction fails after all retries."""


def _build_filter(min_year: int | None) -> str:
    parts = [
        f"SpatialDimType eq '{SPATIAL_DIM_TYPE}'",
        f"Dim1 eq '{AGE_GROUP_DIM}'",
    ]
    if min_year is not None:
        parts.append(f"TimeDim gt {int(min_year)}")
    return " and ".join(parts)


def _request_with_retries(url: str) -> dict[str, Any]:
    last_error: Exception | None = None
    for attempt in range(RETRY_ATTEMPTS):
        try:
            logger.info("API request attempt %s/%s", attempt + 1, RETRY_ATTEMPTS)
            response = requests.get(
                url,
                timeout=REQUEST_TIMEOUT_SECONDS,
                headers={"Accept": "application/json"},
            )
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, ValueError) as exc:
            last_error = exc
            delay = RETRY_DELAYS_SECONDS[min(attempt, len(RETRY_DELAYS_SECONDS) - 1)]
            logger.warning(
                "API request failed (%s). Retrying in %ss...",
                exc,
                delay,
            )
            if attempt < RETRY_ATTEMPTS - 1:
                time.sleep(delay)

    message = f"API unreachable or failed after {RETRY_ATTEMPTS} attempts: {last_error}"
    logger.error(message)
    raise ExtractError(message) from last_error


def fetch_from_api(min_year: int | None = None) -> list[dict[str, Any]]:
    """Paginate the GHO API for the configured indicator slice."""
    filter_expr = _build_filter(min_year)
    rows: list[dict[str, Any]] = []
    skip = 0

    while True:
        params = {
            "$filter": filter_expr,
            "$top": str(PAGE_SIZE),
            "$skip": str(skip),
            "$count": "true",
        }
        url = f"{API_URL}?{urlencode(params)}"
        payload = _request_with_retries(url)
        batch = payload.get("value") or []
        rows.extend(batch)
        total = payload.get("@odata.count")
        logger.info(
            "Fetched %s rows (skip=%s%s)",
            len(batch),
            skip,
            f", total={total}" if total is not None else "",
        )
        if not batch or len(batch) < PAGE_SIZE:
            break
        skip += PAGE_SIZE

    logger.info("Extract complete: %s rows", len(rows))
    return rows


def save_raw_cache(rows: list[dict[str, Any]], path: Path = RAW_CACHE_FILE) -> Path:
    """Persist raw API rows to a local JSON file for resume support."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    logger.info("Saved raw cache to %s (%s rows)", path, len(rows))
    return path


def load_raw_cache(path: Path = RAW_CACHE_FILE) -> list[dict[str, Any]]:
    """Load previously saved raw API rows from disk."""
    if not path.exists():
        raise FileNotFoundError(f"Raw cache not found: {path}")
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list):
        raise ValueError(f"Raw cache must be a JSON list: {path}")
    logger.info("Loaded raw cache from %s (%s rows)", path, len(rows))
    return rows


def extract(
    min_year: int | None = None,
    force: bool = False,
    cache_path: Path = RAW_CACHE_FILE,
) -> list[dict[str, Any]]:
    """
    Extract indicator data with local resume cache and incremental support.

    Resume: if a local cache exists, force is False, and min_year is None
    (nothing loaded yet / full historical pull), reuse the cache so a crash
    after extract does not require re-downloading.

    Incremental: when min_year is set (MAX(year) already in PostgreSQL),
    always call the API for TimeDim gt min_year, then merge into the cache.
    """
    use_cache_only = cache_path.exists() and not force and min_year is None
    if use_cache_only:
        logger.info("Using existing raw cache (pass --force-extract to refresh)")
        return load_raw_cache(cache_path)

    rows = fetch_from_api(min_year=min_year)

    if min_year is not None and cache_path.exists():
        existing = load_raw_cache(cache_path)
        by_id = {r.get("Id"): r for r in existing if isinstance(r, dict)}
        for row in rows:
            by_id[row.get("Id")] = row
        merged = list(by_id.values())
        save_raw_cache(merged, cache_path)
        logger.info(
            "Incremental fetch: %s new/updated rows; cache now %s rows",
            len(rows),
            len(merged),
        )
        return rows

    save_raw_cache(rows, cache_path)
    return rows
