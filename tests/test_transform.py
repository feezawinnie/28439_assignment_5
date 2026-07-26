"""Tests for transform helpers."""

from __future__ import annotations

from src.transform import transform


def _row(**overrides):
    base = {
        "Id": 1,
        "IndicatorCode": "MORT_200",
        "SpatialDimType": "COUNTRY",
        "SpatialDim": "TZA",
        "ParentLocation": "Africa",
        "TimeDim": 2010,
        "Dim1": "AGEGROUP_YEARS0-4",
        "Dim2": "CHILDCAUSE_CH9",
        "NumericValue": 16.4,
        "Value": "16.4",
    }
    base.update(overrides)
    return base


def test_transform_renames_and_keeps_country_under5():
    df = transform([_row(), _row(Id=2, SpatialDim="KEN", NumericValue=20.0)])
    assert list(df.columns) == [
        "record_id",
        "country_code",
        "region",
        "year",
        "age_group",
        "cause_code",
        "value",
        "extracted_at",
    ]
    assert len(df) == 2
    assert set(df["country_code"]) == {"TZA", "KEN"}


def test_transform_drops_regional_aggregates():
    rows = [
        _row(Id=1),
        _row(Id=2, SpatialDimType="GLOBAL", SpatialDim="GLOBAL"),
        _row(Id=3, SpatialDimType="MGHEREG", SpatialDim="AFR"),
    ]
    df = transform(rows)
    assert len(df) == 1
    assert df.iloc[0]["country_code"] == "TZA"


def test_transform_filters_non_under5_age_groups():
    rows = [
        _row(Id=1),
        _row(Id=2, Dim1="AGEGROUP_DAYS0-27"),
    ]
    df = transform(rows)
    assert len(df) == 1
    assert df.iloc[0]["age_group"] == "AGEGROUP_YEARS0-4"


def test_transform_deduplicates_record_id():
    rows = [_row(Id=10, NumericValue=1.0), _row(Id=10, NumericValue=99.0)]
    df = transform(rows)
    assert len(df) == 1
    assert df.iloc[0]["value"] == 1.0


def test_transform_empty_input():
    df = transform([])
    assert df.empty
    assert "country_code" in df.columns
