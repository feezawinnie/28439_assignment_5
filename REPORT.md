# Assignment 5 Report

**Course:** Introduction to Big Data  
**Assignment:** Assignment 5 (Group A, E)

**Indicator:** `MORT_200` — Deaths per 1 000 live births  

**Tableau dashboard:**  
https://public.tableau.com/app/profile/feeza.winnie/viz/WHO_Mort_FEEZA_WINNIE/Dashboard3

> Before converting this file to PDF, drop in your screenshots where marked below.

---

## 1. Why I chose this indicator

I picked **`MORT_200` (Deaths per 1 000 live births)** because it’s easy to understand and good for charts. If the number is higher, child survival is worse. That makes maps, trends, and region comparisons feel meaningful right away.

Also, we already used life expectancy in class, and the assignment says not to reuse the same indicator. So mortality felt like a solid different choice.

The WHO API for this indicator is huge. To keep things manageable I narrowed it down to:

- countries only (`SpatialDimType = COUNTRY`)
- under-5 age group (`AGEGROUP_YEARS0-4`)
- cause codes kept in `Dim2` when available

That slice gives me about **48,888** rows.

API endpoint I used:  
`https://ghoapi.azureedge.net/api/MORT_200`

---

## 2. Transform and validation decisions

### Cleaning / transform

A few choices I made while cleaning:

- **Countries only.** WHO also returns regional and global totals. If I left those in, the charts started mixing countries with big aggregates, which looked wrong.
- **Under-5 only.** There are other age groups in the raw data. I stuck to one clear group so the story stayed consistent.
- **Renamed columns.** Names like `SpatialDim` and `TimeDim` are fine for an API, but `country_code` and `year` are much easier in Tableau.
- **Removed duplicate ids.** Same `record_id` shouldn’t appear twice in the cleaned table.
- **Kept a raw table.** I store the original JSON separately, so if cleaning goes wrong later I still have the untouched data.

Final cleaned columns:

`record_id`, `country_code`, `region`, `year`, `age_group`, `cause_code`, `value`, `extracted_at`

### Validation

Before loading into the cleaned table, my script checks the data itself (not only trusting Postgres constraints):

1. Missing important values (`country_code`, `year`, `value`) → drop
2. `value` that isn’t numeric → drop
3. `value` outside 0 to 1000 → drop

I used 0–1000 because the unit is deaths per 1 000 live births. Anything outside that range looked suspicious for this table.

Valid rows get loaded. Problem rows are counted and written to the logs as warnings.

---

## 3. Edge cases I handled

A few things that can go wrong, and what I did about them:

- **API is slow or down.** I retry 3 times and wait 1s, then 2s, then 4s. If it still fails, the script stops with a clear error instead of crashing silently.
- **API returns nothing.** I log a warning and exit. No point pretending a load happened.
- **Weird location codes.** Things like global/regional codes get filtered out so Tableau only sees countries.
- **Database won’t connect.** The error is logged and the pipeline stops.
- **Running the script twice.** Cleaned rows upsert on `record_id`, so I don’t end up with accidental duplicates.
- **Crash after download.** The raw response is saved in `data/raw/mort_200.json`, so I can continue without downloading everything again.

---

## 4. Testing and debugging

I wrote automated tests with `pytest`. The assignment specifically asked for real tests, not only manual checks.

Examples of what I tested:

- missing value gets dropped
- out-of-range value gets flagged
- a normal row passes cleanly
- regional/global rows get removed during transform
- if the cache file exists, the API is not called again
- incremental mode still calls the API when asking for newer years

Run:

```bash
pytest -q
```

Result on my machine: **13 passed**.

### How I debugged while building

I basically checked one stage at a time:

1. Extract — did rows come back? did the cache file get created?
2. Transform — did country/under-5 filtering leave a sensible count?
3. Validate — how many rows passed vs got flagged?
4. Load — did Postgres receive the rows? what is `MAX(year)`?
5. Tableau — do the charts match what I see in the table?

If something looked off later, I’d start with the row counts, then validation warnings, then the database, then Tableau filters.

---

## 5. Resume and incremental loading

### Resume

After extract, I save the raw data locally:

`data/raw/mort_200.json`

So if the script stops before loading, I can run it again and continue from the file instead of hitting the API from scratch.

### Incremental

If cleaned data is already in Postgres, I check the latest year:

```sql
SELECT MAX(year) FROM cleaned_mort_200
```

Then I only ask WHO for years after that (`TimeDim gt max_year`).

### Honest limitation

This is a simple approach. It works well if WHO mostly adds newer years. If they go back and change older numbers, my incremental run might miss that unless I force a full refresh with `--force-extract`.

---

## 6. Screenshots of the pipeline running

**Insert Screenshot A here:** terminal showing `python -m src.pipeline`  
(schema applied / cache used / validation / load messages)

**Insert Screenshot B here:** terminal showing `pytest -q` with tests passed

What I saw when running it:

- first full load: around **48,888** cleaned rows
- later re-run: incremental check after year **2017**, **0** new rows, clean exit
- tests: **13 passed**

---

## 7. Tableau visualizations

Dashboard link:  
https://public.tableau.com/app/profile/feeza.winnie/viz/WHO_Mort_FEEZA_WINNIE/Dashboard3

My dashboard has at least three views:

1. Mortality by region (bar chart)
2. Mortality map
3. Mortality by year (trend line)

There’s also interactive filtering so you can explore the data instead of only looking at a static picture.

**Insert Screenshot C here:** full dashboard  
**Insert Screenshot D here:** map  
**Insert Screenshot E here:** trend/bar charts (include the filter if possible)

Quick note on publishing: locally I used Postgres (`v_mort_200_tableau`). For Tableau Public I published from extracted/exported cleaned data, because Public can’t connect to my laptop’s database.

---

## 8. Data dictionary

| Column | What it means | Source |
| --- | --- | --- |
| `record_id` | Unique id for the observation | WHO `Id` |
| `country_code` | Country code | WHO `SpatialDim` |
| `region` | Parent region name | WHO `ParentLocation` |
| `year` | Year | WHO `TimeDim` |
| `age_group` | Age group (under-5 in this project) | WHO `Dim1` |
| `cause_code` | Cause code | WHO `Dim2` |
| `value` | Deaths per 1 000 live births | WHO `NumericValue` |
| `extracted_at` | When my pipeline prepared the row | generated |

Raw safety table: `raw_mort_200`  
Tableau-friendly view: `v_mort_200_tableau`

---

## 9. What I would improve with more time

If I had longer, I’d try to:

1. Replace cause/age codes with normal readable labels  
2. Keep rejected rows in a database table for review  
3. Handle big downloads in smaller chunks so memory use stays lower  
4. Make the indicator configurable from the command line  
5. Use Docker so setup is easier for someone else  
6. Schedule the incremental update and get alerted when something fails  

Overall I’m happy with the pipeline as a complete school project, but there’s clearly room to make it closer to a production setup.
