"""CSV load and two-snapshot schema validation."""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Union

import pandas as pd

IDENTITY_COLS = ["customer_id", "name", "segment", "plan_tier", "mrr"]
CURRENT_SIGNAL_COLS = [
    "csat",
    "nps",
    "failed_payments",
    "days_past_due",
    "usage_drop_pct",
    "ticket_count",
    "escalated",
    "last_transcript",
]
PREV_SIGNAL_COLS = [
    "prev_csat",
    "prev_nps",
    "prev_failed_payments",
    "prev_days_past_due",
    "prev_usage_drop_pct",
    "prev_ticket_count",
    "prev_escalated",
]
REQUIRED_COLS = IDENTITY_COLS + CURRENT_SIGNAL_COLS + PREV_SIGNAL_COLS

NUMERIC_COLS = [
    "mrr",
    "csat",
    "nps",
    "failed_payments",
    "days_past_due",
    "usage_drop_pct",
    "ticket_count",
    "escalated",
    "prev_csat",
    "prev_nps",
    "prev_failed_payments",
    "prev_days_past_due",
    "prev_usage_drop_pct",
    "prev_ticket_count",
    "prev_escalated",
]

DEFAULT_SAMPLE = Path(__file__).resolve().parent.parent / "data" / "sample_customers.csv"


def load_customers(source: Optional[Union[str, Path]] = None) -> pd.DataFrame:
    """Load customer CSV from a path or the bundled sample file."""
    path = Path(source) if source else DEFAULT_SAMPLE
    df = pd.read_csv(path)
    return normalize_customers(df)


def load_customers_from_upload(uploaded_file) -> pd.DataFrame:
    """Load customer CSV from a Streamlit UploadedFile."""
    df = pd.read_csv(uploaded_file)
    return normalize_customers(df)


def normalize_customers(df: pd.DataFrame) -> pd.DataFrame:
    """Validate required columns and coerce numeric types."""
    missing = [c for c in REQUIRED_COLS if c not in df.columns]
    if missing:
        raise ValueError(
            "CSV is missing required columns: "
            + ", ".join(missing)
            + ". See README for the expected two-snapshot schema."
        )

    out = df[REQUIRED_COLS].copy()
    for col in NUMERIC_COLS:
        out[col] = pd.to_numeric(out[col], errors="coerce")

    out["last_transcript"] = out["last_transcript"].fillna("").astype(str)
    out["customer_id"] = out["customer_id"].astype(str)
    out["name"] = out["name"].astype(str)
    out["segment"] = out["segment"].astype(str)
    out["plan_tier"] = out["plan_tier"].astype(str)
    return out.reset_index(drop=True)


def current_snapshot(df: pd.DataFrame) -> pd.DataFrame:
    """Return identity + current-period signal columns."""
    return df[IDENTITY_COLS + CURRENT_SIGNAL_COLS].copy()


def previous_snapshot(df: pd.DataFrame) -> pd.DataFrame:
    """Return identity + prior-period signals renamed to current signal names."""
    rename = {
        "prev_csat": "csat",
        "prev_nps": "nps",
        "prev_failed_payments": "failed_payments",
        "prev_days_past_due": "days_past_due",
        "prev_usage_drop_pct": "usage_drop_pct",
        "prev_ticket_count": "ticket_count",
        "prev_escalated": "escalated",
    }
    prev = df[IDENTITY_COLS + PREV_SIGNAL_COLS].rename(columns=rename).copy()
    # Prior period has no transcript; leave empty so sentiment contributes 0.
    prev["last_transcript"] = ""
    return prev
