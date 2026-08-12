"""Intelligent Customer Signal Detector — Streamlit UI."""

from __future__ import annotations

import html
import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv

from src.data_loader import DEFAULT_SAMPLE, REQUIRED_COLS, load_customers, load_customers_from_upload
from src.gemini_client import enrich_flagged
from src.scoring import analyze_customers, heatmap_matrix

load_dotenv()

st.set_page_config(
    page_title="Customer Signal Detector",
    page_icon="C",
    layout="wide",
    initial_sidebar_state="expanded",
)

SCHEMA_HINT = (
    "Required columns: `customer_id`, `name`, `segment`, `plan_tier`, `mrr`, "
    "current signals (`csat`, `nps`, `failed_payments`, `days_past_due`, "
    "`usage_drop_pct`, `ticket_count`, `escalated`, `last_transcript`), "
    "and prior-period `prev_*` counterparts. See DATA_DICTIONARY.md."
)

BAND_COLORS = {
    "Critical": "#E5484D",
    "High": "#F5A524",
    "Medium": "#EAB308",
    "Watch": "#22C55E",
}
PRIORITY_COLORS = {
    "Save First": "#E5484D",
    "Stabilize": "#F5A524",
    "Nurture": "#3B82F6",
    "Monitor": "#667085",
}


def _inject_styles() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=IBM+Plex+Sans:wght@400;500;600&display=swap');
        :root {
            --bg: #0B1220;
            --surface: #141C2B;
            --surface-2: #182236;
            --border: #232E42;
            --text: #E6EAF2;
            --muted: #9AA6B8;
            --accent: #E5484D;
            --accent-hover: #F0666A;
        }
        html, body, [class*="css"] {
            font-family: 'IBM Plex Sans', sans-serif;
            color: var(--text);
        }
        .stApp { background: var(--bg); }
        /* Hide the fixed Streamlit toolbar so it can't overlap the hero title */
        header[data-testid="stHeader"] { display: none !important; }
        div[data-testid="stToolbar"] { display: none !important; }
        div[data-testid="stDecoration"] { display: none !important; }
        h1, h2, h3, h4 {
            font-family: 'DM Sans', sans-serif !important;
            letter-spacing: -0.02em;
            color: var(--text) !important;
        }
        .block-container { padding-top: 2.2rem !important; padding-bottom: 3rem; }

        /* Hero */
        .hero {
            background: linear-gradient(135deg, #101B2E 0%, #16243B 60%, #1B2E49 100%);
            border: 1px solid var(--border);
            border-radius: 16px;
            padding: 1.4rem 1.6rem;
            margin-bottom: 1.2rem;
        }
        .hero h1 { margin: 0 0 0.3rem 0 !important; font-size: 1.9rem !important; line-height: 1.35 !important; padding: 0.1rem 0 0.25rem 0 !important; overflow: visible !important; }
        .hero p { margin: 0; color: var(--muted); font-size: 1rem; }
        .hero .pills { margin-top: 0.85rem; }

        /* Section header */
        .section-head { display: flex; align-items: center; gap: 0.7rem; margin: 0.2rem 0 0.7rem 0; }
        .section-head .bar { width: 4px; height: 34px; border-radius: 4px; background: var(--accent); display: inline-block; }
        .section-head .s-title { font-family: 'DM Sans', sans-serif; font-weight: 700; font-size: 1.15rem; color: var(--text); }
        .section-head .s-cap { color: var(--muted); font-size: 0.85rem; margin-top: 1px; }

        /* Pills / chips */
        .pill {
            display: inline-block; padding: 3px 11px; border-radius: 999px;
            font-size: 0.78rem; font-weight: 600; margin-right: 6px;
            background: var(--surface-2); border: 1px solid var(--border); color: var(--text);
        }
        .pill.accent { background: rgba(229,72,77,0.15); border-color: rgba(229,72,77,0.4); color: #FCA5A8; }

        /* Metric cards */
        div[data-testid="stMetric"] {
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 12px;
            padding: 0.9rem 1rem;
        }
        div[data-testid="stMetric"] [data-testid="stMetricLabel"],
        div[data-testid="stMetric"] [data-testid="stMetricLabel"] p {
            color: var(--muted) !important;
            opacity: 1 !important;
            font-weight: 600 !important;
        }
        div[data-testid="stMetric"] [data-testid="stMetricValue"] {
            color: var(--text) !important;
            font-weight: 700 !important;
        }

        /* Bordered containers as section cards */
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background: var(--surface);
            border-radius: 14px !important;
            border: 1px solid var(--border) !important;
        }

        /* Choice cards (landing) */
        .choice-card {
            border: 1px solid var(--border);
            border-radius: 14px;
            padding: 1.25rem 1.35rem;
            background: var(--surface-2);
            min-height: 170px;
        }
        .choice-card h3 { margin-top: 0; margin-bottom: 0.5rem; color: var(--text); }
        .choice-card p { color: var(--muted); font-size: 0.95rem; line-height: 1.5; }
        .choice-card code, .choice-card .mono { color: #FCA5A8; }

        /* Badges for risk bands */
        .badge { padding: 2px 10px; border-radius: 999px; font-size: 0.78rem; font-weight: 700; color: #0B1220; }
        .b-critical { background: #E5484D; color: #fff; }
        .b-high { background: #F5A524; }
        .b-medium { background: #EAB308; }
        .b-watch { background: #22C55E; }

        /* Customer picker list */
        .cust-row {
            display: flex; align-items: center; gap: 0.6rem;
            padding: 0.45rem 0.6rem; border-radius: 10px;
            background: var(--surface-2); border: 1px solid var(--border);
            margin-bottom: 0.25rem;
        }
        .cust-row.sel { border-color: var(--accent); background: rgba(229,72,77,0.12); }
        .cust-row .c-rk {
            font-family: 'DM Sans', sans-serif; font-weight: 700; font-size: 0.8rem;
            color: var(--muted); min-width: 20px; text-align: center;
        }
        .cust-row.sel .c-rk { color: #FCA5A8; }
        .cust-row .c-nm { font-weight: 600; font-size: 0.9rem; color: var(--text); line-height: 1.25; }
        .cust-row .c-meta { color: var(--muted); font-size: 0.75rem; }
        .cust-row .c-sc { margin-left: auto; font-family: 'DM Sans', sans-serif; font-weight: 700; font-size: 0.95rem; }
        .cust-list-head {
            display: flex; justify-content: space-between; align-items: baseline;
            margin-bottom: 0.4rem;
        }

        /* Sidebar */
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #0C1626 0%, #101E33 100%);
            border-right: 1px solid var(--border);
        }
        [data-testid="stSidebar"] * { color: var(--text); }
        [data-testid="stSidebar"] .stCaption, [data-testid="stSidebar"] label { color: var(--muted) !important; }

        /* Buttons */
        .stButton > button, .stDownloadButton > button {
            border-radius: 10px;
            border: 1px solid var(--border);
            font-weight: 600;
        }
        .stButton > button[kind="primary"] {
            background: var(--accent);
            border-color: var(--accent);
        }
        .stButton > button[kind="primary"]:hover {
            background: var(--accent-hover);
            border-color: var(--accent-hover);
        }

        /* Multiselect tags */
        span[data-baseweb="tag"] { background: var(--accent) !important; }

        /* Dataframe surface */
        div[data-testid="stDataFrame"] { border: 1px solid var(--border); border-radius: 12px; }

        /* Pretty loader */
        .loader-card {
            background: linear-gradient(135deg, #101B2E 0%, #16243B 100%);
            border: 1px solid var(--border);
            border-radius: 16px;
            padding: 1.3rem 1.5rem;
            margin: 0.4rem 0 1rem 0;
        }
        .loader-top { display: flex; align-items: center; gap: 0.8rem; margin-bottom: 0.35rem; }
        .loader-spinner {
            width: 22px; height: 22px; border-radius: 50%;
            border: 3px solid rgba(229,72,77,0.25);
            border-top-color: var(--accent);
            animation: spin 0.8s linear infinite;
            flex: 0 0 auto;
        }
        @keyframes spin { to { transform: rotate(360deg); } }
        .loader-title { font-family: 'DM Sans', sans-serif; font-weight: 700; font-size: 1.05rem; color: var(--text); }
        .loader-sub { color: var(--muted); font-size: 0.88rem; margin-left: 2.6rem; margin-bottom: 0.7rem; }
        .loader-sub b { color: #FCA5A8; font-weight: 600; }
        .loader-steps { display: flex; flex-wrap: wrap; gap: 0.5rem; margin-left: 2.6rem; }
        .lstep {
            display: inline-flex; align-items: center; gap: 0.4rem;
            padding: 4px 12px; border-radius: 999px; font-size: 0.8rem; font-weight: 600;
            background: var(--surface-2); border: 1px solid var(--border); color: var(--muted);
        }
        .lstep .dot { width: 8px; height: 8px; border-radius: 50%; background: #3A465C; }
        .lstep.active { color: var(--text); border-color: rgba(229,72,77,0.5); background: rgba(229,72,77,0.12); }
        .lstep.active .dot { background: var(--accent); animation: pulse 1s ease-in-out infinite; }
        .lstep.done { color: #A7F3C0; border-color: rgba(34,197,94,0.4); background: rgba(34,197,94,0.10); }
        .lstep.done .dot { background: #22C55E; }
        @keyframes pulse { 0%,100% { opacity: 1; } 50% { opacity: 0.35; } }
        .loader-bar { height: 8px; border-radius: 999px; background: var(--surface-2); margin: 0.9rem 0 0 2.6rem; overflow: hidden; }
        .loader-bar > span { display: block; height: 100%; background: linear-gradient(90deg, #E5484D, #F5A524); border-radius: 999px; transition: width 0.25s ease; }

        /* Hot-list table (overview) */
        .hot-table { width: 100%; border-collapse: separate; border-spacing: 0 6px; font-size: 0.9rem; }
        .hot-table thead th {
            text-align: left; color: var(--muted); font-weight: 600; font-size: 0.78rem;
            text-transform: uppercase; letter-spacing: 0.03em; padding: 0 12px 2px 12px;
        }
        .hot-table tbody tr { background: var(--surface-2); }
        .hot-table tbody td { padding: 10px 12px; border-top: 1px solid var(--border); border-bottom: 1px solid var(--border); }
        .hot-table tbody td:first-child { border-left: 1px solid var(--border); border-radius: 10px 0 0 10px; }
        .hot-table tbody td:last-child { border-right: 1px solid var(--border); border-radius: 0 10px 10px 0; }
        .hot-table .c-rank { font-family: 'DM Sans', sans-serif; font-weight: 700; color: var(--muted); width: 30px; text-align: center; }
        .hot-table .c-name { font-weight: 600; color: var(--text); }
        .hot-table .c-sub { color: var(--muted); font-size: 0.78rem; font-weight: 400; margin-top: 2px; }
        .hot-table .c-risk { font-family: 'DM Sans', sans-serif; font-weight: 700; font-size: 1.1rem; color: #FCA5A8; }
        .hot-table .c-drv { color: var(--muted); font-size: 0.82rem; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def section(title: str, caption: str = "") -> None:
    st.markdown(
        f'<div class="section-head"><span class="bar"></span>'
        f'<div><div class="s-title">{title}</div>'
        f'<div class="s-cap">{caption}</div></div></div>',
        unsafe_allow_html=True,
    )


def _hero() -> None:
    st.markdown(
        """
        <div class="hero">
          <h1>Intelligent Customer Signal Detector</h1>
          <p>Prioritised early-warning view for customer operations &amp; retention teams —
          multi-signal risk scoring with AI rationale.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


STAGES = ["Ingest", "Score", "Correlate", "Enrich", "Done"]


def _loader_html(active_idx: int, title: str, sub: str, pct: int) -> str:
    chips = []
    for i, name in enumerate(STAGES):
        cls = "lstep"
        if i < active_idx:
            cls += " done"
        elif i == active_idx:
            cls += " active"
        chips.append(f'<span class="{cls}"><span class="dot"></span>{name}</span>')
    steps = "".join(chips)
    pct = max(0, min(100, pct))
    return f"""
    <div class="loader-card">
      <div class="loader-top">
        <div class="loader-spinner"></div>
        <div class="loader-title">{title}</div>
      </div>
      <div class="loader-sub">{sub}</div>
      <div class="loader-steps">{steps}</div>
      <div class="loader-bar"><span style="width:{pct}%"></span></div>
    </div>
    """


def _render_loader(placeholder, active_idx: int, title: str, sub: str, pct: int) -> None:
    placeholder.markdown(
        _loader_html(active_idx, title, sub, pct), unsafe_allow_html=True
    )


def _run_analysis(raw_df, threshold, api_key, use_gemini):
    """Run scoring + enrichment behind a staged, animated loader."""
    placeholder = st.empty()
    live = bool(use_gemini and api_key)

    _render_loader(placeholder, 0, "Ingesting data…",
                   f"Reading <b>{len(raw_df)}</b> customer records.", 6)
    _render_loader(placeholder, 1, "Scoring multi-signal risk…",
                   "Weighing sentiment, CSAT/NPS, billing, usage and tickets.", 22)
    scored = analyze_customers(raw_df)

    _render_loader(placeholder, 2, "Correlating snapshots…",
                   "Comparing current vs. prior period for trend and priority.", 42)

    total_flagged = int((scored["risk_score"] >= threshold).sum())
    enrich_title = "Enriching with Gemini…" if live else "Generating rationales…"
    base_sub = ("AI is writing rationale + retention actions for flagged customers."
                if live else "Building heuristic rationale + retention actions.")

    state = {"done": 0}

    def cb(done, total, name, stage):
        state["done"] = done
        frac = done / max(total, 1)
        pct = 45 + int(frac * 50)  # 45 → 95
        if stage == "enrich":
            sub = f"{base_sub}<br/>Analyzing <b>{name}</b> — {done}/{total} records"
        else:
            sub = f"Skipping low-risk <b>{name}</b> — {done}/{total} records"
        _render_loader(placeholder, 3, enrich_title, sub, pct)

    _render_loader(placeholder, 3, enrich_title,
                   f"{base_sub}<br/>Flagged for review: <b>{total_flagged}</b>", 45)
    results = enrich_flagged(
        scored,
        threshold=threshold,
        api_key=(api_key if live else None),
        progress_callback=cb,
    )

    _render_loader(placeholder, 4, "Analysis complete",
                   f"Scored <b>{len(results)}</b> customers · "
                   f"<b>{total_flagged}</b> flagged for review.", 100)
    placeholder.empty()
    return results


def _style_fig(fig):
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font_color="#E6EAF2",
        title_font_color="#E6EAF2",
        margin=dict(l=10, r=10, t=50, b=10),
    )
    return fig


@st.cache_data(show_spinner=False)
def _load_default() -> pd.DataFrame:
    return load_customers(DEFAULT_SAMPLE)


def _init_session() -> None:
    defaults = {
        "data_source": None,
        "raw_df": None,
        "source_label": None,
        "results": None,
        "threshold": 35,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _reset_to_landing() -> None:
    st.session_state.data_source = None
    st.session_state.raw_df = None
    st.session_state.source_label = None
    st.session_state.results = None


def _band_counts(df: pd.DataFrame) -> dict:
    return df["band"].value_counts().to_dict()


def _render_heatmap(scored: pd.DataFrame) -> None:
    matrix = heatmap_matrix(scored)
    fig = px.imshow(
        matrix,
        text_auto=True,
        aspect="auto",
        color_continuous_scale="YlOrRd",
        labels=dict(color="Avg risk"),
        title="Risk heatmap — average signal strength by segment",
    )
    fig.update_layout(height=330)
    st.plotly_chart(_style_fig(fig), use_container_width=True)


def _render_quadrant(scored: pd.DataFrame) -> None:
    plot_df = scored.copy()
    plot_df["mrr"] = plot_df["mrr"].fillna(0)
    fig = px.scatter(
        plot_df,
        x="risk_score",
        y="mrr",
        color="priority_bucket",
        hover_name="name",
        hover_data=["customer_id", "band", "trend", "segment"],
        title="Priority quadrant — risk vs. customer value (MRR)",
        color_discrete_map=PRIORITY_COLORS,
    )
    fig.add_vline(x=55, line_dash="dash", line_color="#3A465C")
    fig.add_hline(y=1000, line_dash="dash", line_color="#3A465C")
    fig.update_layout(height=330)
    st.plotly_chart(_style_fig(fig), use_container_width=True)


def _band_badge(band: str) -> str:
    cls = {
        "Critical": "b-critical",
        "High": "b-high",
        "Medium": "b-medium",
        "Watch": "b-watch",
    }.get(band, "b-watch")
    return f'<span class="badge {cls}">{html.escape(str(band))}</span>'


def _render_overview(results: pd.DataFrame, active_threshold: int) -> None:
    """Rich portfolio overview: band counts + risk KPIs + who-needs-attention list."""
    counts = _band_counts(results)
    total = len(results)
    at_risk = results[results["risk_score"] >= active_threshold]
    n_at_risk = len(at_risk)
    high_plus = results[results["band"].isin(["Critical", "High"])]
    mrr_at_risk = float(high_plus["mrr"].fillna(0).sum())
    rising = int((results["trend"].astype(str).str.contains("Rising")).sum())
    save_first = int((results["priority_bucket"] == "Save First").sum())
    avg_risk = float(results["risk_score"].mean()) if total else 0.0

    # Band counts row (colored captions via markdown above metrics)
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Critical", counts.get("Critical", 0), help="Risk >= 75 — act immediately")
    m2.metric("High", counts.get("High", 0), help="Risk 55-74 — outreach within 48h")
    m3.metric("Medium", counts.get("Medium", 0), help="Risk 35-54 — watchlist")
    m4.metric("Watch", counts.get("Watch", 0), help="Risk < 35 — healthy")
    m5.metric("Save First", save_first, help="High risk AND high MRR")

    # Risk KPI row — the "so what"
    k1, k2, k3, k4 = st.columns(4)
    pct = (n_at_risk / total * 100) if total else 0
    k1.metric("At-risk customers", n_at_risk, f"{pct:.0f}% of book",
              delta_color="inverse", help=f"At/above threshold {active_threshold}")
    k2.metric("Rising risk", rising, "vs. prior period",
              delta_color="inverse", help="Customers whose risk increased since last snapshot")
    k3.metric("Revenue at risk", f"${mrr_at_risk:,.0f}", "Critical + High MRR",
              delta_color="inverse", help="Monthly recurring revenue in high-risk accounts")
    k4.metric("Avg risk score", f"{avg_risk:.1f}", help="Mean risk across the whole book")

    # Who needs attention now — top high-risk accounts
    st.markdown("**Who needs attention now** — top accounts by risk (Critical / High)")
    top = high_plus.sort_values("risk_score", ascending=False).head(6)
    if top.empty:
        st.success("No Critical or High-risk customers in the current data. Book looks healthy.")
        return

    rows_html = []
    for rank, r in enumerate(top.itertuples(), start=1):
        name = html.escape(str(r.name))
        seg = html.escape(str(r.segment))
        mrr = f"&#36;{float(getattr(r, 'mrr') or 0):,.0f}"
        risk = f"{r.risk_score:.0f}"
        trend = html.escape(str(r.trend))
        prio = html.escape(str(r.priority_bucket))
        drivers = html.escape(str(r.top_drivers))
        rows_html.append(
            f"<tr>"
            f"<td class='c-rank'>{rank}</td>"
            f"<td class='c-name'>{name}<div class='c-sub'>{seg} · {mrr}</div></td>"
            f"<td>{_band_badge(r.band)}</td>"
            f"<td class='c-risk'>{risk}</td>"
            f"<td>{trend}</td>"
            f"<td><span class='pill'>{prio}</span></td>"
            f"<td class='c-drv'>{drivers}</td>"
            f"</tr>"
        )
    table_html = (
        "<table class='hot-table'>"
        "<thead><tr>"
        "<th>#</th><th>Customer</th><th>Band</th><th>Risk</th><th>Trend</th><th>Priority</th><th>Top drivers</th>"
        "</tr></thead><tbody>"
        + "".join(rows_html)
        + "</tbody></table>"
    )
    st.markdown(table_html, unsafe_allow_html=True)
    st.caption(
        "Ranked highest-risk first. Red band = Critical (act today), amber = High. "
        "'Rising' trend + 'Save First' priority = call these before anything else."
    )


def _heatmap_summary(results: pd.DataFrame) -> str:
    """Data-driven takeaway for the heatmap."""
    matrix = heatmap_matrix(results)
    if matrix.empty:
        return "No segment data to summarise."
    # hottest single cell
    stacked = matrix.stack()
    seg, signal = stacked.idxmax()
    val = stacked.max()
    # highest-risk segment and signal overall
    top_seg = matrix.mean(axis=1).idxmax()
    top_signal = matrix.mean(axis=0).idxmax()
    return (
        f"**{seg}** scores highest on **{signal}** (avg {val:.0f}) — the single hottest spot. "
        f"Overall, **{top_seg}** is the riskiest segment and **{top_signal}** is the most "
        f"widespread driver across segments."
    )


def _quadrant_summary(results: pd.DataFrame, threshold: int) -> str:
    """Data-driven takeaway for the priority quadrant."""
    # Overall highest-risk account (any bucket) — the most at-risk customer.
    riskiest = results.sort_values("risk_score", ascending=False).iloc[0]
    riskiest_line = (
        f"**Highest risk overall:** **{html.escape(str(riskiest['name']))}** "
        f"(risk {riskiest['risk_score']:.0f}, {html.escape(str(riskiest['band']))}, "
        f"\\${float(riskiest['mrr'] or 0):,.0f} MRR)."
    )

    save = results[results["priority_bucket"] == "Save First"]
    n_save = len(save)
    if n_save:
        save_rev = float(save["mrr"].fillna(0).sum())
        top = save.sort_values("risk_score", ascending=False).iloc[0]
        top_mrr = float(top["mrr"] or 0)
        save_line = (
            f"**Protect revenue first (Save First):** {n_save} high-risk + high-value "
            f"account(s), **\\${save_rev:,.0f} MRR** at stake — top: "
            f"**{html.escape(str(top['name']))}** (risk {top['risk_score']:.0f}, \\${top_mrr:,.0f} MRR)."
        )
    else:
        n_high = int(results["band"].isin(["Critical", "High"]).sum())
        save_line = (
            f"**Protect revenue first (Save First):** none right now — "
            f"{n_high} account(s) are Critical/High but lower value (stabilise, no revenue emergency)."
        )
    return f"{save_line}  \n{riskiest_line}"


def _reference_columns_table() -> pd.DataFrame:
    """Human-readable column guide for personal uploads."""
    rows = [
        ("customer_id", "text", "Identity", "Unique ID, e.g. C001"),
        ("name", "text", "Identity", "Customer / contact name"),
        ("segment", "text", "Identity", "Enterprise | Mid-Market | SMB"),
        ("plan_tier", "text", "Identity", "Enterprise | Pro | Starter"),
        ("mrr", "number", "Value", "Monthly recurring revenue ($)"),
        ("csat", "1–5", "Current signal", "Satisfaction this period (blank OK)"),
        ("nps", "−100–100", "Current signal", "NPS this period (blank OK)"),
        ("failed_payments", "count", "Current signal", "Failed payments this period"),
        ("days_past_due", "days", "Current signal", "Overdue invoice days"),
        ("usage_drop_pct", "%", "Current signal", "Usage drop vs baseline"),
        ("ticket_count", "count", "Current signal", "Support tickets this period"),
        ("escalated", "0/1", "Current signal", "1 if any ticket escalated"),
        ("last_transcript", "text", "Current signal", "Latest chat / complaint note"),
        ("prev_csat", "1–5", "Previous period", "Same metric, prior period"),
        ("prev_nps", "−100–100", "Previous period", "Same metric, prior period"),
        ("prev_failed_payments", "count", "Previous period", "Same metric, prior period"),
        ("prev_days_past_due", "days", "Previous period", "Same metric, prior period"),
        ("prev_usage_drop_pct", "%", "Previous period", "Same metric, prior period"),
        ("prev_ticket_count", "count", "Previous period", "Same metric, prior period"),
        ("prev_escalated", "0/1", "Previous period", "Same metric, prior period"),
    ]
    return pd.DataFrame(rows, columns=["Column", "Type", "Group", "How it should look"])


def _render_landing() -> None:
    _hero()

    section("Choose your data source", "Start with the bundled AI-generated sample, or upload your own customer CSV.")

    col1, col2 = st.columns(2, gap="large")

    with col1:
        with st.container(border=True):
            st.markdown(
                f"""
                <div class="choice-card">
                  <h3>AI-generated sample data</h3>
                  <p>Load the synthetic demo dataset
                  (<span class="mono">{Path(DEFAULT_SAMPLE).name}</span>) — ~30 customers with
                  current and prior-period signals. Best for a quick walkthrough;
                  no API key needed to load.</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button(
                "Use AI-generated sample data",
                type="primary",
                use_container_width=True,
                key="btn_sample",
            ):
                st.session_state.raw_df = _load_default()
                st.session_state.data_source = "sample"
                st.session_state.source_label = Path(DEFAULT_SAMPLE).name
                st.session_state.results = None
                st.rerun()

    with col2:
        with st.container(border=True):
            st.markdown(
                """
                <div class="choice-card">
                  <h3>Use my own data</h3>
                  <p>Upload a CSV that matches the two-snapshot schema
                  (identity, current signals, and <span class="mono">prev_*</span> columns).
                  Continue is enabled only after the file validates.
                  See the reference below for the exact format.</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
            uploaded = st.file_uploader(
                "Upload customer CSV",
                type=["csv"],
                key="landing_upload",
            )
            st.caption(SCHEMA_HINT)

            if uploaded is not None:
                try:
                    preview = load_customers_from_upload(uploaded)
                    st.success(
                        f"Valid CSV — {len(preview)} customers, "
                        f"{len(REQUIRED_COLS)} required columns present."
                    )
                    st.dataframe(preview.head(5), use_container_width=True, hide_index=True)
                    if st.button(
                        "Continue with my data",
                        type="primary",
                        use_container_width=True,
                        key="btn_upload_continue",
                    ):
                        st.session_state.raw_df = preview
                        st.session_state.data_source = "upload"
                        st.session_state.source_label = uploaded.name
                        st.session_state.results = None
                        st.rerun()
                except Exception as exc:
                    st.error(f"Invalid CSV: {exc}")

    st.write("")
    section("Reference — how your CSV should look", "Exact column names required. prev_* mirror current metrics for trend. Empty cells allowed.")

    with st.expander("Column guide, example rows & templates", expanded=True):
        template_path = Path(__file__).resolve().parent / "data" / "upload_template.csv"
        sample_bytes = Path(DEFAULT_SAMPLE).read_bytes()
        template_bytes = template_path.read_bytes() if template_path.exists() else b""

        d1, d2 = st.columns(2)
        with d1:
            st.download_button(
                "Download 3-row upload template",
                data=template_bytes,
                file_name="upload_template.csv",
                mime="text/csv",
                use_container_width=True,
                disabled=not template_bytes,
            )
        with d2:
            st.download_button(
                "Download full sample (30 rows)",
                data=sample_bytes,
                file_name="sample_customers.csv",
                mime="text/csv",
                use_container_width=True,
            )

        st.markdown("**Column guide**")
        st.dataframe(
            _reference_columns_table(),
            use_container_width=True,
            hide_index=True,
            height=360,
        )

        st.markdown("**Example rows** (copy this shape — high-risk, healthy, sparse)")
        if template_path.exists():
            example_df = pd.read_csv(template_path)
            st.dataframe(example_df, use_container_width=True, hide_index=True)
            with st.expander("Example as raw CSV text"):
                st.code(template_path.read_text(encoding="utf-8"), language="csv")
        st.caption(
            "Tip: start from the template, replace the example names/values with yours, "
            "keep the header row unchanged, then upload above."
        )


def _render_dashboard(raw_df: pd.DataFrame) -> None:
    _hero()
    st.markdown(
        f'<span class="pill accent">Source: {st.session_state.source_label}</span>'
        f'<span class="pill">Mode: {st.session_state.data_source}</span>'
        f'<span class="pill">{len(raw_df)} customers</span>',
        unsafe_allow_html=True,
    )
    st.write("")

    with st.sidebar:
        st.header("Controls")
        if st.button("Change data source", use_container_width=True):
            _reset_to_landing()
            st.rerun()
        st.divider()

        default_key = os.getenv("GEMINI_API_KEY", "")
        api_key = st.text_input(
            "Gemini API key",
            value=default_key,
            type="password",
            help="Optional. Without a key the app still scores customers and uses heuristic rationales.",
        )
        threshold = st.slider(
            "Risk threshold",
            0,
            100,
            int(st.session_state.get("threshold", 35)),
            5,
        )
        use_gemini = st.checkbox("Enrich with Gemini", value=bool(api_key))
        analyze = st.button("Analyze", type="primary", use_container_width=True)

        st.divider()
        st.caption("Schema: two-snapshot (current + prev_* columns).")

    if analyze:
        try:
            results = _run_analysis(raw_df, threshold, api_key, use_gemini)
            st.session_state.results = results
            st.session_state.threshold = threshold
        except Exception as exc:
            st.error(f"Failed to analyze data: {exc}")
            return

    results = st.session_state.results
    if results is None:
        st.info(
            f"Data loaded from **{st.session_state.source_label}** "
            f"({len(raw_df)} customers). Set your options in the sidebar and click **Analyze**."
        )
        with st.expander("Preview loaded data"):
            st.dataframe(raw_df.head(10), use_container_width=True, hide_index=True)
        return

    active_threshold = st.session_state.get("threshold", threshold)
    segments = sorted(results["segment"].dropna().unique().tolist())
    plans = sorted(results["plan_tier"].dropna().unique().tolist())
    bands = ["Critical", "High", "Medium", "Watch"]

    # --- Filters section ---
    with st.container(border=True):
        section("Filters", "Narrow the worklist by segment, plan, and risk band.")
        f1, f2, f3 = st.columns(3)
        with f1:
            seg_filter = st.multiselect("Segment", segments, default=segments)
        with f2:
            plan_filter = st.multiselect("Plan tier", plans, default=plans)
        with f3:
            band_filter = st.multiselect("Risk band", bands, default=bands)

        filtered = results[
            results["segment"].isin(seg_filter)
            & results["plan_tier"].isin(plan_filter)
            & results["band"].isin(band_filter)
            & (results["risk_score"] >= active_threshold)
        ].copy()

        st.caption(
            f"Source: **{st.session_state.source_label}** · "
            f"Showing **{len(filtered)}** of {len(results)} customers "
            f"at/above threshold {active_threshold}."
        )

    st.write("")

    # --- Overview section ---
    with st.container(border=True):
        section("Overview", "Portfolio risk snapshot — bands, revenue exposure, and who to call first.")
        _render_overview(results, active_threshold)

    st.write("")

    # --- Signals section ---
    with st.container(border=True):
        section("Signals", "Where risk concentrates and who to prioritise.")
        c1, c2 = st.columns(2)
        with c1:
            _render_heatmap(results)
            st.markdown(_heatmap_summary(results))
            st.caption("Read: rows = segments, columns = signals; darker red = higher average risk.")
        with c2:
            _render_quadrant(results)
            st.markdown(_quadrant_summary(results, active_threshold))
            st.caption("Read: dot = customer, x = risk, y = MRR; top-right zone = act first.")

    st.write("")

    # --- Prioritised signal summary ---
    with st.container(border=True):
        section("Prioritised signal summary", "Flagged customers ranked by risk, with AI rationale and action.")
        if filtered.empty:
            st.info("No customers match the current filters / threshold.")
            return

        display_cols = [
            "customer_id",
            "name",
            "segment",
            "plan_tier",
            "mrr",
            "risk_score",
            "band",
            "previous_risk_score",
            "risk_delta",
            "trend",
            "priority_bucket",
            "top_drivers",
            "completeness_label",
            "urgency_label",
            "rationale",
            "suggested_action",
        ]
        table = filtered[display_cols].rename(
            columns={
                "customer_id": "ID",
                "name": "Customer",
                "segment": "Segment",
                "plan_tier": "Plan",
                "mrr": "MRR",
                "risk_score": "Risk",
                "band": "Band",
                "previous_risk_score": "Prev risk",
                "risk_delta": "Δ",
                "trend": "Trend",
                "priority_bucket": "Priority",
                "top_drivers": "Top drivers",
                "completeness_label": "Data quality",
                "urgency_label": "Urgency",
                "rationale": "AI rationale",
                "suggested_action": "Suggested action",
            }
        )
        table.insert(0, "Rank", range(1, len(table) + 1))
        st.dataframe(
            table,
            use_container_width=True,
            hide_index=True,
            height=420,
            column_config={
                "Rank": st.column_config.NumberColumn("#", format="%d", help="Risk rank (1 = highest)"),
                "MRR": st.column_config.NumberColumn("MRR", format="$%d"),
                "Risk": st.column_config.NumberColumn("Risk", format="%.1f"),
                "Prev risk": st.column_config.NumberColumn("Prev risk", format="%.1f"),
            },
        )

        csv_bytes = filtered.to_csv(index=False).encode("utf-8")
        st.download_button(
            "Export flagged worklist (CSV)",
            data=csv_bytes,
            file_name="flagged_customers.csv",
            mime="text/csv",
        )

    st.write("")

    # --- Customer detail ---
    with st.container(border=True):
        section(
            "Customer detail",
            "Pick an account from the ranked list — full reasoning trail and signal breakdown.",
        )

        ids = filtered["customer_id"].tolist()
        if st.session_state.get("detail_cid") not in ids:
            st.session_state.detail_cid = ids[0]

        list_col, detail_col = st.columns([1, 2.2], gap="medium")

        with list_col:
            st.markdown(
                f'<div class="cust-list-head"><b>Ranked accounts</b>'
                f'<span class="c-meta">{len(filtered)} of {len(results)} · threshold {active_threshold}</span></div>',
                unsafe_allow_html=True,
            )
            with st.container(height=560, border=False):
                for rank, r in enumerate(filtered.itertuples(), start=1):
                    selected = r.customer_id == st.session_state.detail_cid
                    color = BAND_COLORS.get(r.band, "#667085")
                    st.markdown(
                        f'<div class="cust-row{" sel" if selected else ""}">'
                        f'<span class="c-rk">{rank}</span>'
                        f'<span><span class="c-nm">{html.escape(str(r.name))}</span><br/>'
                        f'<span class="c-meta">{html.escape(str(r.band))} · '
                        f'{html.escape(str(r.segment))} · &#36;{float(getattr(r, "mrr") or 0):,.0f}</span></span>'
                        f'<span class="c-sc" style="color:{color}">{r.risk_score:.0f}</span>'
                        f"</div>",
                        unsafe_allow_html=True,
                    )
                    if st.button(
                        "Selected" if selected else "Details",
                        key=f"det_{r.customer_id}",
                        use_container_width=True,
                        type="primary" if selected else "secondary",
                        disabled=selected,
                    ):
                        st.session_state.detail_cid = r.customer_id
                        st.rerun()

        with detail_col:
            row = filtered.loc[filtered["customer_id"] == st.session_state.detail_cid].iloc[0]
            rank_of = ids.index(st.session_state.detail_cid) + 1

            with st.container(height=560, border=False):
                band = row["band"]
                band_class = {
                    "Critical": "b-critical",
                    "High": "b-high",
                    "Medium": "b-medium",
                    "Watch": "b-watch",
                }.get(band, "b-watch")
                st.markdown(f"#### {row['name']}  ·  rank #{rank_of} by risk")
                st.markdown(
                    f'<span class="badge {band_class}">{band}</span> '
                    f'<span class="pill">Priority: {row["priority_bucket"]}</span> '
                    f'<span class="pill">Urgency: {row["urgency_label"]}</span> '
                    f'<span class="pill">Trend: {row["trend"]}</span> '
                    f'<span class="pill">{row["segment"]} · {row["plan_tier"]}</span>',
                    unsafe_allow_html=True,
                )
                st.write("")

                d1, d2, d3, d4 = st.columns(4)
                d1.metric("Risk score", f"{row['risk_score']}")
                d2.metric("Previous", f"{row['previous_risk_score']}", f"{row['risk_delta']:+}")
                d3.metric("MRR", f"${float(row['mrr'] or 0):,.0f}")
                d4.metric("Data quality", row["completeness_label"])

                st.markdown(f"**AI rationale:** {row['rationale']}")
                st.markdown(f"**Suggested action:** {row['suggested_action']}")
                st.markdown(f"**Top drivers:** {row['top_drivers']}")

                contrib = pd.DataFrame(
                    {
                        "Signal": ["Sentiment", "CSAT/NPS", "Billing", "Usage", "Tickets"],
                        "Contribution": [
                            row["contrib_sentiment"],
                            row["contrib_csat_nps"],
                            row["contrib_billing"],
                            row["contrib_usage"],
                            row["contrib_tickets"],
                        ],
                    }
                )
                fig = px.bar(
                    contrib,
                    x="Signal",
                    y="Contribution",
                    title="Signal contribution breakdown",
                    color="Contribution",
                    color_continuous_scale="YlOrRd",
                )
                fig.update_layout(height=300, showlegend=False)
                st.plotly_chart(_style_fig(fig), use_container_width=True)

                with st.expander("Raw transcript"):
                    transcript = row.get("last_transcript") or "(no transcript)"
                    st.write(transcript)

                st.caption(
                    f"Enrichment source: `{row.get('source', 'heuristic')}` · "
                    f"Completeness: {row['completeness']:.0%}"
                )


def main() -> None:
    _inject_styles()
    _init_session()

    if st.session_state.data_source is None or st.session_state.raw_df is None:
        _render_landing()
    else:
        _render_dashboard(st.session_state.raw_df)


if __name__ == "__main__":
    main()
