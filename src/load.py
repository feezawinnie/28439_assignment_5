"""Load raw and cleaned MORT_200 data into PostgreSQL."""

from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Any, Iterator

import pandas as pd
import psycopg2
from psycopg2.extras import execute_batch, Json

from src.config import ROOT_DIR, db_config

logger = logging.getLogger(__name__)

SCHEMA_PATH = ROOT_DIR / "sql" / "schema.sql"


class LoadError(Exception):
    """Raised when database load operations fail."""


@contextmanager
def get_connection() -> Iterator[Any]:
    """Open a PostgreSQL connection using .env settings."""
    cfg = db_config()
    try:
        conn = psycopg2.connect(**cfg)
    except psycopg2.Error as exc:
        logger.error("Database connection failed: %s", exc)
        raise LoadError(f"Database connection failed: {exc}") from exc
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def apply_schema(conn: Any | None = None) -> None:
    """Create raw/cleaned tables and Tableau view if missing."""
    sql = SCHEMA_PATH.read_text(encoding="utf-8")

    def _run(c: Any) -> None:
        with c.cursor() as cur:
            cur.execute(sql)
        logger.info("Applied schema from %s", SCHEMA_PATH)

    if conn is not None:
        _run(conn)
        return
    with get_connection() as c:
        _run(c)


def get_max_cleaned_year(conn: Any | None = None) -> int | None:
    """Return MAX(year) from cleaned_mort_200, or None if empty/missing."""

    def _query(c: Any) -> int | None:
        with c.cursor() as cur:
            try:
                cur.execute("SELECT MAX(year) FROM cleaned_mort_200")
            except psycopg2.Error:
                c.rollback()
                return None
            row = cur.fetchone()
            return int(row[0]) if row and row[0] is not None else None

    if conn is not None:
        return _query(conn)
    with get_connection() as c:
        return _query(c)


def load_raw(rows: list[dict[str, Any]], conn: Any | None = None) -> int:
    """
    Store untouched API rows in raw_mort_200 as JSONB.

    Safe to re-run: inserts a new snapshot batch (audit/safety net),
    does not duplicate cleaned analytical rows.
    """
    if not rows:
        logger.warning("No raw rows to load")
        return 0

    def _insert(c: Any) -> int:
        records = [(Json(row),) for row in rows]
        with c.cursor() as cur:
            execute_batch(
                cur,
                "INSERT INTO raw_mort_200 (payload) VALUES (%s)",
                records,
                page_size=500,
            )
        logger.info("Loaded %s rows into raw_mort_200", len(records))
        return len(records)

    try:
        if conn is not None:
            return _insert(conn)
        with get_connection() as c:
            return _insert(c)
    except psycopg2.Error as exc:
        logger.error("Failed loading raw table: %s", exc)
        raise LoadError(f"Failed loading raw table: {exc}") from exc


def load_cleaned(df: pd.DataFrame, conn: Any | None = None) -> int:
    """Upsert validated rows into cleaned_mort_200 (idempotent re-runs)."""
    if df.empty:
        logger.warning("No cleaned rows to load")
        return 0

    cols = [
        "record_id",
        "country_code",
        "region",
        "year",
        "age_group",
        "cause_code",
        "value",
        "extracted_at",
    ]
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise LoadError(f"cleaned DataFrame missing columns: {missing}")

    records = []
    for row in df[cols].itertuples(index=False, name=None):
        records.append(row)

    sql = """
        INSERT INTO cleaned_mort_200 (
            record_id, country_code, region, year,
            age_group, cause_code, value, extracted_at
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s
        )
        ON CONFLICT (record_id) DO UPDATE SET
            country_code = EXCLUDED.country_code,
            region = EXCLUDED.region,
            year = EXCLUDED.year,
            age_group = EXCLUDED.age_group,
            cause_code = EXCLUDED.cause_code,
            value = EXCLUDED.value,
            extracted_at = EXCLUDED.extracted_at
    """

    def _upsert(c: Any) -> int:
        with c.cursor() as cur:
            execute_batch(cur, sql, records, page_size=500)
        logger.info("Upserted %s rows into cleaned_mort_200", len(records))
        return len(records)

    try:
        if conn is not None:
            return _upsert(conn)
        with get_connection() as c:
            return _upsert(c)
    except psycopg2.Error as exc:
        logger.error("Failed loading cleaned table: %s", exc)
        raise LoadError(f"Failed loading cleaned table: {exc}") from exc
