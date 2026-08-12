# Data Dictionary — Intelligent Customer Signal Detector

This document explains every column in the **input** CSV, how **previous-period** columns relate to **current** ones, how they feed the **scoring engine**, and what appears in the **output** table.

---

## Big picture

```text
INPUT CSV (one row = one customer)
├── Identity / value fields          → who they are, how valuable
├── Current-period signals           → this month's health
└── Previous-period signals (prev_*) → last month's health (same metrics)

        │
        ▼  same scoring engine runs twice
┌───────────────────┐     ┌───────────────────┐
│ Score CURRENT     │     │ Score PREVIOUS    │
│ → risk_score      │     │ → previous_risk   │
└─────────┬─────────┘     └─────────┬─────────┘
          │                         │
          └───────────┬─────────────┘
                      ▼
              risk_delta + trend
                      │
                      ▼
         Gemini rationale + suggested action
                      │
                      ▼
                 OUTPUT TABLE
```

**Rule of thumb:** `prev_X` is the same metric as `X`, just measured one period earlier. We do **not** invent a previous risk score — we compute it by running the same engine on the `prev_*` fields.

---

## 1. Input table — identity & value

These columns describe the customer. They are **not** risk signals themselves; they are used for filtering, display, and the priority quadrant.

| Column | Type | Meaning | How it is used |
|---|---|---|---|
| `customer_id` | text | Unique ID (e.g. `C001`) | Key in UI / export |
| `name` | text | Customer / contact name | Display |
| `segment` | text | `Enterprise` / `Mid-Market` / `SMB` | Filters + heatmap rows |
| `plan_tier` | text | `Enterprise` / `Pro` / `Starter` | Filters |
| `mrr` | number | Monthly recurring revenue ($) | **Value axis** of priority quadrant. High risk + MRR ≥ 1000 → **Save First** |

**Correlation:** `mrr` × `risk_score` → `priority_bucket`  
- High risk (≥55) + high MRR (≥1000) → **Save First**  
- High risk + lower MRR → **Stabilize**  
- Low risk + high MRR → **Nurture**  
- Low risk + low MRR → **Monitor**

---

## 2. Input table — current-period signals

These describe the customer **right now**. Each maps into one of five internal signals that are weighted into `risk_score`.

| Input column | Type | Meaning | Maps to signal | How it raises risk |
|---|---|---|---|---|
| `last_transcript` | text | Latest support chat / complaint note | **sentiment** (weight 30%) | Churn phrases (`cancel`, `refund`, `competitor`, …) and negative words raise score; positive words (`thank`, `love`, …) lower it |
| `csat` | 1–5 | Customer satisfaction | **csat_nps** (weight 20%) | Lower CSAT → higher risk. CSAT 1 ≈ max risk, CSAT 5 ≈ zero |
| `nps` | −100–100 | Net Promoter Score | **csat_nps** (weight 20%) | Lower NPS → higher risk. Combined with CSAT as an average when both present |
| `failed_payments` | count | Failed / declined payments this period | **billing** (weight 20%) | Each failure adds risk (capped) |
| `days_past_due` | days | How long invoices are overdue | **billing** (weight 20%) | More days overdue → higher billing risk |
| `usage_drop_pct` | % | Drop in product usage vs baseline | **usage** (weight 15%) | Higher drop % → higher risk |
| `ticket_count` | count | Support tickets this period | **tickets** (weight 15%) | More tickets → higher risk |
| `escalated` | 0/1 | Whether any ticket was escalated | **tickets** (weight 15%) | `1` adds a large ticket-risk bump |

### Signal → weight summary

| Signal | Weight | Built from |
|---|---|---|
| sentiment | 30% | `last_transcript` |
| csat_nps | 20% | `csat` + `nps` |
| billing | 20% | `failed_payments` + `days_past_due` |
| usage | 15% | `usage_drop_pct` |
| tickets | 15% | `ticket_count` + `escalated` |

If a signal is missing (empty cell), its weight is **renormalized away** so sparse rows are not unfairly scored low — and `completeness` drops.

---

## 3. Input table — previous-period signals (`prev_*`)

Same metrics as current, from the **prior period** (e.g. last month). Used only to compute `previous_risk_score` and the trend.

| Previous column | Equivalent current column | Same meaning as |
|---|---|---|
| `prev_csat` | `csat` | Satisfaction last period |
| `prev_nps` | `nps` | NPS last period |
| `prev_failed_payments` | `failed_payments` | Failed payments last period |
| `prev_days_past_due` | `days_past_due` | Overdue days last period |
| `prev_usage_drop_pct` | `usage_drop_pct` | Usage drop last period |
| `prev_ticket_count` | `ticket_count` | Tickets last period |
| `prev_escalated` | `escalated` | Escalation last period |

**There is no `prev_transcript`.** Prior-period scoring runs without sentiment (that signal is treated as missing for the previous snapshot).

### How previous correlates to current

| Pattern in data | What it means in the UI |
|---|---|
| Current signals worse than `prev_*` | Risk rises → **↑ Rising** |
| Current signals better than `prev_*` | Risk falls → **↓ Falling** |
| Roughly similar | **→ Stable** |

Example (Aisha Rahman, `C001`):

| Metric | Previous (`prev_*`) | Current | Direction |
|---|---|---|---|
| CSAT | 4 | 2 | worse |
| NPS | 10 | −20 | worse |
| Failed payments | 1 | 3 | worse |
| Days past due | 7 | 45 | worse |
| Usage drop % | 15 | 62 | worse |
| Tickets / escalated | 3 / 0 | 8 / 1 | worse |
| Transcript | *(none for prev)* | churn language (“cancelling”, “competitor”) | worse |

→ Previous risk low/medium, current risk **Critical**, trend **↑ Rising**, priority **Save First** (high MRR).

Example of recovery (`C029` Carlos Rivera): previous signals were bad; current are healthier → **↓ Falling**.

---

## 4. Output table — scored / UI columns

Produced after analysis. Shown in the prioritised table and detail panel.

### Risk & band

| Output column | Meaning | How computed |
|---|---|---|
| `risk_score` | 0–100 overall risk (current) | Weighted blend of the 5 signals from **current** columns |
| `band` | Urgency band | Critical ≥75 · High ≥55 · Medium ≥35 · else Watch |
| `previous_risk_score` | 0–100 risk last period | Same engine on **`prev_*`** columns |
| `risk_delta` | Change in risk | `risk_score − previous_risk_score` |
| `trend` | Arrow label | Δ ≥ +8 → ↑ Rising · Δ ≤ −8 → ↓ Falling · else → Stable |

### Drivers & data quality

| Output column | Meaning | How computed |
|---|---|---|
| `top_drivers` | Top 3 signals that contributed most to current risk | Sorted contributions, e.g. `billing (19.2), sentiment (16.8), tickets (15.0)` |
| `contrib_sentiment` … `contrib_tickets` | Exact points each signal added to the score | Used in the detail bar chart |
| `completeness` | 0–1 fraction of the 5 signals present | Empty cells lower this |
| `completeness_label` | High / Medium / Low | High ≥0.85 · Medium ≥0.5 · else Low — tells analysts when to trust the score |

### Priority & AI enrichment

| Output column | Meaning | How computed |
|---|---|---|
| `priority_bucket` | Who to act on first | From `risk_score` × `mrr` (see §1) |
| `urgency_label` | Immediate / Urgent / Soon / Routine | From Gemini (or heuristic fallback) |
| `rationale` | Short “why flagged” explanation | Gemini reads the signal summary; fallback builds a template from band + drivers + trend |
| `suggested_action` | Concrete next step for ops | Gemini / heuristic (e.g. “senior CSM same-day callback”) |
| `source` | `gemini` or `heuristic` | Whether AI or template produced the text |

---

## 5. Cell-by-cell correlation map

Quick lookup: **this input cell affects these outputs**.

| If this input changes… | These outputs move |
|---|---|
| `last_transcript` (more churn words) | ↑ `risk_score`, may change `band`, appears in `top_drivers` as sentiment, shapes `rationale` |
| `csat` ↓ or `nps` ↓ | ↑ csat_nps contribution → ↑ `risk_score` |
| `failed_payments` ↑ or `days_past_due` ↑ | ↑ billing contribution → ↑ `risk_score` |
| `usage_drop_pct` ↑ | ↑ usage contribution → ↑ `risk_score` |
| `ticket_count` ↑ or `escalated` = 1 | ↑ tickets contribution → ↑ `risk_score` |
| Any current cell empty | ↓ `completeness` / `completeness_label`; that signal’s weight redistributed |
| Any `prev_*` worse than current | ↓ `previous_risk_score` relative to current → ↑ `risk_delta` → **↑ Rising** |
| Any `prev_*` better than current (i.e. customer improved) | ↑ `previous_risk_score` relative to current → ↓ `risk_delta` → **↓ Falling** |
| `mrr` ↑ while risk stays high | May flip `priority_bucket` to **Save First** |

---

## 6. Visual outputs (not table columns, but derived from the same data)

| View | Built from | What it shows |
|---|---|---|
| Band metric cards | `band` counts | How many Critical / High / Medium / Watch |
| Risk heatmap | Average of raw signal scores by `segment` | Where risk concentrates (e.g. SMB billing hot) |
| Priority quadrant | `risk_score` (X) vs `mrr` (Y), colored by `priority_bucket` | Who is high-value *and* high-risk |
| Detail contribution bar | `contrib_*` for one customer | Why that customer’s score is high |

---

## 7. Worked mini-example

**Input row (simplified) — Zara Ahmed `C026`**

| | Current | Previous |
|---|---|---|
| CSAT / NPS | 1 / −45 | 2 / −10 |
| Failed payments / DPD | 3 / 35 | 1 / 14 |
| Usage drop | 65% | 30% |
| Tickets / escalated | 8 / 1 | 4 / 0 |
| Transcript | “Cancel immediately… refund” | — |
| MRR | 560 (Pro / Mid-Market) | — |

**Output (typical)**

| Field | Value | Why |
|---|---|---|
| `risk_score` / `band` | ~83 / Critical | Strong sentiment + billing + CSAT/NPS |
| `previous_risk_score` | ~44 | Prior period was already stressed but milder |
| `trend` | ↑ Rising | Delta ≈ +40 |
| `top_drivers` | sentiment, billing, csat_nps | Highest contributions |
| `priority_bucket` | Stabilize | High risk but MRR &lt; 1000 |
| `suggested_action` | Urgent retention outreach | From Gemini / heuristic |

---

## 8. Production note

In this POC, previous-period values live as `prev_*` columns in the same CSV.  
In a real system you would:

1. Run the scorer daily/weekly and **store** each run’s `risk_score`.  
2. Read last run’s score as `previous_risk_score` (no `prev_*` columns needed).  
3. Keep current CRM / billing / support fields as the live input only.
