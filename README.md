# WHO GHO ETL Pipeline — Assignment 5

Individual ETL project that extracts public-health data from the WHO Global Health Observatory (GHO) OData API, cleans and validates it in Python, loads it into a local PostgreSQL database (raw + cleaned layers), and visualizes the result in Tableau.

**Indicator:** `MORT_200` — Deaths per 1 000 live births  
**Tableau Public dashboard:** [WHO Mortality Dashboard](https://public.tableau.com/app/profile/feeza.winnie/viz/WHO_Mort_FEEZA_WINNIE/Dashboard3)

Related docs:

- [description.md](description.md) — simple explanation of system components
- [REPORT.md](REPORT.md) — full written report (convert this file to PDF for submission)

---

## 1. Project description

This pipeline follows the same pattern used in class, applied independently to a different WHO indicator:

1. **Extract** data from `https://ghoapi.azureedge.net/api/MORT_200`
2. **Transform** and clean it (filter, rename, deduplicate)
3. **Validate** required fields, types, and plausible ranges
4. **Load** into PostgreSQL (`raw_mort_200` + `cleaned_mort_200`)
5. **Visualize** through Tableau using view `v_mort_200_tableau`

The cleaned slice keeps **country-level** rows for the **under-5** age group (`AGEGROUP_YEARS0-4`). Regional and global aggregates are excluded.

---

## 2. Tools used

| Tool | Role |
| --- | --- |
| Python 3 | ETL logic |
| `requests` | WHO API calls |
| `pandas` | cleaning / reshaping |
| `psycopg2` | PostgreSQL loading |
| `python-dotenv` | secrets from `.env` |
| `pytest` | automated tests |
| PostgreSQL | raw + cleaned storage |
| Tableau Public | dashboard and charts |

---

## 3. Setup and how to run

### 3.1 Create a virtual environment

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

### 3.2 Configure PostgreSQL secrets

1. Make sure local PostgreSQL is running.
2. Create the database:

```sql
CREATE DATABASE who_etl;
```

3. Copy the example env file and set your password:

```bash
copy .env.example .env
```

```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=who_etl
DB_USER=postgres
DB_PASSWORD=your_password_here
```

Do **not** commit `.env`. It is listed in `.gitignore` together with `venv/`, `__pycache__/`, and `data/`.

### 3.3 Run the ETL pipeline

```bash
python -m src.pipeline
```

Useful options:

```bash
python -m src.pipeline --force-extract   # ignore local cache; re-download from WHO
python -m src.pipeline --skip-db         # extract / transform / validate only
```

On first run the script applies `sql/schema.sql`, downloads (or reuses) the raw cache, loads raw JSON, validates, and upserts cleaned rows.

### 3.4 Run tests

```bash
pytest -q
```

Expected result: all tests pass (currently 13).

### 3.5 Connect Tableau

1. Connect Tableau Desktop to PostgreSQL database `who_etl`.
2. Use view **`v_mort_200_tableau`** (or export CSV `data/cleaned_mort_200.csv` for Tableau Public upload).
3. Build charts, then publish to Tableau Public.

Published dashboard:  
https://public.tableau.com/app/profile/feeza.winnie/viz/WHO_Mort_FEEZA_WINNIE/Dashboard3

---

## 4. Pipeline components

| File | Responsibility |
| --- | --- |
| `src/config.py` | indicator, filters, paths, `.env` DB settings |
| `src/extract.py` | API extract with retries, local JSON resume cache, incremental year filter |
| `src/transform.py` | country/under-5 filter, rename columns, drop duplicates |
| `src/validate.py` | missing values, non-numeric values, out-of-range checks |
| `src/load.py` | raw JSONB load + cleaned upsert + schema apply |
| `src/pipeline.py` | orchestration and logging |
| `sql/schema.sql` | `raw_mort_200`, `cleaned_mort_200`, `v_mort_200_tableau` |
| `tests/` | pytest coverage for transform, validate, extract resume |

---

## 5. Database structure

### Raw layer — `raw_mort_200`

Stores untouched API objects as JSONB (safety net if cleaning changes later).

### Cleaned layer — `cleaned_mort_200`

Validated analytical table used by Tableau. Re-runs upsert on `record_id` so rows are not silently duplicated.

### Tableau view — `v_mort_200_tableau`

Simple view over the cleaned table for dashboard connections.

---

## 6. Data dictionary (cleaned data)

| Column | Type | Meaning | Source |
| --- | --- | --- | --- |
| `record_id` | bigint | Unique WHO observation id | API `Id` |
| `country_code` | text | Country code (e.g. `TZA`) | API `SpatialDim` |
| `region` | text | WHO parent region name | API `ParentLocation` |
| `year` | integer | Observation year | API `TimeDim` |
| `age_group` | text | Age group kept as under-5 | API `Dim1` |
| `cause_code` | text | Child-cause dimension code | API `Dim2` |
| `value` | float | Deaths per 1 000 live births | API `NumericValue` |
| `extracted_at` | timestamptz | When the pipeline prepared the row | Generated |

---

## 7. What I would improve with more time

- Decode `cause_code` / age labels into readable names using WHO dimension endpoints
- Persist rejected validation rows in an audit table, not only in logs
- Stream large extracts instead of keeping the full JSON list in memory
- Make indicator code and filters configurable from the command line
- Add Docker Compose for one-command Postgres + pipeline setup
- Schedule incremental runs and alert on API/validation failures

---

## 8. Project structure

```text
.
├── README.md
├── REPORT.md
├── description.md
├── requirements.txt
├── .env.example
├── .gitignore
├── pytest.ini
├── sql/
│   └── schema.sql
├── src/
│   ├── config.py
│   ├── extract.py
│   ├── transform.py
│   ├── validate.py
│   ├── load.py
│   └── pipeline.py
├── tests/
│   ├── test_extract.py
│   ├── test_transform.py
│   └── test_validate.py
└── data/                  (gitignored)
    ├── raw/mort_200.json
    └── cleaned_mort_200.csv
```
