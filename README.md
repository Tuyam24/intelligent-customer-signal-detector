# Intelligent Customer Signal Detector

AI prototype for a **customer operations / retention team** that turns siloed interaction signals (support transcripts, CSAT/NPS, billing, usage, tickets) into a prioritised early-warning list of at-risk customers — with risk scores, trend, and AI-generated rationale.

Built as a Pro-Code POC (Python + Pandas + Google Gemini + Streamlit) for the Firstsource assessment brief.

## Target user

Designed for a small ops/retention team (single-digit analysts + a lead) triaging a book of hundreds of customers. The demo ships ~30 synthetic accounts. The UI optimizes “what do I act on in the next hour.”

## Approach

1. **Ingest** a two-snapshot customer CSV (current period + prior-period `prev_*` columns).
2. **Score** each period with the same deterministic multi-signal engine (sentiment keywords, CSAT/NPS, billing stress, usage drop, tickets/escalations) → risk 0–100, band, top drivers, completeness.
3. **Correlate** current vs. previous scores → trend arrow (rising / stable / falling).
4. **Prioritise** with a risk × MRR quadrant (“Save First”, “Stabilize”, “Nurture”, “Monitor”).
5. **Enrich** flagged customers with Gemini rationale + suggested retention action (heuristic fallback if no API key).

See [DECISIONS.md](DECISIONS.md) for track, LLM, enhancement, and data-model choices.  
See [DATA_DICTIONARY.md](DATA_DICTIONARY.md) for every input/output column and how current vs `prev_*` cells correlate.  
Submission pack: [SUBMISSION_CHECKLIST.md](SUBMISSION_CHECKLIST.md) · [5-slide deck](deliverables/Tuyam_Intelligent_Customer_Signal_Detector_IN.pptx) · [demo transcript](deliverables/DEMO_VIDEO_TRANSCRIPT.md)

## Tools

| Layer | Choice |
|---|---|
| Language / data | Python 3.9+, Pandas |
| AI | Google Gemini (`gemini-flash-latest`) via `google-generativeai` |
| UI / viz | Streamlit, Plotly |
| Config | `.env` (`GEMINI_API_KEY`) |

## Setup

```bash
cd project
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # add your Gemini key from https://aistudio.google.com/apikey
streamlit run app.py
```

**First screen:** choose a data source —
1. **AI-generated sample data** — loads [`data/sample_customers.csv`](data/sample_customers.csv), or  
2. **Use my own data** — upload a CSV that matches the two-snapshot schema  

The landing page also shows a **column guide**, **example rows**, and download buttons for [`data/upload_template.csv`](data/upload_template.csv) (3-row starter) and the full sample so you can see exactly how personal data should look.

Then open the dashboard, set threshold / Gemini options, and click **Analyze**. Use **Change data source** in the sidebar to return to the landing screen.

The app runs **without** a Gemini key — scoring, heatmap, quadrant, and trend still work; rationales fall back to templates.

## Sample data schema

[`data/sample_customers.csv`](data/sample_customers.csv) — 30 synthetic customers.

**Identity / value:** `customer_id`, `name`, `segment`, `plan_tier`, `mrr`  
**Current signals:** `csat`, `nps`, `failed_payments`, `days_past_due`, `usage_drop_pct`, `ticket_count`, `escalated`, `last_transcript`  
**Prior-period signals:** `prev_csat`, `prev_nps`, `prev_failed_payments`, `prev_days_past_due`, `prev_usage_drop_pct`, `prev_ticket_count`, `prev_escalated`

### Why two snapshots?

A POC has no stored history. Prior-period columns let the **same scoring engine** compute `previous_risk_score`, so the trend delta is real — not hardcoded. In production, previous scores would come from stored historical runs.

## Assumptions

- Synthetic B2B SaaS-style accounts; no real client data.
- Sentiment is keyword/phrase based (fast, transparent); Gemini adds narrative reasoning, not the score itself.
- Weights: sentiment 30%, CSAT/NPS 20%, billing 20%, usage 15%, tickets 15% (renormalized when signals are missing).
- Bands: Critical ≥75, High ≥55, Medium ≥35, else Watch.
- “Save First” = risk ≥55 and MRR ≥1000.

## Example input → output

**Input (excerpt — Aisha Rahman, C001):**

| Field | Value |
|---|---|
| MRR | 4200 (Enterprise) |
| CSAT / NPS | 2 / −20 (was 4 / 10) |
| Billing | 3 failed payments, 45 days past due |
| Usage drop | 62% |
| Tickets | 8, escalated |
| Transcript | “If this isn't resolved by Friday I'm cancelling and moving to a competitor.” |

**Output (typical):**

| Field | Value |
|---|---|
| Risk score | ~85+ (Critical) |
| Previous risk | materially lower → **↑ Rising** |
| Priority | **Save First** |
| Top drivers | sentiment, billing, usage |
| Suggested action | Senior CSM same-day outreach + retention credit / exec callback |

## Project layout

```
app.py                  # Streamlit UI
src/data_loader.py      # CSV load + schema validation
src/scoring.py          # Multi-signal engine (both snapshots)
src/gemini_client.py    # Gemini enrichment + fallback
data/sample_customers.csv
DECISIONS.md
requirements.txt
.env.example
```

## Enhancements included

1. Multi-signal correlation  
2. Risk heatmap (segment × signal)  
3. Suggested retention action  
4. Top-3 signal contribution breakdown  
5. Priority quadrant (risk × MRR)  
6. Data-completeness indicator  
7. Period-over-period trend arrow  
+ CSV worklist export and segment/plan/band filters
