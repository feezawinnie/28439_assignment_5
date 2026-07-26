-- MORT_200 ETL schema: raw + cleaned layers + Tableau view

CREATE TABLE IF NOT EXISTS raw_mort_200 (
    id          BIGSERIAL PRIMARY KEY,
    payload     JSONB NOT NULL,
    loaded_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS cleaned_mort_200 (
    record_id     BIGINT PRIMARY KEY,
    country_code  TEXT NOT NULL,
    region        TEXT,
    year          INTEGER NOT NULL,
    age_group     TEXT,
    cause_code    TEXT,
    value         DOUBLE PRECISION NOT NULL,
    extracted_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_cleaned_mort_200_year
    ON cleaned_mort_200 (year);

CREATE INDEX IF NOT EXISTS idx_cleaned_mort_200_country
    ON cleaned_mort_200 (country_code);

CREATE OR REPLACE VIEW v_mort_200_tableau AS
SELECT
    record_id,
    country_code,
    region,
    year,
    age_group,
    cause_code,
    value,
    extracted_at
FROM cleaned_mort_200;
