"""Deterministic multi-signal risk scoring for current and prior snapshots."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Tuple

import pandas as pd

from .data_loader import current_snapshot, previous_snapshot

# Weights sum to 1.0 — transparent, tunable for the demo.
WEIGHTS = {
    "sentiment": 0.30,
    "csat_nps": 0.20,
    "billing": 0.20,
    "usage": 0.15,
    "tickets": 0.15,
}

CHURN_PHRASES = [
    r"\bcancel\b",
    r"\bcancelling\b",
    r"\bcancellation\b",
    r"\brefund\b",
    r"\bcompetitor\b",
    r"\bswitching\b",
    r"\bfrustrated\b",
    r"\bunusable\b",
    r"\bdone with\b",
    r"\bexit\b",
    r"\bdowngrade\b",
    r"\balternatives\b",
]

NEGATIVE_WORDS = [
    r"\bangry\b",
    r"\bterrible\b",
    r"\bawful\b",
    r"\boutage\b",
    r"\bbug\b",
    r"\berror\b",
    r"\bdispute\b",
    r"\bslow\b",
    r"\bunhappy\b",
    r"\bridiculous\b",
]


def _clip(value: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, value))


def sentiment_signal(transcript: str) -> Tuple[float, bool]:
    """Score transcript risk 0–100. Returns (score, present)."""
    text = (transcript or "").strip().lower()
    if not text:
        return 0.0, False

    score = 20.0  # baseline when text exists
    for pattern in CHURN_PHRASES:
        if re.search(pattern, text):
            score += 18.0
    for pattern in NEGATIVE_WORDS:
        if re.search(pattern, text):
            score += 8.0
    if any(w in text for w in ("thank", "great", "love", "excellent", "happy", "smooth")):
        score -= 25.0
    return _clip(score), True


def csat_nps_signal(csat: Any, nps: Any) -> Tuple[float, bool]:
    """Low CSAT/NPS → higher risk. Returns (score, present)."""
    parts: List[float] = []
    present = False

    if pd.notna(csat):
        present = True
        # CSAT 1–5 → risk 100–0
        parts.append(_clip((5 - float(csat)) / 4 * 100))
    if pd.notna(nps):
        present = True
        # NPS -100–100 → risk 100–0
        parts.append(_clip((100 - float(nps)) / 200 * 100))

    if not parts:
        return 0.0, False
    return sum(parts) / len(parts), present


def billing_signal(failed_payments: Any, days_past_due: Any) -> Tuple[float, bool]:
    present = False
    score = 0.0
    if pd.notna(failed_payments):
        present = True
        score += min(float(failed_payments) * 22.0, 70.0)
    if pd.notna(days_past_due):
        present = True
        score += min(float(days_past_due) / 60.0 * 40.0, 40.0)
    if not present:
        return 0.0, False
    return _clip(score), True


def usage_signal(usage_drop_pct: Any) -> Tuple[float, bool]:
    if pd.isna(usage_drop_pct):
        return 0.0, False
    return _clip(float(usage_drop_pct) * 1.2), True


def tickets_signal(ticket_count: Any, escalated: Any) -> Tuple[float, bool]:
    present = False
    score = 0.0
    if pd.notna(ticket_count):
        present = True
        score += min(float(ticket_count) * 10.0, 60.0)
    if pd.notna(escalated):
        present = True
        if float(escalated) >= 1:
            score += 40.0
    if not present:
        return 0.0, False
    return _clip(score), True


def risk_band(score: float) -> str:
    if score >= 75:
        return "Critical"
    if score >= 55:
        return "High"
    if score >= 35:
        return "Medium"
    return "Watch"


def completeness_label(completeness: float) -> str:
    if completeness >= 0.85:
        return "High"
    if completeness >= 0.5:
        return "Medium"
    return "Low"


def score_row(row: pd.Series) -> Dict[str, Any]:
    """Score a single customer row (current-schema signal columns)."""
    signals: Dict[str, Tuple[float, bool]] = {
        "sentiment": sentiment_signal(row.get("last_transcript", "")),
        "csat_nps": csat_nps_signal(row.get("csat"), row.get("nps")),
        "billing": billing_signal(row.get("failed_payments"), row.get("days_past_due")),
        "usage": usage_signal(row.get("usage_drop_pct")),
        "tickets": tickets_signal(row.get("ticket_count"), row.get("escalated")),
    }

    present_count = sum(1 for _, present in signals.values() if present)
    completeness = present_count / len(signals)

    # Renormalize weights over present signals so sparse rows aren't artificially low.
    active_weight = sum(WEIGHTS[k] for k, (_, present) in signals.items() if present)
    contributions: Dict[str, float] = {}
    risk = 0.0
    if active_weight > 0:
        for key, (value, present) in signals.items():
            if present:
                contrib = (WEIGHTS[key] / active_weight) * value
                contributions[key] = round(contrib, 2)
                risk += contrib
            else:
                contributions[key] = 0.0
    else:
        contributions = {k: 0.0 for k in WEIGHTS}

    risk = round(_clip(risk), 1)
    top_drivers = sorted(
        ((k, v) for k, v in contributions.items() if v > 0),
        key=lambda x: x[1],
        reverse=True,
    )[:3]
    top_drivers_str = ", ".join(f"{k} ({v})" for k, v in top_drivers) if top_drivers else "—"

    return {
        "risk_score": risk,
        "band": risk_band(risk),
        "completeness": round(completeness, 2),
        "completeness_label": completeness_label(completeness),
        "top_drivers": top_drivers_str,
        "contrib_sentiment": contributions["sentiment"],
        "contrib_csat_nps": contributions["csat_nps"],
        "contrib_billing": contributions["billing"],
        "contrib_usage": contributions["usage"],
        "contrib_tickets": contributions["tickets"],
        "raw_sentiment": signals["sentiment"][0],
        "raw_csat_nps": signals["csat_nps"][0],
        "raw_billing": signals["billing"][0],
        "raw_usage": signals["usage"][0],
        "raw_tickets": signals["tickets"][0],
    }


def score_snapshot(df: pd.DataFrame) -> pd.DataFrame:
    """Apply score_row to every row; expects current-schema columns."""
    scored = df.apply(score_row, axis=1, result_type="expand")
    return pd.concat([df.reset_index(drop=True), scored], axis=1)


def priority_bucket(risk: float, mrr: float) -> str:
    high_risk = risk >= 55
    high_value = mrr >= 1000
    if high_risk and high_value:
        return "Save First"
    if high_risk and not high_value:
        return "Stabilize"
    if not high_risk and high_value:
        return "Nurture"
    return "Monitor"


def trend_arrow(delta: float) -> str:
    if delta >= 8:
        return "↑ Rising"
    if delta <= -8:
        return "↓ Falling"
    return "→ Stable"


def analyze_customers(df: pd.DataFrame) -> pd.DataFrame:
    """
    Score current and prior snapshots with the same engine, then attach
    trend delta, priority bucket, and contribution columns for the UI.
    """
    current = score_snapshot(current_snapshot(df))
    previous = score_snapshot(previous_snapshot(df))

    out = current.copy()
    out["previous_risk_score"] = previous["risk_score"].values
    out["risk_delta"] = (out["risk_score"] - out["previous_risk_score"]).round(1)
    out["trend"] = out["risk_delta"].apply(trend_arrow)
    out["mrr"] = out["mrr"].fillna(0)
    out["priority_bucket"] = out.apply(
        lambda r: priority_bucket(float(r["risk_score"]), float(r["mrr"])),
        axis=1,
    )
    out = out.sort_values(
        ["risk_score", "mrr"],
        ascending=[False, False],
    ).reset_index(drop=True)
    return out


def heatmap_matrix(scored: pd.DataFrame) -> pd.DataFrame:
    """Average raw signal scores by segment — for the Plotly heatmap."""
    cols = {
        "raw_sentiment": "Sentiment",
        "raw_csat_nps": "CSAT/NPS",
        "raw_billing": "Billing",
        "raw_usage": "Usage",
        "raw_tickets": "Tickets",
    }
    frame = scored[["segment"] + list(cols.keys())].rename(columns=cols)
    return frame.groupby("segment", as_index=True)[list(cols.values())].mean().round(1)
