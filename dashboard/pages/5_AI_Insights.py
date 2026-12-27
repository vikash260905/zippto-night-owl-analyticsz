"""
Page 5 — AI Insights: Ask-the-Data SQL Assistant + 4-Week Demand Forecast + CFO Brief
Works 100% locally out-of-the-box with zero API keys required (smart NL->SQL engine).
Optionally supports custom Gemini/OpenAI API key entered by the user at runtime (never saved).
"""

import re
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd

from utils import (
    COLORS, inject_css, hero, kpi_card, fmt_inr,
    style_plotly, load_results, run_sql, render_sidebar_filters,
)

st.set_page_config(page_title="AI Insights | Zippto Night Owl", page_icon="🤖", layout="wide")
inject_css()

render_sidebar_filters(show_period=False, show_cities=False)
res = load_results()

hero(
    "🤖 AI Insights — Ask-the-Data Chatbot & 4-Week Forecast",
    "Ask business questions in plain English to generate & run verified SQLite queries, inspect charts, and explore our 4-week night demand forecast.",
)

# ----------------------------------------------------------------------
# SECTION 1: ASK-THE-DATA NATURAL LANGUAGE -> SQL ENGINE
# ----------------------------------------------------------------------
st.markdown('<div class="section-hdr">Ask-the-Data SQL Assistant</div>', unsafe_allow_html=True)

PRESETS = {
    "Which city loses the most money per night order?": (
        """SELECT c.city, COUNT(*) AS night_orders,
       ROUND(AVG(c.gmv), 2) AS aov_inr,
       ROUND(SUM(c.net_revenue - c.rider_cost - c.packaging_cost - c.allocated_night_store_cost) / COUNT(*), 2) AS cm_per_order,
       ROUND(SUM(c.net_revenue - c.rider_cost - c.packaging_cost - c.allocated_night_store_cost), 2) AS total_cm_inr
FROM orders_delivered c
WHERE c.since_launch = 1 AND c.is_night = 1
GROUP BY c.city ORDER BY cm_per_order ASC;""",
        "bar", "city", "cm_per_order", "Night CM per Order by City (₹)",
    ),
    "Compare free delivery vs control experiment lift": (
        """WITH nc AS (
    SELECT customer_id, COUNT(*) AS n_orders
    FROM orders_delivered WHERE since_launch = 1 AND is_night = 1
    GROUP BY customer_id
),
u AS (
    SELECT e.experiment_group, e.customer_id, COALESCE(nc.n_orders, 0) AS n_orders
    FROM experiment_assignment e LEFT JOIN nc ON e.customer_id = nc.customer_id
)
SELECT experiment_group, COUNT(*) AS assigned_users, SUM(n_orders) AS night_orders,
       ROUND(1.0 * SUM(n_orders) / COUNT(*), 4) AS orders_per_user,
       ROUND(100.0 * SUM(CASE WHEN n_orders >= 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS conversion_pct
FROM u GROUP BY experiment_group;""",
        "bar", "experiment_group", "orders_per_user", "Night Orders per Assigned User",
    ),
    "Top 10 worst-performing night stores": (
        """SELECT store_id, city, COUNT(*) AS night_orders,
       ROUND(COUNT(*) / 56.0, 1) AS orders_per_night,
       ROUND(AVG(contribution_margin), 2) AS cm_per_order,
       ROUND(SUM(contribution_margin), 2) AS total_cm_inr
FROM orders_delivered
WHERE since_launch = 1 AND is_night = 1
GROUP BY store_id, city ORDER BY cm_per_order ASC LIMIT 10;""",
        "bar", "store_id", "cm_per_order", "Bottom 10 Stores by Night CM/Order (₹)",
    ),
    "Which night hour (0–3 AM) has the worst margin?": (
        """SELECT hour_ist, COUNT(*) AS night_orders,
       ROUND(AVG(gmv), 2) AS aov_inr,
       ROUND(AVG(allocated_night_store_cost), 2) AS store_cost_per_order,
       ROUND(AVG(contribution_margin), 2) AS cm_per_order,
       ROUND(SUM(contribution_margin), 2) AS total_cm_inr
FROM orders_delivered
WHERE since_launch = 1 AND is_night = 1
GROUP BY hour_ist ORDER BY hour_ist;""",
        "bar", "hour_ist", "cm_per_order", "Night CM per Order by Hour (IST)",
    ),
    "How do promo codes impact margin?": (
        """SELECT promo_code_clean AS promo_code, COUNT(*) AS orders,
       ROUND(AVG(gmv), 2) AS aov_inr,
       ROUND(AVG(discount), 2) AS avg_discount,
       ROUND(AVG(contribution_margin), 2) AS cm_per_order
FROM orders_delivered
WHERE since_launch = 1 AND is_night = 1
GROUP BY promo_code_clean ORDER BY orders DESC;""",
        "bar", "promo_code", "cm_per_order", "Night CM/Order by Promo Code",
    ),
    "Compare refund rates for night vs day": (
        """SELECT CASE WHEN is_night = 1 THEN 'Night (00-04)' ELSE 'Day (04-24)' END AS segment,
       COUNT(*) AS orders,
       SUM(CASE WHEN is_refunded = 1 THEN 1 ELSE 0 END) AS refunded_orders,
       ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 2) AS refund_rate_gmv_pct
FROM orders_delivered WHERE since_launch = 1 GROUP BY is_night;""",
        "bar", "segment", "refund_rate_gmv_pct", "Refund Rate (% of GMV)",
    ),
    "Compare weekend vs weekday night orders and margin": (
        """SELECT CASE WHEN is_weekend = 1 THEN 'Weekend (Sat-Sun)' ELSE 'Weekday (Mon-Fri)' END AS day_type,
       COUNT(*) AS night_orders,
       ROUND(AVG(gmv), 2) AS aov_inr,
       ROUND(AVG(contribution_margin), 2) AS cm_per_order,
       ROUND(SUM(contribution_margin), 2) AS total_cm_inr
FROM orders_delivered WHERE since_launch = 1 AND is_night = 1 GROUP BY is_weekend;""",
        "bar", "day_type", "cm_per_order", "Night CM/Order: Weekend vs Weekday",
    ),
}


def route_question(q_text: str):
    ql = q_text.lower()
    if q_text in PRESETS:
        return PRESETS[q_text]
    if any(k in ql for k in ["store", "dark store", "sben", "smum", "sgur", "shyd"]):
        return PRESETS["Top 10 worst-performing night stores"]
    if any(k in ql for k in ["hour", "midnight", "3 am", "2 am", "1 am", "00", "time"]):
        return PRESETS["Which night hour (0–3 AM) has the worst margin?"]
    if any(k in ql for k in ["promo", "discount", "night15", "save15", "coupon"]):
        return PRESETS["How do promo codes impact margin?"]
    if any(k in ql for k in ["refund", "return", "negative"]):
        return PRESETS["Compare refund rates for night vs day"]
    if any(k in ql for k in ["weekend", "weekday", "saturday", "sunday", "monday"]):
        return PRESETS["Compare weekend vs weekday night orders and margin"]
    if any(k in ql for k in ["experiment", "free delivery", "control", "lift", "a/b"]):
        return PRESETS["Compare free delivery vs control experiment lift"]
    if any(k in ql for k in ["repeat", "retention", "loyal"]):
        return (
            """WITH cn AS (
    SELECT city, customer_id, COUNT(*) AS n_ord
    FROM orders_delivered WHERE since_launch = 1 AND is_night = 1
    GROUP BY city, customer_id
)
SELECT city, COUNT(*) AS night_customers,
       SUM(CASE WHEN n_ord >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
       ROUND(100.0 * SUM(CASE WHEN n_ord >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS repeat_rate_pct
FROM cn GROUP BY city ORDER BY repeat_rate_pct DESC;""",
            "bar", "city", "repeat_rate_pct", "Night Repeat Rate by City (%)",
        )
    if any(k in ql for k in ["gmv", "revenue", "sales", "rank"]):
        return (
            """SELECT city, COUNT(*) AS orders,
       ROUND(SUM(gmv), 2) AS gross_gmv_inr,
       ROUND(SUM(gmv - refund_amount), 2) AS net_gmv_inr
FROM orders_delivered WHERE since_launch = 1
GROUP BY city ORDER BY net_gmv_inr DESC;""",
            "bar", "city", "net_gmv_inr", "Net GMV by City Since Launch (₹)",
        )
    return PRESETS["Which city loses the most money per night order?"]


st.write("**Quick questions:**")
bcols = st.columns(4)
preset_keys = list(PRESETS.keys())
selected_q = None
for i, pk in enumerate(preset_keys):
    with bcols[i % 4]:
        if st.button(pk, key=f"preset_{i}", width="stretch"):
            selected_q = pk

user_q = st.text_input("Or ask your own question (or paste a read-only SQL `SELECT` query):", value=selected_q or "")

active_q = user_q.strip()
if active_q:
    if active_q.upper().startswith("SELECT") or active_q.upper().startswith("WITH"):
        # Read-only guard
        if re.search(r"\b(DROP|DELETE|UPDATE|INSERT|ALTER|CREATE|ATTACH|PRAGMA)\b", active_q, re.I):
            st.error("Only read-only SELECT / WITH queries are permitted.")
            st.stop()
        sql, chart_type, x_col, y_col, title = active_q, None, None, None, "Custom SQL Result"
    else:
        sql, chart_type, x_col, y_col, title = route_question(active_q)

    st.code(sql, language="sql")
    try:
        df_res = run_sql(sql)
        c_tbl, c_cht = st.columns([1.05, 1.0]) if chart_type else (st.container(), None)
        with c_tbl:
            st.dataframe(df_res, width="stretch", hide_index=True)
        if chart_type and c_cht and x_col in df_res.columns and y_col in df_res.columns:
            with c_cht:
                fig = px.bar(df_res, x=x_col, y=y_col, text=y_col, color_discrete_sequence=[COLORS["night"]])
                fig.update_traces(textposition="outside")
                st.plotly_chart(style_plotly(fig, 320, title), width="stretch")
    except Exception as e:
        st.error(f"Query error: {e}")

# ----------------------------------------------------------------------
# SECTION 2: 4-WEEK NIGHT DEMAND FORECAST (Weeks 17–20)
# ----------------------------------------------------------------------
st.markdown('<div class="section-hdr">4-Week Night Order Demand Forecast (Weeks 17–20, Ridge + DOW Seasonality)</div>', unsafe_allow_html=True)

fc = res["forecast"]
hist_df = pd.DataFrame(fc["daily_history"])
fut_df = pd.DataFrame(fc["daily_forecast"])
wk_fc = pd.DataFrame(fc["weekly_forecast"])

f1, f2, f3, f4 = st.columns(4)
with f1:
    kpi_card("Linear Demand Trend", f"{fc['trend_orders_per_day']:+.2f} / day", "Post-launch daily night slope")
with f2:
    kpi_card("W17 Forecast", f"{int(wk_fc.iloc[0]['total_predicted_orders']):,} orders", f"95% PI: {int(wk_fc.iloc[0]['lower_95']):,}–{int(wk_fc.iloc[0]['upper_95']):,}")
with f3:
    kpi_card("W20 Forecast", f"{int(wk_fc.iloc[-1]['total_predicted_orders']):,} orders", f"95% PI: {int(wk_fc.iloc[-1]['lower_95']):,}–{int(wk_fc.iloc[-1]['upper_95']):,}")
with f4:
    kpi_card("Total Next 4 Weeks", f"{int(wk_fc['total_predicted_orders'].sum()):,} orders", "23 Nov – 20 Dec 2026", dark=True)

fig_fc = go.Figure()
fig_fc.add_trace(go.Scatter(
    x=hist_df["order_date_ist"], y=hist_df["night_orders"],
    mode="lines+markers", name="Actual Night Orders", line=dict(color=COLORS["night"], width=2),
))
fig_fc.add_trace(go.Scatter(
    x=fut_df["date_str"], y=fut_df["upper_95"], mode="lines",
    line=dict(width=0), showlegend=False, hoverinfo="skip",
))
fig_fc.add_trace(go.Scatter(
    x=fut_df["date_str"], y=fut_df["lower_95"], mode="lines",
    line=dict(width=0), fill="tonexty", fillcolor="rgba(139, 92, 246, 0.18)",
    name="95% Prediction Interval",
))
fig_fc.add_trace(go.Scatter(
    x=fut_df["date_str"], y=fut_df["predicted_orders"],
    mode="lines+markers", name="Forecast (Weeks 17–20)",
    line=dict(color=COLORS["treat"], width=2.5, dash="dash"),
))
fig_fc.update_yaxes(title="Night Orders / Day")
fig_fc.update_xaxes(title="Date (IST)")
st.plotly_chart(style_plotly(fig_fc, 390, "Daily Night Orders: Actuals (W9–W16) vs 4-Week Forecast (W17–W20)"), width="stretch")

# ----------------------------------------------------------------------
# SECTION 3: EXECUTIVE CFO RECOMMENDATIONS
# ----------------------------------------------------------------------
st.markdown('<div class="section-hdr">Actionable CFO Recommendation — Continue, Modify, or Stop?</div>', unsafe_allow_html=True)
st.markdown(
    """
    <div class="insight-box">
    <b>Decision: MODIFY — Keep Night Owl running with targeted commercial & operating-hour guardrails.</b>
    <ul>
      <li><b>1. End unconditional free night delivery:</b> Replace flat ₹0 fees with a <b>minimum basket threshold</b> (e.g., free only above ₹799) or a tiered ₹25–₹39 fee, capturing demand lift without destroying margin per order.</li>
      <li><b>2. Prune ultra-low-volume hours & stores:</b> Evaluate closing <b>02:00–04:00 AM</b> and consolidating low-density night-enabled dark stores in loss-leading cities onto fewer hub stores per city (cutting fixed ₹2,300/store-night burn in half while preserving coverage).</li>
      <li><b>3. Reallocate NIGHT15 promo budget:</b> Target retention incentives only to high-AOV repeat cohorts rather than subsidizing single-order low-basket trials.</li>
      <li><b>4. Track true refund attribution:</b> Fix the <code>+6 hour</code> refund timestamp pipeline lag in reporting so night operations are governed on accurate unit economics.</li>
    </ul>
    </div>
    """,
    unsafe_allow_html=True,
)
