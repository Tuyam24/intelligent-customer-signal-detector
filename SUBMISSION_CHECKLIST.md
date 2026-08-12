# Submission checklist vs. POC brief

| Brief requirement | Status | Evidence |
|---|---|---|
| Accept customer data (structured + text transcripts) | Done | Landing: AI sample CSV or personal CSV upload; transcripts in `last_transcript` |
| Analyse sentiment / behavioural patterns | Done | Keyword sentiment + CSAT/NPS, billing, usage, tickets in `src/scoring.py` |
| Prioritised list of at-risk customers with reasoning | Done | Sorted table: risk, band, top drivers, AI rationale |
| Optional: multi-signal correlation | Done | Weighted 5-signal score |
| Optional: visual risk heatmap | Done | Plotly segment × signal heatmap |
| Optional: suggested retention action | Done | Gemini / heuristic `suggested_action` |
| Output: signal summary + risk/urgency + AI rationale | Done | Dashboard table + customer detail |
| One-page README (approach, tools, assumptions, I/O example) | Done | `README.md` |
| Sample / synthetic data OK | Done | `data/sample_customers.csv` |
| Pro-Code: Python + LLM + Pandas + Streamlit/Plotly | Done | Stack as documented |
| Working demo (hosted link or ≤3 min recording) | You do | Record using `DEMO_VIDEO_TRANSCRIPT.md` |
| Five-slide summary deck | Done | `deliverables/Tuyam_Intelligent_Customer_Signal_Detector_IN.pptx` |
| Supporting docs / sample I/O | Done | README, DATA_DICTIONARY, DECISIONS, template CSV |

**Still on you before email submit:** screen recording (or hosted Streamlit link) + send package to Rakesh with subject `Tuyam_Intelligent Customer Signal Detector_IN`.
