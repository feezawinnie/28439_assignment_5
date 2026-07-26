"""Configuration loaded from environment variables."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_RAW_DIR = ROOT_DIR / "data" / "raw"
RAW_CACHE_FILE = DATA_RAW_DIR / "mort_200.json"

INDICATOR_CODE = "MORT_200"
API_BASE_URL = "https://ghoapi.azureedge.net/api"
API_URL = f"{API_BASE_URL}/{INDICATOR_CODE}"

# Keep country-level under-5 rows (Tableau-friendly slice)
SPATIAL_DIM_TYPE = "COUNTRY"
AGE_GROUP_DIM = "AGEGROUP_YEARS0-4"

VALUE_MIN = 0.0
VALUE_MAX = 1000.0

REQUEST_TIMEOUT_SECONDS = 60
RETRY_ATTEMPTS = 3
RETRY_DELAYS_SECONDS = (1, 2, 4)
PAGE_SIZE = 1000

load_dotenv(ROOT_DIR / ".env")


def db_config() -> dict:
    """Return PostgreSQL connection parameters from .env."""
    return {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", "5432")),
        "dbname": os.getenv("DB_NAME", "who_etl"),
        "user": os.getenv("DB_USER", "postgres"),
        "password": os.getenv("DB_PASSWORD", ""),
    }
