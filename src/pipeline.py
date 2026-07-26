"""Orchestrate the MORT_200 ETL pipeline."""

from __future__ import annotations

import argparse
import logging
import sys

from src.extract import ExtractError, extract
from src.load import (
    LoadError,
    apply_schema,
    get_connection,
    get_max_cleaned_year,
    load_cleaned,
    load_raw,
)
from src.transform import transform
from src.validate import summarize_issues, validate

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("pipeline")


def run(force_extract: bool = False, skip_db: bool = False) -> int:
    """
    Run extract → raw load → transform → validate → cleaned load.

    Returns process exit code (0 success, 1 failure).
    """
    min_year: int | None = None

    try:
        if not skip_db:
            with get_connection() as conn:
                apply_schema(conn)
                if not force_extract:
                    min_year = get_max_cleaned_year(conn)
                    if min_year is not None:
                        logger.info(
                            "Incremental mode: fetching years after %s",
                            min_year,
                        )

        # Resume: use local cache unless forced; incremental year applies on API fetch
        rows = extract(min_year=min_year, force=force_extract)

        if not rows:
            logger.warning(
                "API/cache returned zero rows for this request — nothing to load"
            )
            return 0

        if not skip_db:
            with get_connection() as conn:
                load_raw(rows, conn=conn)

                cleaned = transform(rows)
                good, issues = validate(cleaned)
                summary = summarize_issues(issues)
                if summary["total"]:
                    logger.warning("Dropped/flagged rows: %s", summary)

                if good.empty:
                    logger.warning("No valid rows after validation — cleaned load skipped")
                    return 0

                loaded = load_cleaned(good, conn=conn)
                logger.info("Pipeline complete: %s cleaned rows loaded", loaded)
        else:
            cleaned = transform(rows)
            good, issues = validate(cleaned)
            logger.info(
                "Skip-DB mode: %s raw, %s good, %s issues",
                len(rows),
                len(good),
                len(issues),
            )

        return 0

    except ExtractError as exc:
        logger.error("Extract failed: %s", exc)
        return 1
    except LoadError as exc:
        logger.error("Load failed: %s", exc)
        return 1
    except Exception as exc:  # noqa: BLE001 - top-level pipeline guard
        logger.error("Unexpected pipeline error: %s", exc, exc_info=True)
        return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="WHO GHO MORT_200 ETL pipeline")
    parser.add_argument(
        "--force-extract",
        action="store_true",
        help="Ignore local raw cache and re-download from the API",
    )
    parser.add_argument(
        "--skip-db",
        action="store_true",
        help="Run extract/transform/validate without PostgreSQL (smoke/debug)",
    )
    args = parser.parse_args(argv)
    return run(force_extract=args.force_extract, skip_db=args.skip_db)


if __name__ == "__main__":
    sys.exit(main())
