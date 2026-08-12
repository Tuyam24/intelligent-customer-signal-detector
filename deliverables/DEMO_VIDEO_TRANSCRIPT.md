# Demo video transcript — Intelligent Customer Signal Detector

**Length target:** 2:30–3:00 (hard max 3:00)  
**Format:** Screen recording of `http://localhost:8501` + your voice  
**Before recording:** `streamlit run app.py` · start on the **landing** screen · Gemini key loaded · optional: uncheck Enrich first for speed, then re-check once for AI rationale

Stage directions are in *(italics parentheses)*. Say the spoken lines normally.

---

## 0:00–0:18 · Hook + problem

*(Show landing page — dark theme, hero title “Intelligent Customer Signal Detector” fully visible. Cursor idle near the title.)*

> Hi — I’m Tuyam. This is my POC for Firstsource: the **Intelligent Customer Signal Detector**.  
> Customer ops usually find out too late — after escalations or cancellations. Signals already exist in chat, billing, and CSAT, but they’re siloed.  
> This prototype correlates those signals and gives retention teams a **ranked** early-warning list.

---

## 0:18–0:40 · Data input (landing)

*(Point toward the two choice cards — left “AI-generated sample data”, right “Use my own data”.)*

> First screen: choose your data source.  
> Either load the **AI-generated sample** — about thirty synthetic customers with current and prior-period signals —  
> or **upload your own CSV**.

*(Point toward “Reference — how your CSV should look”; briefly open the expander to show column guide / example rows.)*

> Own data? The page shows exactly how the CSV should look — column guide, examples, and a downloadable template.

*(Click the red button “Use AI-generated sample data”.)*

> For the demo I’ll use the sample.

---

## 0:40–1:05 · Analyze + staged loader

*(Dashboard loads. Point toward the left sidebar briefly.)*

> Sidebar: Gemini key, risk threshold, and Enrich toggle. Threshold thirty-five — only at-or-above that hit the worklist.

*(Point toward / click the red “Analyze” button.)*

> Click **Analyze**.

*(Hold on the staged loader — Ingest → Score → Correlate → Enrich → Done. Point toward the step chips and the customer name as enrichment progresses.)*

> You’ll see what’s happening live — ingest, multi-signal scoring, period correlation, then Gemini enriching each flagged account. No black box wait.

*(Loader finishes; dashboard sections appear.)*

---

## 1:05–1:35 · Overview — who to call first

*(Point toward the bordered **Overview** section — band cards Critical / High / Medium / Watch / Save First, then the lower KPIs.)*

> **Overview** is the portfolio snapshot: risk bands, how many are rising, and revenue at risk.

*(Point toward “Who needs attention now” — the ranked hot-list with # column.)*

> Below that: **Who needs attention now** — Critical and High accounts, **ranked number one, two, three** by risk.  
> So an analyst immediately sees who to call first, not a wall of numbers.

*(Point at rank #1 — typically Zara Ahmed if Critical.)*

> Rank one is the highest-risk customer overall.

---

## 1:35–2:00 · Signals — heatmap + quadrant (with summaries)

*(Scroll to the **Signals** section. Point toward the left chart, then the bold summary line under it.)*

> **Signals** section. The **heatmap** shows where risk concentrates by segment and signal.  
> Under it: a one-line **data summary** of the hottest spot — then a short “how to read” hint.

*(Point toward the right chart “Priority quadrant”, then the two-line summary under it.)*

> The **priority quadrant** is risk versus MRR. Top-right = high risk and high value.  
> The caption is deliberate: **Protect revenue first** names the Save First accounts — for example Aisha Rahman —  
> and separately **Highest risk overall** names the Critical account even if MRR is lower — for example Zara Ahmed.  
> Risk ranking and revenue ranking are not the same — both are visible.

---

## 2:00–2:25 · Prioritised signal summary

*(Scroll to “Prioritised signal summary”. Point at the # Rank column, then Risk / Band / Trend / Priority / Top drivers / AI rationale / Suggested action.)*

> Core deliverable from the brief: a **prioritised signal summary**.  
> Table is ranked — hash one is highest risk — with score, band, trend versus last period, top drivers, AI rationale, and suggested action.

*(Point toward a Save First / Rising row if visible — e.g. Aisha — then glance back at Overview rank #1 if different.)*

> Ops can sort attention by risk, or by revenue impact via the Priority column. Export CSV for the worklist when ready.

---

## 2:25–2:50 · Customer detail + close

*(Scroll to **Customer detail**. Point toward the scrollable ranked list on the left, scroll it once, then click **Details** on the top-risk account — e.g. Zara Ahmed.)*

> Customer detail is a ranked, scrollable list — click **Details** on any account and the full reasoning trail opens beside it.

*(Point toward Risk vs Previous, Trend, then AI rationale / suggested action, then the contribution bar chart.)*

> Same scoring engine on current and prior snapshots — so the trend is real.  
> Gemini explains *why* they’re flagged; the contribution chart shows which signals drove the score.

*(Cursor back to Overview ranks or title.)*

> End to end: data in → scored and correlated → ranked signal summary out.  
> Pro-Code: Python, Pandas, Gemini, Streamlit.  
> Next if we had more time: stored run history, live CRM connectors, hosted deploy.  
> Thanks for watching.

---

## Recording tips

1. Use 1920×1080; hide personal bookmarks if possible.  
2. The Streamlit **Deploy** bar is hidden in the app CSS — title should sit fully in view; if you still see it, hard-refresh once before recording.  
3. **Pause on the loader** for 3–4 seconds so the Ingest / Score / Correlate / Enrich steps are readable on camera.  
4. When you hit the quadrant summary, **point at both lines** (Protect revenue first **and** Highest risk overall) — that clarity is a deliberate demo beat.  
5. If Gemini is slow, record Analyze once with Enrich **off** for the flow, then a 10-second cutaway with Enrich **on** showing one AI rationale — still keep total ≤3:00.  
6. Speak slightly slower than normal; leave 1 second of silence after each click.  
7. Do **not** show the full API key — keep the field masked.  
8. File name suggestion: `Tuyam_Intelligent_Customer_Signal_Detector_Demo.mp4`

## Spoken word count check

Roughly 390–430 words ≈ 2:40–3:00 at a calm demo pace. Trim the CSV reference expander scroll if you run long; keep the Overview ranks + quadrant two-line caption — those are the clarity beats.
