# Decision Log — Intelligent Customer Signal Detector POC

A running record of the key decisions made while planning this POC, with rationale, so the reasoning is preserved for the build and the summary deck.

Last updated: 2026-08-11

---

## 1. POC selection

- **Decision:** Build the **Intelligent Customer Signal Detector** (not the Clinical Document Intelligence option).
- **Why:** Confirmed to Rakesh (Firstsource) via email; matches the attached brief `POC_Intelligent_Customer_Signal_Detector.docx`. The clinical-document brief was the second, unselected POC option.
- **Status:** Locked.

## 2. Track: Pro-Code

- **Decision:** Use the **Pro-Code track** — Python + LLM API + Pandas + Streamlit/Plotly.
- **Why:**
  - **Rubric fit:** 40% weight is on signal-detection logic and AI reasoning quality; a transparent, tunable scoring engine plus real LLM prompts demonstrates this far better than a black-box no-code node.
  - **Control + demo quality:** full ownership of output format, heatmap, and rationale wording. No-code tools (Lyzr / Retool / n8n) constrain layout and often gate features behind paid tiers.
  - **Portability:** a Git repo + `streamlit run app.py` yields a clean README, code snippets for the deck, and a free Streamlit Community Cloud deploy for the demo link.
- **Rejected alternative:** No-Code track — only wins for zero-coding at the cost of control and possible paid limits.
- **Status:** Locked.

## 3. LLM provider: Google Gemini (free tier)

- **Decision:** Use **Google Gemini** via `google-generativeai` (`gemini-1.5-flash` / `gemini-2.0-flash`); user supplies the API key.
- **Why:** Free tier available; strong enough for short rationale + retention-action generation. Key supplied via `.env` / Streamlit secrets.
- **Design safeguard:** Deterministic heuristic scoring runs first (demo-safe); Gemini only enriches rationale/action. Graceful fallback to a template rationale if no key or API failure.
- **Status:** Locked.

## 4. Repo scope: app + README + sample data only

- **Decision:** This repo delivers the **Streamlit app, README, and sample data**.
- **Out of scope here:** the 5-slide summary deck and the demo recording / hosted link — handled separately by the user.
- **Status:** Locked.

## 5. Target user & scale

- **Decision:** Design for a **small customer operations / retention team** (single-digit analysts + a lead) triaging a book of hundreds of customers.
- **Implications:** UI optimizes the "what do I act on in the next hour" workflow; must degrade gracefully via sorting/filtering/thresholds. Demo dataset ~30 synthetic customers.
- **Note:** Direct users = the ops team (the operators). Subjects = the customers being scored (the book of business).
- **Status:** Locked.

## 6. Optional enhancements: all in, plus additions

- **Decision:** Include all three brief-listed optional enhancements plus high-value additions.
  1. Multi-signal correlation (weighted 0–100 score)
  2. Visual risk heatmap (Plotly, segment x signal type)
  3. Suggested retention action per flag (Gemini)
  4. Signal contribution breakdown (top 3 drivers) — trust-builder, satisfies "with reasoning"
  5. Priority quadrant (risk x customer value via `mrr` / `plan_tier`) — "save first"
  6. Confidence / data-completeness indicator
  7. Trend arrow (period-over-period risk delta) — hits "before they escalate" goal
- **Stretch (only if time allows):** one-click CSV export / worklist; segment + plan filters with adjustable threshold slider.
- **Status:** Locked (1–7 in scope; stretch conditional).

## 7. Trend data: two-snapshot model (Option A)

- **Problem:** A POC has no historical runs, so there is no real "previous risk score."
- **Decision:** Ship **two time slices** per customer in the sample data — prior-period signals (`prev_*`) and current signals. Run the **same scoring engine** on both.
- **Why:** `previous_risk_score` is then genuinely computed by our own system (not hardcoded), so the current-vs-previous delta is real and defensible in the demo.
- **Rejected alternative (Option B):** drop the trend arrow and score only the current snapshot — simpler, but loses the brief's headline "identify issues before they escalate" story.
- **Production note:** in a real deployment the previous score is read from stored historical runs, not a second column. This will be stated in the README.
- **Status:** Locked.

---

## Reference: planned tech stack

- **Language / data:** Python, Pandas
- **AI:** Google Gemini (`google-generativeai`)
- **UI / viz:** Streamlit, Plotly
- **Config:** `.env` / Streamlit secrets for the API key
- **Run:** `streamlit run app.py`
