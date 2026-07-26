# System Description — MORT_200 WHO ETL

This project is a small ETL (Extract → Transform → Load) pipeline. It pulls child mortality data from the WHO Global Health Observatory, cleans it, checks it for problems, and stores it in a local PostgreSQL database so Tableau can visualize it.

**Indicator:** `MORT_200` — Deaths per 1 000 live births  
**Slice used:** country-level rows for age group `AGEGROUP_YEARS0-4` (under 5 years), broken down by child cause codes

---

## Big picture

```text
WHO GHO API  →  Extract  →  local JSON cache
                              ↓
                         raw table (PostgreSQL)
                              ↓
                    Transform + Validate
                              ↓
                       cleaned table
                              ↓
                    Tableau view  →  Tableau Public
```

Think of it as three jobs:

1. **Get the data** from WHO (and keep a copy on disk).
2. **Clean and check** the data before trusting it.
3. **Store** both the original and the cleaned versions in PostgreSQL.

---

## Components

### 1. Configuration — `src/config.py`

Holds settings used everywhere else:

- API URL and indicator code (`MORT_200`)
- Which rows to keep (countries only, under-5 age group)
- Valid value range for rates (`0` to `1000`)
- Retry/timeout settings
- Paths for the raw JSON cache
- Database connection details read from `.env` (never hardcoded passwords)

### 2. Extract — `src/extract.py`

Downloads data from:

`https://ghoapi.azureedge.net/api/MORT_200`

What it does:

- Calls the API with filters for country + under-5 rows
- Pages through results (`$top` / `$skip`)
- Retries up to 3 times with waits of 1s, then 2s, then 4s if the network fails
- Saves the full response to `data/raw/mort_200.json`

**Resume:** if that JSON file already exists, the next run reuses it instead of downloading again (unless you pass `--force-extract`).

**Incremental load:** if PostgreSQL already has cleaned data, the pipeline asks for years *after* the latest year already stored, then merges new rows into the cache.

### 3. Transform — `src/transform.py`

Turns raw API JSON into a simple table:

| Cleaned column | Comes from |
|---|---|
| `record_id` | `Id` |
| `country_code` | `SpatialDim` |
| `region` | `ParentLocation` |
| `year` | `TimeDim` |
| `age_group` | `Dim1` |
| `cause_code` | `Dim2` |
| `value` | `NumericValue` |
| `extracted_at` | pipeline timestamp |

Also:

- Drops regional/global aggregates (keeps real countries only)
- Keeps only under-5 (`AGEGROUP_YEARS0-4`) rows
- Removes duplicate `record_id`s

### 4. Validate — `src/validate.py`

Checks each row *before* it goes into the cleaned table:

- Required fields must not be empty (`country_code`, `year`, `value`)
- `value` must be numeric
- `year` must be a valid number
- `value` must be between 0 and 1000 (deaths per 1 000 live births)

Returns two results: **good rows** (kept) and **issue rows** (flagged/dropped with a reason).

### 5. Load — `src/load.py`

Writes to PostgreSQL using two layers (like a real data team):

| Layer | Table / view | Purpose |
|---|---|---|
| Raw | `raw_mort_200` | Untouched API JSON (`JSONB`) — safety net |
| Cleaned | `cleaned_mort_200` | Validated, renamed rows for analysis |
| Tableau | `v_mort_200_tableau` | Simple view Tableau connects to |

Cleaned loads use `ON CONFLICT (record_id) DO UPDATE`, so re-running the script does not create duplicate keys or crash.

Schema is defined in `sql/schema.sql` and applied automatically when the pipeline starts.

### 6. Pipeline orchestrator — `src/pipeline.py`

The main entry point. It runs the steps in order:

1. Connect to the database and apply schema  
2. Read `MAX(year)` from cleaned data (for incremental mode)  
3. Extract (API or cache)  
4. Load raw JSON  
5. Transform  
6. Validate  
7. Upsert cleaned rows  

Logging uses Python’s `logging` module (INFO / WARNING / ERROR with timestamps), not `print()`.

Useful flags:

- `--force-extract` — ignore cache and download again  
- `--skip-db` — run extract/transform/validate without PostgreSQL (useful for testing)

### 7. Secrets — `.env` + `.gitignore`

Database password and connection settings live in `.env`.  
`.gitignore` blocks `.env`, `venv/`, `__pycache__/`, and `data/` from being committed.

### 8. Tests — `tests/`

Automated checks with pytest:

- Transform filters and renames correctly  
- Missing / out-of-range / non-numeric values are handled  
- Cache resume and incremental extract behaviour  

Run with: `pytest -q`

### 9. Visualization — Tableau (manual step)

After cleaned data is in PostgreSQL:

1. Connect Tableau to `v_mort_200_tableau`
2. Build at least 3 charts (map, trend, bar comparison)
3. Add an interactive filter (year or country)
4. Publish to **Tableau Public** and put the link in the README / report

---

## How a normal run works

1. You create database `who_etl` and fill `.env`.
2. You run: `python -m src.pipeline`
3. The script downloads (or reuses) ~49k under-5 country rows for `MORT_200`.
4. Raw JSON is stored in `raw_mort_200`.
5. Cleaned rows are validated and upserted into `cleaned_mort_200`.
6. You open Tableau on view `v_mort_200_tableau`.

If the script stops after download but before load, run it again: it will reuse `data/raw/mort_200.json` and continue.

If you run it again later when new years exist upstream, it only requests years after the latest year already in PostgreSQL.

---

## Edge cases handled

| Situation | Behaviour |
|---|---|
| API timeout / temporary outage | Retry 1s → 2s → 4s, then clear error |
| Zero rows returned | Warning and clean exit (nothing loaded) |
| Regional codes (`GLOBAL`, `AFR`, etc.) | Excluded — only `COUNTRY` rows kept |
| Bad / missing / out-of-range values | Dropped with validation warnings in the log |
| Database connection failure | Error logged; pipeline stops |
| Re-run of the same data | Upsert updates existing `record_id`s — no duplicate crash |

---

## Project map

```text
.
├── description.md          ← this file
├── README.md               ← setup + data dictionary + submission notes
├── REPORT.md               ← full written report (export to PDF for submission)
├── .env.example
├── .gitignore
├── requirements.txt
├── pytest.ini
├── sql/schema.sql
├── src/
│   ├── config.py
│   ├── extract.py
│   ├── transform.py
│   ├── validate.py
│   ├── load.py
│   └── pipeline.py
└── tests/
    ├── test_extract.py
    ├── test_transform.py
    └── test_validate.py
```
