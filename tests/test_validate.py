"""Tests for validation rules."""

from __future__ import annotations

import pandas as pd

from src.validate import summarize_issues, validate


def _frame(rows):
    return pd.DataFrame(rows)


def test_missing_value_is_dropped():
    df = _frame(
        [
            {
                "record_id": 1,
                "country_code": "TZA",
                "region": "Africa",
                "year": 2010,
                "age_group": "AGEGROUP_YEARS0-4",
                "cause_code": "CHILDCAUSE_CH9",
                "value": None,
            },
            {
                "record_id": 2,
                "country_code": "KEN",
                "region": "Africa",
                "year": 2011,
                "age_group": "AGEGROUP_YEARS0-4",
                "cause_code": "CHILDCAUSE_CH9",
                "value": 12.5,
            },
        ]
    )
    good, issues = validate(df)
    assert len(good) == 1
    assert good.iloc[0]["record_id"] == 2
    assert len(issues) == 1
    assert issues.iloc[0]["issue"] == "missing_required_value"


def test_out_of_range_value_is_flagged():
    df = _frame(
        [
            {
                "record_id": 1,
                "country_code": "TZA",
                "region": "Africa",
                "year": 2010,
                "age_group": "AGEGROUP_YEARS0-4",
                "cause_code": "CHILDCAUSE_CH9",
                "value": 1500.0,
            },
            {
                "record_id": 2,
                "country_code": "KEN",
                "region": "Africa",
                "year": 2011,
                "age_group": "AGEGROUP_YEARS0-4",
                "cause_code": "CHILDCAUSE_CH9",
                "value": -1.0,
            },
        ]
    )
    good, issues = validate(df)
    assert good.empty
    assert len(issues) == 2
    assert set(issues["issue"]) == {"value_out_of_range"}


def test_normal_row_passes_unchanged():
    df = _frame(
        [
            {
                "record_id": 42,
                "country_code": "UGA",
                "region": "Africa",
                "year": 2015,
                "age_group": "AGEGROUP_YEARS0-4",
                "cause_code": "CHILDCAUSE_CH9",
                "value": 18.25,
            }
        ]
    )
    good, issues = validate(df)
    assert issues.empty
    assert len(good) == 1
    assert good.iloc[0]["record_id"] == 42
    assert good.iloc[0]["country_code"] == "UGA"
    assert good.iloc[0]["year"] == 2015
    assert float(good.iloc[0]["value"]) == 18.25


def test_non_numeric_value_flagged():
    df = _frame(
        [
            {
                "record_id": 1,
                "country_code": "TZA",
                "region": "Africa",
                "year": 2010,
                "age_group": "AGEGROUP_YEARS0-4",
                "cause_code": "CHILDCAUSE_CH9",
                "value": "not-a-number",
            }
        ]
    )
    good, issues = validate(df)
    assert good.empty
    assert issues.iloc[0]["issue"] == "non_numeric_value"


def test_summarize_issues():
    df = _frame(
        [
            {
                "record_id": 1,
                "country_code": None,
                "region": "Africa",
                "year": 2010,
                "age_group": "AGEGROUP_YEARS0-4",
                "cause_code": "CHILDCAUSE_CH9",
                "value": 10.0,
            }
        ]
    )
    _, issues = validate(df)
    summary = summarize_issues(issues)
    assert summary["total"] == 1
    assert "missing_required_value" in summary["by_issue"]
