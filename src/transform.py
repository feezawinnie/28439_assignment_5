"""Transform raw WHO GHO rows into a cleaned tabular shape."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

import pandas as pd

from src.config import AGE_GROUP_DIM, SPATIAL_DIM_TYPE

logger = logging.getLogger(__name__)

COLUMN_MAP = {
    "Id": "record_id",
    "SpatialDim": "country_code",
    "ParentLocation": "region",
    "TimeDim": "year",
    "Dim1": "age_group",
    "Dim2": "cause_code",
    "NumericValue": "value",
}


def raw_rows_to_dataframe(rows: list[dict[str, Any]]) -> pd.DataFrame:
    """Convert raw API dicts to a DataFrame."""
    if not rows:
        return pd.DataFrame(columns=list(COLUMN_MAP.keys()))
    return pd.DataFrame(rows)


def transform(rows: list[dict[str, Any]]) -> pd.DataFrame:
    """
    Filter to country + under-5 slice, rename columns, and drop obvious junk.

    Missing / invalid values are left for validate() so tests can assert
    validation behaviour separately; duplicates on record_id are removed here.
    """
    df = raw_rows_to_dataframe(rows)
    if df.empty:
        logger.warning("Transform received zero rows")
        return pd.DataFrame(columns=[*COLUMN_MAP.values(), "extracted_at"])

    before = len(df)
    if "SpatialDimType" in df.columns:
        df = df[df["SpatialDimType"] == SPATIAL_DIM_TYPE]
    if "Dim1" in df.columns:
        df = df[df["Dim1"] == AGE_GROUP_DIM]
    logger.info(
        "Filtered to %s/%s rows (COUNTRY + %s)",
        len(df),
        before,
        AGE_GROUP_DIM,
    )

    keep_src = [c for c in COLUMN_MAP if c in df.columns]
    df = df[keep_src].rename(columns=COLUMN_MAP)

    for col in COLUMN_MAP.values():
        if col not in df.columns:
            df[col] = pd.NA

    df = df.drop_duplicates(subset=["record_id"], keep="first")
    df["extracted_at"] = datetime.now(timezone.utc)
    logger.info("Transform produced %s rows", len(df))
    return df.reset_index(drop=True)
