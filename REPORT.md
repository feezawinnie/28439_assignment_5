# Assignment 5 Report

**Course:** Introduction to Big Data  
**Assignment:** Assignment 5 (Group A, E)

**Indicator:** `MORT_200` — Deaths per 1 000 live births  

**Tableau dashboard:**  
https://public.tableau.com/app/profile/feeza.winnie/viz/WHO_Mort_FEEZA_WINNIE/Dashboard3

---

## 1. Why I chose this indicator

I went with **`MORT_200` (Deaths per 1 000 live births)** because it’s straightforward. Higher numbers basically mean worse child survival, so the charts are easy to explain.

Also, in class we already did life expectancy, and the assignment says we shouldn’t use the same indicator. Mortality felt like a clear different option.

The WHO API for this one is huge though. To keep things under control I narrowed it to:

- countries only (`SpatialDimType = COUNTRY`)
- under-5 age group (`AGEGROUP_YEARS0-4`)
- cause codes from `Dim2` when they’re there

That gave me around **48,888** rows, which was enough for the pipeline and Tableau without making the project crazy big.

API I used: `https://ghoapi.azureedge.net/api/MORT_200`

---

## 2. Transform and validation decisions

### What I cleaned

While transforming the data I made a few choices:

- **I only kept countries.** WHO also sends regional stuff and global totals. If I left those in, the map and bars started looking weird because big aggregates were mixed with normal countries.
- **I stuck to under-5.** There are other age groups in the raw data. Keeping one group made the story cleaner.
- **I renamed columns.** Things like `SpatialDim` and `TimeDim` are fine for an API, but `country_code` and `year` are way easier when you’re in Tableau.
- **I removed duplicate ids.** Same `record_id` shouldn’t show up twice.
- **I kept a raw table.** Just in case cleaning goes wrong later, I still have the original JSON.

Cleaned columns ended up as:

`record_id`, `country_code`, `region`, `year`, `age_group`, `cause_code`, `value`, `extracted_at`

### Validation checks

Before loading into the cleaned table, I check the data in Python instead of just hoping the database catches everything.

1. Missing important fields (`country_code`, `year`, `value`) → drop
2. Non-numeric `value` → drop
3. `value` outside 0–1000 → drop

I picked 0–1000 because the unit is deaths per 1 000 live births. Anything outside that range felt off for this table.

Good rows get loaded. Bad ones get counted and show up in the logs as warnings.

---

## 3. Edge cases I handled

A few situations I tried to cover:

- **API is down / times out.** I retry 3 times (wait 1s, then 2s, then 4s). If it still fails, the script stops with a clear error.
- **API returns zero rows.** I log a warning and exit. No fake successful load.
- **Codes that aren’t real countries.** WHO includes regional aggregates like AFR / EUR and global totals. I exclude those on purpose and only keep real country rows, otherwise Tableau gets misleading.
- **Database connection fails.** Connection/load errors are logged as ERROR and the pipeline stops.
- **Running the script again.** Cleaned rows upsert on `record_id`, so I don’t just duplicate everything.
- **Crash after extract.** Raw data is saved to `data/raw/mort_200.json`, so I can continue without downloading all over again.

---

## 4. Testing and debugging

I wrote automated tests with `pytest`. The assignment said manual notes alone are not enough, so I made real test cases.

Examples:

- missing value gets dropped
- out-of-range value gets flagged
- normal row passes unchanged
- regional/global rows get filtered out
- if the cache exists, it doesn’t call the API again
- incremental mode still asks for newer years when needed

```bash
pytest -q
```

On my machine this gave **13 passed**.

### How I debugged it while building

I mostly checked one stage at a time:

1. Extract — did I get rows? did the cache file appear?
2. Transform — after filtering, does the count still make sense?
3. Validate — how many passed vs got flagged?
4. Load — are the rows actually in Postgres? what’s `MAX(year)`?
5. Tableau — do the charts match the table?

If something looked wrong later, I’d start with row counts, then validation warnings, then the database, then Tableau filters.

### Screenshot: pipeline + tests

This is me running the pipeline and then the tests. You can see:

- schema getting applied
- incremental mode checking years after 2017
- cache with 48,888 rows
- pytest finishing with 13 passed

![Terminal showing pipeline run and pytest](screenshots/01_terminal_pipeline_and_tests.png)

---

## 5. Resume and incremental loading

### Resume

After extract I save the raw response here:

`data/raw/mort_200.json`

So if the script dies after downloading but before loading, I can rerun it and keep going from the file.

### Incremental

If data is already in Postgres, I check the newest year:

```sql
SELECT MAX(year) FROM cleaned_mort_200
```

Then I only pull years after that from WHO.

In my re-run screenshot, it checked after 2017 and found 0 new rows, which makes sense because the data was already loaded.

### Limitation

This is a simple method. It’s fine if WHO mostly adds newer years. If they go back and change older values, I might miss that unless I force a full refresh with `--force-extract`.

---

## 6. Logging

I used Python’s `logging` module instead of `print()`.

The logs have timestamps and levels like:

- INFO for normal progress (rows fetched, schema applied, rows loaded)
- WARNING for things like validation issues or “nothing new to load”
- ERROR when the API fails after retries or the database connection breaks

That’s more useful later when you’re not watching the run live.

---

## 7. Secrets management

I didn’t hardcode the database password in the code.

It’s in a `.env` file and read with `python-dotenv`.

My `.gitignore` blocks `.env`, `venv/`, `__pycache__/`, and `data/` so I don’t accidentally push passwords or huge cache files.

---

## 8. Proof the data is in PostgreSQL

After the pipeline ran, I checked the database in pgAdmin.

### Row counts (raw vs cleaned)

Both tables have **48,888** rows, so the cleaned load matches what I extracted for this slice.

![SQL row counts for raw and cleaned tables](screenshots/06_sql_row_counts.png)

### Sample cleaned rows

This shows the cleaned columns looking the way I expected: country codes, regions, year, under-5 age group, cause codes, and values.

![Sample rows from cleaned_mort_200](screenshots/07_sql_sample_rows.png)

### Region summary

I also grouped by region to double-check the data before Tableau. Africa has the highest average value here.

![Average value by region in SQL](screenshots/08_sql_region_summary.png)

---

## 9. Tableau visualizations

Dashboard link:  
https://public.tableau.com/app/profile/feeza.winnie/viz/WHO_Mort_FEEZA_WINNIE/Dashboard3

I made three different charts and put them into one dashboard:

1. Mortality by region (bar chart)
2. Mortality map
3. Mortality by year (trend)

Locally I used the Postgres view `v_mort_200_tableau`.  
For Tableau Public I had to publish from cleaned/exported data, because Public can’t connect to my local database.

### Full dashboard

![WHO mortality dashboard](screenshots/02_tableau_dashboard.png)

### Chart 1 — by region

![Mortality by region](screenshots/03_mortality_by_region.png)

### Chart 2 — map

![Mortality map](screenshots/04_mortality_map.png)

### Chart 3 — by year

![Mortality by year](screenshots/05_mortality_by_year.png)

---

## 10. Data dictionary

| Column | What it means | Where it came from |
| --- | --- | --- |
| `record_id` | Unique id for the row | WHO `Id` |
| `country_code` | Country code | WHO `SpatialDim` |
| `region` | Parent region name | WHO `ParentLocation` |
| `year` | Year | WHO `TimeDim` |
| `age_group` | Age group (under-5 here) | WHO `Dim1` |
| `cause_code` | Cause code | WHO `Dim2` |
| `value` | Deaths per 1 000 live births | WHO `NumericValue` |
| `extracted_at` | When my pipeline processed it | generated by me |

Raw table: `raw_mort_200`  
Tableau view: `v_mort_200_tableau`

---

## 11. What I would improve with more time

If I had more time I’d probably:

1. turn cause/age codes into normal readable names  
2. save rejected rows into a table instead of only logging them  
3. handle big downloads in smaller chunks  
4. let the indicator be chosen from the command line  
5. use Docker so setup is easier  
6. schedule the incremental update and get notified when something fails  

For now I’m happy that the full flow works end to end: API → Python → Postgres → Tableau.
