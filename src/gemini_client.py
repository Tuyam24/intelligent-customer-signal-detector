"""Gemini enrichment for rationale + retention action, with heuristic fallback."""

from __future__ import annotations

import json
import os
import re
from typing import Any, Callable, Dict, List, Optional

import pandas as pd

try:
    import google.generativeai as genai
except ImportError:  # pragma: no cover
    genai = None


DEFAULT_MODEL = "gemini-flash-latest"


def _template_enrichment(row: pd.Series) -> Dict[str, str]:
    """Deterministic fallback when Gemini is unavailable."""
    drivers = str(row.get("top_drivers", "mixed signals"))
    band = str(row.get("band", "Watch"))
    trend = str(row.get("trend", "→ Stable"))
    bucket = str(row.get("priority_bucket", "Monitor"))

    rationale = (
        f"{band} risk driven by {drivers}. Trend is {trend}. "
        f"Priority bucket: {bucket}."
    )

    if band == "Critical":
        action = (
            "Assign senior CSM same day; offer retention credit and schedule "
            "executive callback within 24h."
        )
        urgency = "Immediate"
    elif band == "High":
        action = (
            "Proactive outreach within 48h; address top driver (billing/usage/support) "
            "and confirm renewal intent."
        )
        urgency = "Urgent"
    elif band == "Medium":
        action = (
            "Add to weekly watchlist; send health-check email and offer "
            "office hours / training."
        )
        urgency = "Soon"
    else:
        action = "Monitor in next cycle; no intervention required unless trend rises."
        urgency = "Routine"

    return {
        "rationale": rationale,
        "suggested_action": action,
        "urgency_label": urgency,
        "source": "heuristic",
    }


def _extract_json(text: str) -> Optional[Dict[str, Any]]:
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                return None
    return None


def configure_gemini(api_key: Optional[str] = None) -> bool:
    """Configure the Gemini client. Returns True if ready."""
    if genai is None:
        return False
    key = api_key or os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        return False
    genai.configure(api_key=key)
    return True


def enrich_customer(
    row: pd.Series,
    api_key: Optional[str] = None,
    model_name: str = DEFAULT_MODEL,
) -> Dict[str, str]:
    """Ask Gemini for rationale + action; fall back to template on any failure."""
    if not configure_gemini(api_key):
        return _template_enrichment(row)

    prompt = f"""You are assisting a customer operations / retention team.
Given this customer's risk signals, return ONLY valid JSON with keys:
rationale (1-2 sentences), suggested_action (one concrete next step), urgency_label
(one of: Immediate, Urgent, Soon, Routine).

Customer: {row.get('name')} ({row.get('customer_id')})
Segment: {row.get('segment')} | Plan: {row.get('plan_tier')} | MRR: {row.get('mrr')}
Risk score: {row.get('risk_score')} | Band: {row.get('band')}
Previous risk: {row.get('previous_risk_score')} | Trend: {row.get('trend')}
Top drivers: {row.get('top_drivers')}
Priority bucket: {row.get('priority_bucket')}
CSAT: {row.get('csat')} | NPS: {row.get('nps')}
Failed payments: {row.get('failed_payments')} | Days past due: {row.get('days_past_due')}
Usage drop %: {row.get('usage_drop_pct')} | Tickets: {row.get('ticket_count')} | Escalated: {row.get('escalated')}
Transcript: {str(row.get('last_transcript', ''))[:500]}
"""

    try:
        model = genai.GenerativeModel(model_name)
        response = model.generate_content(prompt)
        parsed = _extract_json(response.text or "")
        if not parsed:
            return _template_enrichment(row)
        return {
            "rationale": str(parsed.get("rationale", "")).strip()
            or _template_enrichment(row)["rationale"],
            "suggested_action": str(parsed.get("suggested_action", "")).strip()
            or _template_enrichment(row)["suggested_action"],
            "urgency_label": str(parsed.get("urgency_label", "Soon")).strip(),
            "source": "gemini",
        }
    except Exception:
        return _template_enrichment(row)


def enrich_flagged(
    scored: pd.DataFrame,
    threshold: float = 35.0,
    api_key: Optional[str] = None,
    model_name: str = DEFAULT_MODEL,
    progress_callback: Optional[Callable[[int, int, str, str], None]] = None,
) -> pd.DataFrame:
    """
    Enrich customers at/above threshold with Gemini (or heuristic) rationale.
    Customers below threshold get a light template without an API call.

    progress_callback, if given, is called as
    (done_count, total, customer_name, stage) before each row is processed,
    where stage is "enrich" (flagged → Gemini/heuristic) or "skip" (below threshold).
    """
    rows: List[Dict[str, str]] = []
    total = len(scored)
    for i, (_, row) in enumerate(scored.iterrows()):
        flagged = float(row["risk_score"]) >= threshold
        if progress_callback is not None:
            progress_callback(
                i + 1,
                total,
                str(row.get("name", row.get("customer_id", ""))),
                "enrich" if flagged else "skip",
            )
        if flagged:
            rows.append(enrich_customer(row, api_key=api_key, model_name=model_name))
        else:
            light = _template_enrichment(row)
            light["rationale"] = "Below intervention threshold — keep on watch."
            light["suggested_action"] = "No action required this cycle."
            light["urgency_label"] = "Routine"
            rows.append(light)

    enrich_df = pd.DataFrame(rows)
    return pd.concat([scored.reset_index(drop=True), enrich_df], axis=1)
