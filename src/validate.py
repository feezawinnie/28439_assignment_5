"""Explicit data validation before loading cleaned rows."""

from __future__ import annotations

import logging
from typing import Any

import pandas as pd

from src.config import VALUE_MAX, VALUE_MIN

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS = ("country_code", "year", "value")


def validate(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Validate transformed rows.

    Returns:
        good_df: rows that pass all checks
        issues_df: rows that failed, with an ``issue`` column describing why
    """
    if df.empty:
        logger.warning("Validation received zero rows")
        empty_issues = df.copy()
        empty_issues["issue"] = pd.Series(dtype=str)
        return df.copy(), empty_issues

    working = df.copy()
    issue_frames: list[pd.DataFrame] = []

    # Missing required fields
    missing_mask = working[list(REQUIRED_COLUMNS)].isna().any(axis=1)
    if "country_code" in working.columns:
        missing_mask = missing_mask | (
            working["country_code"].astype(str).str.strip() == ""
        )
    if missing_mask.any():
        bad = working.loc[missing_mask].copy()
        bad["issue"] = "missing_required_value"
        issue_frames.append(bad)
        working = working.loc[~missing_mask]

    # Non-numeric value
    if not working.empty:
        numeric_values = pd.to_numeric(working["value"], errors="coerce")
        non_numeric_mask = numeric_values.isna()
        if non_numeric_mask.any():
            bad = working.loc[non_numeric_mask].copy()
            bad["issue"] = "non_numeric_value"
            issue_frames.append(bad)
            working = working.loc[~non_numeric_mask]
            working = working.copy()
            working["value"] = pd.to_numeric(working["value"], errors="coerce")
        else:
            working = working.copy()
            working["value"] = numeric_values

    # Year must be integer-like
    if not working.empty:
        years = pd.to_numeric(working["year"], errors="coerce")
        bad_year_mask = years.isna()
        if bad_year_mask.any():
            bad = working.loc[bad_year_mask].copy()
            bad["issue"] = "invalid_year"
            issue_frames.append(bad)
            working = working.loc[~bad_year_mask].copy()
            working["year"] = years.loc[~bad_year_mask].astype(int)
        else:
            working = working.copy()
            working["year"] = years.astype(int)

    # Plausible range for deaths per 1 000 live births
    if not working.empty:
        out_of_range = (working["value"] < VALUE_MIN) | (working["value"] > VALUE_MAX)
        if out_of_range.any():
            bad = working.loc[out_of_range].copy()
            bad["issue"] = "value_out_of_range"
            issue_frames.append(bad)
            working = working.loc[~out_of_range]

    issues = (
        pd.concat(issue_frames, ignore_index=True)
        if issue_frames
        else working.iloc[0:0].copy().assign(issue=pd.Series(dtype=str))
    )

    logger.info(
        "Validation: %s good rows, %s flagged/dropped",
        len(working),
        len(issues),
    )
    if not issues.empty:
        counts = issues["issue"].value_counts().to_dict()
        logger.warning("Validation issues: %s", counts)

    return working.reset_index(drop=True), issues.reset_index(drop=True)


def summarize_issues(issues: pd.DataFrame) -> dict[str, Any]:
    """Return a small summary dict useful for logging/tests."""
    if issues.empty:
        return {"total": 0, "by_issue": {}}
    return {
        "total": int(len(issues)),
        "by_issue": issues["issue"].value_counts().to_dict(),
    }
