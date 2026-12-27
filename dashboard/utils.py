"""
Zippto Night Owl Analytics — Luxury Obsidian Dark Design System & SQLite Utilities
Inspired by sleek modern executive BI dashboards (deep charcoal cards, electric-blue accents,
inline SVG sparklines, luminous geo bubble maps, crisp delta pills).
"""

import json
import sqlite3
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
PROCESSED = ROOT / "data" / "processed"
DB_PATH = PROCESSED / "zippto.db"
RESULTS_PATH = PROCESSED / "analysis_results.json"

# Obsidian + Electric Blue Executive Palette
COLORS = {
    "bg": "#0A0D12",
    "card": "#11161F",
    "card_alt": "#151B27",
    "border": "#222B3B",
    "blue": "#3B82F6",
    "blue_bright": "#60A5FA",
    "blue_deep": "#1D4ED8",
    "cyan": "#22D3EE",
    "indigo": "#6366F1",
    "violet": "#8B5CF6",
    "profit": "#10B981",
    "loss": "#F43F5E",
    "warning": "#F59E0B",
    "muted": "#8B98B0",
    "text": "#F1F5F9",
    "night": "#6366F1",
    "day": "#38BDF8",
    "treat": "#8B5CF6",
    "control": "#64748B",
}

CITY_COORDS = {
    "Bengaluru": {"lat": 12.9716, "lon": 77.5946},
    "Mumbai": {"lat": 19.0760, "lon": 72.8777},
    "Gurugram": {"lat": 28.4595, "lon": 77.0266},
    "Hyderabad": {"lat": 17.3850, "lon": 78.4867},
}

CITY_COLORS = {
    "Bengaluru": "#3B82F6",
    "Mumbai": "#22D3EE",
    "Gurugram": "#6366F1",
    "Hyderabad": "#8B5CF6",
}


def inject_css():
    st.markdown(
        """
        <style>
        /* Import clean modern font */
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

        html, body, [class*="css"] {
            font-family: 'Inter', 'Segoe UI', system-ui, sans-serif;
        }

        /* Deep obsidian background */
        .stApp, [data-testid="stAppViewContainer"] {
            background: radial-gradient(circle at 15% 0%, #11192A 0%, #0A0D12 42%, #07090D 100%);
            color: #F1F5F9;
        }
        [data-testid="stHeader"] {
            background: transparent;
        }
        .main .block-container {
            padding-top: 0.9rem;
            padding-bottom: 1.8rem;
            padding-left: 1.4rem;
            padding-right: 1.4rem;
            max-width: 1480px;
        }

        /* Sleek dark sidebar */
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #07090E 0%, #0C1018 100%);
            border-right: 1px solid #1E2636;
        }
        [data-testid="stSidebar"] [data-testid="stSidebarNavLink"] {
            border-radius: 10px;
            margin: 2px 6px;
            transition: all 0.15s ease;
        }
        [data-testid="stSidebar"] [data-testid="stSidebarNavLink"]:hover {
            background: #161F30;
        }
        [data-testid="stSidebar"] [data-testid="stSidebarNavLink"][aria-current="page"] {
            background: linear-gradient(90deg, rgba(59,130,246,0.22) 0%, rgba(59,130,246,0.06) 100%);
            border-left: 3px solid #3B82F6;
        }

        /* Top bar title & subtitle */
        .topbar-title {
            font-size: 1.55rem;
            font-weight: 800;
            letter-spacing: -0.025em;
            color: #F8FAFC;
            line-height: 1.15;
            margin: 0;
        }
        .topbar-sub {
            font-size: 0.82rem;
            color: #8B98B0;
            margin-top: 2px;
        }
        .brand-pill {
            display: inline-block;
            background: linear-gradient(90deg, #1E3A8A, #312E81);
            border: 1px solid rgba(96, 165, 250, 0.35);
            color: #BFDBFE;
            font-size: 0.68rem;
            font-weight: 700;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            padding: 2px 8px;
            border-radius: 999px;
            margin-left: 8px;
            vertical-align: middle;
        }

        /* Dark executive cards */
        .panel-card {
            background: linear-gradient(160deg, #141A26 0%, #0E131B 100%);
            border: 1px solid #222B3B;
            border-radius: 14px;
            padding: 0.95rem 1.05rem;
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.38), inset 0 1px 0 rgba(255,255,255,0.04);
            height: 100%;
            box-sizing: border-box;
        }
        .hero-kpi-card {
            background: linear-gradient(165deg, #131B2A 0%, #0D121B 65%, #0B1222 100%);
            border: 1px solid #26344D;
            border-radius: 14px;
            padding: 1.05rem 1.15rem 0.65rem 1.15rem;
            box-shadow: 0 10px 28px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(96,165,250,0.09);
            height: 232px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            box-sizing: border-box;
        }
        .spark-kpi-card {
            background: linear-gradient(160deg, #141A25 0%, #0E131B 100%);
            border: 1px solid #222B3B;
            border-radius: 13px;
            padding: 0.78rem 0.9rem;
            box-shadow: 0 6px 18px rgba(0, 0, 0, 0.32), inset 0 1px 0 rgba(255,255,255,0.03);
            height: 106px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 8px;
            box-sizing: border-box;
        }
        .highlight-slate-card {
            background: linear-gradient(145deg, #6E829E 0%, #445672 52%, #2B3950 100%);
            border: 1px solid rgba(191, 219, 254, 0.35);
            border-radius: 13px;
            padding: 0.85rem 0.95rem;
            box-shadow: 0 8px 22px rgba(30, 58, 138, 0.25), inset 0 1px 0 rgba(255,255,255,0.22);
            height: 112px;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            text-align: center;
            box-sizing: border-box;
        }
        .highlight-slate-title {
            font-size: 0.78rem;
            font-weight: 600;
            color: #F1F5F9;
            line-height: 1.25;
        }
        .highlight-slate-sub {
            font-size: 0.68rem;
            color: #DBEAFE;
            margin-bottom: 4px;
        }
        .highlight-slate-val {
            font-size: 1.95rem;
            font-weight: 800;
            color: #FFFFFF;
            letter-spacing: -0.02em;
            line-height: 1.05;
        }

        .kpi-lbl {
            font-size: 0.76rem;
            font-weight: 600;
            color: #9AA7BE;
            letter-spacing: 0.01em;
            margin-bottom: 4px;
        }
        .kpi-val-lg {
            font-size: 2.05rem;
            font-weight: 800;
            color: #F8FAFC;
            letter-spacing: -0.03em;
            line-height: 1.08;
        }
        .kpi-val-md {
            font-size: 1.48rem;
            font-weight: 800;
            color: #F8FAFC;
            letter-spacing: -0.025em;
            line-height: 1.1;
        }
        .kpi-sub-txt {
            font-size: 0.69rem;
            color: #7D8BA3;
            margin-top: 3px;
        }
        .delta-pill {
            display: inline-block;
            padding: 2px 7px;
            border-radius: 6px;
            font-size: 0.67rem;
            font-weight: 700;
            letter-spacing: 0.01em;
            margin-right: 4px;
        }
        .delta-pos {
            background: rgba(16, 185, 129, 0.16);
            color: #34D399;
            border: 1px solid rgba(16, 185, 129, 0.30);
        }
        .delta-neg {
            background: rgba(244, 63, 94, 0.16);
            color: #FB7185;
            border: 1px solid rgba(244, 63, 94, 0.30);
        }
        .delta-neu {
            background: rgba(59, 130, 246, 0.16);
            color: #93C5FD;
            border: 1px solid rgba(59, 130, 246, 0.30);
        }

        /* Sleek glowing horizontal progress bar rows (Promo codes, Refunds, Stores) */
        .bar-panel {
            background: linear-gradient(160deg, #141A25 0%, #0E131B 100%);
            border: 1px solid #222B3B;
            border-radius: 13px;
            padding: 0.72rem 0.92rem;
            box-shadow: 0 6px 18px rgba(0, 0, 0, 0.32), inset 0 1px 0 rgba(255,255,255,0.03);
            box-sizing: border-box;
        }
        .bar-panel-title {
            font-size: 0.80rem;
            font-weight: 700;
            color: #E2E8F0;
            margin-bottom: 7px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        .bar-row {
            display: grid;
            grid-template-columns: 92px 1fr 56px;
            align-items: center;
            gap: 8px;
            margin-bottom: 5.5px;
        }
        .bar-lbl {
            font-size: 0.67rem;
            font-weight: 600;
            color: #CBD5E1;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            text-align: right;
        }
        .bar-track {
            background: #1B2433;
            border-radius: 4px;
            height: 11px;
            overflow: hidden;
        }
        .bar-fill-blue {
            background: linear-gradient(90deg, #1E3A8A 0%, #2563EB 58%, #60A5FA 100%);
            height: 100%;
            border-radius: 4px;
        }
        .bar-fill-red {
            background: linear-gradient(90deg, #7F1D1D 0%, #E11D48 65%, #FB7185 100%);
            height: 100%;
            border-radius: 4px;
        }
        .bar-fill-green {
            background: linear-gradient(90deg, #065F46 0%, #10B981 65%, #34D399 100%);
            height: 100%;
            border-radius: 4px;
        }
        .bar-val {
            font-size: 0.68rem;
            font-weight: 700;
            color: #E2E8F0;
            text-align: right;
        }

        /* Chart card wrapper */
        .chart-title-bar {
            font-size: 0.86rem;
            font-weight: 700;
            color: #E2E8F0;
            margin: 0 0 4px 2px;
            letter-spacing: -0.01em;
        }
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background: linear-gradient(160deg, #131924 0%, #0D1119 100%);
            border: 1px solid #222B3B !important;
            border-radius: 14px !important;
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.36);
        }

        /* Hero banners for sub-pages */
        .hero-banner {
            background: linear-gradient(105deg, #0E1525 0%, #15223D 55%, #1E1B4B 100%);
            border: 1px solid #2A3A5A;
            color: #F8FAFC;
            padding: 1.05rem 1.4rem;
            border-radius: 14px;
            margin-bottom: 1rem;
            box-shadow: 0 8px 28px rgba(0, 0, 0, 0.4);
        }
        .hero-title {
            font-size: 1.45rem;
            font-weight: 800;
            margin: 0;
            letter-spacing: -0.02em;
        }
        .hero-subtitle {
            font-size: 0.86rem;
            color: #A5B4FC;
            margin-top: 0.25rem;
        }

        /* Alert & insight boxes (dark sleek style) */
        .insight-box {
            background: linear-gradient(135deg, rgba(30,58,138,0.20) 0%, rgba(17,22,31,0.95) 100%);
            border: 1px solid rgba(59,130,246,0.32);
            border-left: 4px solid #3B82F6;
            border-radius: 0 12px 12px 0;
            padding: 0.78rem 1rem;
            margin: 0.55rem 0;
            font-size: 0.86rem;
            color: #E2E8F0;
        }
        .alert-loss {
            background: linear-gradient(135deg, rgba(159,18,57,0.22) 0%, rgba(17,22,31,0.95) 100%);
            border: 1px solid rgba(244,63,94,0.32);
            border-left: 4px solid #F43F5E;
            border-radius: 0 12px 12px 0;
            padding: 0.78rem 1rem;
            margin: 0.55rem 0;
            font-size: 0.86rem;
            color: #FFE4E6;
        }
        .alert-profit {
            background: linear-gradient(135deg, rgba(6,95,70,0.25) 0%, rgba(17,22,31,0.95) 100%);
            border: 1px solid rgba(16,185,129,0.32);
            border-left: 4px solid #10B981;
            border-radius: 0 12px 12px 0;
            padding: 0.78rem 1rem;
            margin: 0.55rem 0;
            font-size: 0.86rem;
            color: #D1FAE5;
        }
        .section-hdr {
            font-size: 0.98rem;
            font-weight: 700;
            color: #E2E8F0;
            margin: 1rem 0 0.5rem 0;
            padding-bottom: 0.3rem;
            border-bottom: 1px solid #222B3B;
            letter-spacing: -0.01em;
        }

        /* Compact selects in header */
        div[data-baseweb="select"] > div {
            background-color: #131926 !important;
            border-color: #293549 !important;
            border-radius: 8px !important;
            color: #F1F5F9 !important;
            font-size: 0.82rem !important;
        }
        .stButton > button {
            background: #151E2E;
            color: #E2E8F0;
            border: 1px solid #2A3850;
            border-radius: 8px;
            font-size: 0.80rem;
            font-weight: 600;
            transition: all 0.15s ease;
        }
        .stButton > button:hover {
            background: #1D4ED8;
            border-color: #60A5FA;
            color: #FFFFFF;
        }
        .stExpander {
            background: #10151E !important;
            border: 1px solid #222B3B !important;
            border-radius: 12px !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def make_sparkline_svg(
    values: list[float],
    color: str = "#3B82F6",
    width: int = 108,
    height: int = 44,
    fill: bool = True,
) -> str:
    """Pure crisp SVG sparkline embedded right inside KPI cards (zero iframe lag!)."""
    if not values or len(values) < 2:
        return ""
    arr = np.array(values, dtype=float)
    vmin, vmax = np.min(arr), np.max(arr)
    rng = (vmax - vmin) if (vmax - vmin) > 0 else 1.0
    xs = np.linspace(2, width - 2, len(arr))
    ys = height - 4 - ((arr - vmin) / rng) * (height - 8)
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
    gid = f"sg_{abs(hash((tuple(round(float(v),2) for v in arr[:4]), color, width))) % 999999}"
    fill_path = ""
    if fill:
        fill_pts = f"{xs[0]:.1f},{height-1} " + pts + f" {xs[-1]:.1f},{height-1}"
        fill_path = (
            f'<defs><linearGradient id="{gid}" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0%" stop-color="{color}" stop-opacity="0.38"/>'
            f'<stop offset="100%" stop-color="{color}" stop-opacity="0.0"/>'
            f'</linearGradient></defs>'
            f'<polygon points="{fill_pts}" fill="url(#{gid})"/>'
        )
    return (
        f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        f'style="overflow:visible;flex-shrink:0;">'
        f'{fill_path}'
        f'<polyline fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" points="{pts}"/>'
        f'<circle cx="{xs[-1]:.1f}" cy="{ys[-1]:.1f}" r="2.7" fill="{color}"/>'
        f'</svg>'
    )


def hero_kpi_card(label: str, value: str, delta_text: str, delta_type: str, vs_text: str, spark_vals: list[float]):
    pill_cls = f"delta-{delta_type}"
    svg = make_sparkline_svg(spark_vals, color="#3B82F6", width=265, height=96, fill=True)
    st.markdown(
        f'<div class="hero-kpi-card">'
        f'  <div>'
        f'    <div class="kpi-lbl">{label}</div>'
        f'    <div style="display:flex;align-items:baseline;justify-content:space-between;flex-wrap:wrap;gap:6px;margin-top:6px;">'
        f'      <div class="kpi-val-lg">{value}</div>'
        f'      <div><span class="delta-pill {pill_cls}">{delta_text}</span><span class="kpi-sub-txt">{vs_text}</span></div>'
        f'    </div>'
        f'  </div>'
        f'  <div style="margin-top:6px;width:100%;display:flex;justify-content:center;">{svg}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )


def spark_kpi_card(label: str, value: str, delta_text: str, delta_type: str, vs_text: str, spark_vals: list[float], spark_color: str = "#3B82F6"):
    pill_cls = f"delta-{delta_type}"
    svg = make_sparkline_svg(spark_vals, color=spark_color, width=92, height=46, fill=True)
    st.markdown(
        f'<div class="spark-kpi-card">'
        f'  <div style="min-width:0;">'
        f'    <div class="kpi-lbl">{label}</div>'
        f'    <div class="kpi-val-md">{value}</div>'
        f'    <div style="margin-top:4px;"><span class="delta-pill {pill_cls}">{delta_text}</span><span class="kpi-sub-txt">{vs_text}</span></div>'
        f'  </div>'
        f'  {svg}'
        f'</div>',
        unsafe_allow_html=True,
    )


def kpi_card(label: str, value: str, sub: str = "", dark: bool = False, sub_cls: str = ""):
    if dark:
        st.markdown(
            f'<div class="highlight-slate-card" style="height:106px;">'
            f'  <div class="highlight-slate-title">{label}</div>'
            f'  <div class="highlight-slate-val" style="font-size:1.62rem;margin:2px 0;">{value}</div>'
            f'  <div class="highlight-slate-sub" style="margin:0;">{sub}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )
    else:
        sub_color = "#34D399" if sub_cls == "pos" else "#FB7185" if sub_cls == "neg" else "#8B98B0"
        st.markdown(
            f'<div class="spark-kpi-card" style="flex-direction:column;align-items:flex-start;justify-content:center;gap:2px;">'
            f'  <div class="kpi-lbl" style="margin:0;">{label}</div>'
            f'  <div class="kpi-val-md">{value}</div>'
            f'  <div style="font-size:0.71rem;color:{sub_color};font-weight:600;">{sub}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )


def bar_list_panel(title: str, rows: list[tuple[str, float, str]], tone: str = "blue", height_px: int = 112):
    """Sleek dark panel containing crisp horizontal gradient progress bars."""
    max_v = max((abs(r[1]) for r in rows), default=1.0) or 1.0
    fill_cls = f"bar-fill-{tone}"
    items_html = []
    for lbl, val, disp in rows:
        pct = max(4.0, min(100.0, 100.0 * abs(val) / max_v))
        items_html.append(
            f'<div class="bar-row">'
            f'  <div class="bar-lbl" title="{lbl}">{lbl}</div>'
            f'  <div class="bar-track"><div class="{fill_cls}" style="width:{pct:.1f}%;"></div></div>'
            f'  <div class="bar-val">{disp}</div>'
            f'</div>'
        )
    st.markdown(
        f'<div class="bar-panel" style="min-height:{height_px}px;">'
        f'  <div class="bar-panel-title"><span>{title}</span></div>'
        f'  {"".join(items_html)}'
        f'</div>',
        unsafe_allow_html=True,
    )


def hero(title: str, subtitle: str):
    st.markdown(
        f'<div class="hero-banner"><div class="hero-title">{title}</div>'
        f'<div class="hero-subtitle">{subtitle}</div></div>',
        unsafe_allow_html=True,
    )


def fmt_inr(val: float, decimals: int = 0) -> str:
    sign = "-" if val < 0 else ""
    v = abs(val)
    if v >= 1e7:
        return f"{sign}₹{v / 1e7:.2f} Cr"
    if v >= 1e5:
        return f"{sign}₹{v / 1e5:.2f} L"
    if decimals == 0:
        return f"{sign}₹{v:,.0f}"
    return f"{sign}₹{v:,.{decimals}f}"


def fmt_inr_exact(val: float, decimals: int = 2) -> str:
    sign = "-" if val < 0 else ""
    return f"{sign}₹{abs(val):,.{decimals}f}"


def style_plotly(fig: go.Figure, height: int = 340, title: str = "") -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=13.5, color="#E2E8F0", family="Inter, Segoe UI, sans-serif"), x=0.01) if title else None,
        height=height,
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=38, r=20, t=42 if title else 18, b=36),
        font=dict(family="Inter, Segoe UI, sans-serif", size=11.5, color="#9AA7BE"),
        legend=dict(
            orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1,
            font=dict(size=11, color="#CBD5E1"), bgcolor="rgba(0,0,0,0)",
        ),
        hoverlabel=dict(bgcolor="#0F172A", bordercolor="#3B82F6", font_color="#F8FAFC", font_size=12),
        xaxis=dict(gridcolor="#1B2332", zerolinecolor="#2A3549", linecolor="#222B3B"),
        yaxis=dict(gridcolor="#1B2332", zerolinecolor="#2A3549", linecolor="#222B3B"),
    )
    return fig


@st.cache_data(show_spinner=False)
def load_results() -> dict:
    with open(RESULTS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


@st.cache_data(show_spinner=False)
def run_sql(sql: str) -> pd.DataFrame:
    conn = sqlite3.connect(DB_PATH)
    try:
        return pd.read_sql_query(sql, conn)
    finally:
        conn.close()


def render_sidebar_filters(show_period: bool = True, show_cities: bool = True):
    st.sidebar.markdown(
        '<div style="padding:0.2rem 0.2rem 0.6rem 0.2rem;">'
        '<div style="font-size:1.15rem;font-weight:800;color:#F8FAFC;letter-spacing:-0.02em;">🦉 Zippto Night Owl</div>'
        '<div style="font-size:0.72rem;color:#60A5FA;font-weight:600;letter-spacing:0.04em;text-transform:uppercase;">Executive Analytics</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    st.sidebar.markdown("---")
    period_choice = "Post-Launch (W9–W16)"
    if show_period:
        period_choice = st.sidebar.radio(
            "Analysis Period",
            ["Post-Launch (W9–W16)", "All 16 Weeks (W1–W16)", "Pre-Launch (W1–W8)"],
            index=0,
        )
    all_cities = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
    cities = all_cities
    if show_cities:
        cities = st.sidebar.multiselect("Cities", all_cities, default=all_cities)
        if not cities:
            cities = all_cities
    st.sidebar.markdown("---")
    st.sidebar.markdown(
        '<div style="background:#111827;border:1px solid #222B3B;border-radius:10px;padding:0.65rem 0.75rem;font-size:0.74rem;color:#9AA7BE;line-height:1.5;">'
        '<b style="color:#E2E8F0;">Verified Dataset</b><br>'
        '• Orders: <span style="color:#60A5FA;font-weight:600;">316,981</span> clean<br>'
        '• Window: 3 Aug – 22 Nov 2026<br>'
        '• Night: 00:00–04:00 IST<br>'
        '• Store-Nights: <span style="color:#60A5FA;font-weight:600;">896</span> (16×56)'
        '</div>',
        unsafe_allow_html=True,
    )
    return period_choice, cities


def build_where(period_choice: str, cities: list[str], alias: str = "") -> str:
    pfx = f"{alias}." if alias else ""
    clauses = []
    if period_choice == "Post-Launch (W9–W16)":
        clauses.append(f"{pfx}since_launch = 1")
    elif period_choice == "Pre-Launch (W1–W8)":
        clauses.append(f"{pfx}since_launch = 0")
    city_in = ", ".join([f"'{c}'" for c in cities])
    clauses.append(f"{pfx}city IN ({city_in})")
    return " AND ".join(clauses)
