"""
Page 2 — Night vs Day Operations & Demand Analysis
Hourly demand, AOV, On-time %, Refund rate (after fixing +6h offset!), Weekly & DOW patterns.
"""

import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd

from utils import (
    COLORS, inject_css, hero, kpi_card, fmt_inr_exact, style_plotly,
    run_sql, render_sidebar_filters, build_where,
)

st.set_page_config(page_title="Night vs Day | Zippto Night Owl", page_icon="🌙", layout="wide")
inject_css()

period_choice, cities = render_sidebar_filters()
where_sql = build_where(period_choice, cities)

hero(
    "🌙 Night vs Day Analysis — Demand, SLA & Refunds",
    "Comparing midnight-to-4 AM operations against daytime baseline (all timestamps in IST; refunds accurately linked to parent orders).",
)

# Segment KPI summary
seg_df = run_sql(f"""
    SELECT
        CASE WHEN is_night = 1 THEN 'Night (00-04 IST)' ELSE 'Day (04-24 IST)' END AS segment,
        is_night,
        COUNT(*) AS orders,
        AVG(gmv) AS aov,
        AVG(discount) AS avg_discount,
        AVG(delivery_fee) AS avg_fee,
        100.0 * AVG(CASE WHEN is_on_time = 1 THEN 1.0 ELSE 0.0 END) AS on_time_pct,
        AVG(delivered_minutes) AS avg_deliv_min,
        100.0 * SUM(refund_amount) / NULLIF(SUM(gmv), 0) AS refund_gmv_pct,
        100.0 * AVG(CASE WHEN is_refunded = 1 THEN 1.0 ELSE 0.0 END) AS refund_order_pct
    FROM orders_delivered
    WHERE {where_sql}
    GROUP BY is_night
    ORDER BY is_night DESC;
""")

night_row = seg_df[seg_df["is_night"] == 1]
day_row = seg_df[seg_df["is_night"] == 0]

c1, c2, c3, c4 = st.columns(4)
with c1:
    n_aov = f"₹{night_row.iloc[0]['aov']:,.2f}" if len(night_row) else "—"
    d_aov = f"Day: ₹{day_row.iloc[0]['aov']:,.2f}" if len(day_row) else ""
    kpi_card("Night AOV (GMV)", n_aov, d_aov, dark=True)
with c2:
    n_ot = f"{night_row.iloc[0]['on_time_pct']:.2f}%" if len(night_row) else "—"
    d_ot = f"Day: {day_row.iloc[0]['on_time_pct']:.2f}%" if len(day_row) else ""
    kpi_card("Night On-Time %", n_ot, d_ot)
with c3:
    n_ref = f"{night_row.iloc[0]['refund_gmv_pct']:.2f}%" if len(night_row) else "—"
    d_ref = f"Day: {day_row.iloc[0]['refund_gmv_pct']:.2f}%" if len(day_row) else ""
    kpi_card("Night Refund Rate (GMV %)", n_ref, d_ref)
with c4:
    n_min = f"{night_row.iloc[0]['avg_deliv_min']:.1f} min" if len(night_row) else "—"
    d_min = f"Day: {day_row.iloc[0]['avg_deliv_min']:.1f} min" if len(day_row) else ""
    kpi_card("Avg Delivery Time (Night)", n_min, d_min)

st.markdown('<div class="section-hdr">24-Hour Demand & SLA Profile (IST)</div>', unsafe_allow_html=True)

hourly_df = run_sql(f"""
    SELECT
        hour_ist,
        CASE WHEN is_night = 1 THEN 'Night (00-04 IST)' ELSE 'Day (04-24 IST)' END AS segment,
        COUNT(*) AS orders,
        AVG(gmv) AS aov,
        100.0 * AVG(CASE WHEN is_on_time = 1 THEN 1.0 ELSE 0.0 END) AS on_time_pct,
        100.0 * SUM(refund_amount) / NULLIF(SUM(gmv), 0) AS refund_gmv_pct,
        AVG(rider_cost) AS rider_cost
    FROM orders_delivered
    WHERE {where_sql}
    GROUP BY hour_ist, is_night
    ORDER BY hour_ist;
""")

col1, col2 = st.columns(2)
with col1:
    fig_h = px.bar(
        hourly_df, x="hour_ist", y="orders", color="segment",
        color_discrete_map={"Night (00-04 IST)": COLORS["night"], "Day (04-24 IST)": COLORS["day"]},
        labels={"hour_ist": "Hour of Day (IST)", "orders": "Delivered Orders", "segment": ""},
    )
    fig_h.update_xaxes(dtick=1)
    st.plotly_chart(style_plotly(fig_h, 360, "Orders by Hour of Day (IST)"), width="stretch")

with col2:
    fig_ot = go.Figure()
    for seg_name, col in [("Night (00-04 IST)", COLORS["night"]), ("Day (04-24 IST)", COLORS["day"])]:
        sub = hourly_df[hourly_df["segment"] == seg_name]
        if len(sub):
            fig_ot.add_trace(go.Scatter(
                x=sub["hour_ist"], y=sub["on_time_pct"], mode="lines+markers",
                name=seg_name, line=dict(color=col, width=2.5), marker=dict(size=7),
            ))
    fig_ot.update_xaxes(title="Hour of Day (IST)", dtick=1)
    fig_ot.update_yaxes(title="On-Time Delivery %")
    st.plotly_chart(style_plotly(fig_ot, 360, "On-Time Delivery % by Hour (IST)"), width="stretch")

col3, col4 = st.columns(2)
with col3:
    fig_aov = px.bar(
        hourly_df, x="hour_ist", y="aov", color="segment",
        color_discrete_map={"Night (00-04 IST)": COLORS["night"], "Day (04-24 IST)": COLORS["day"]},
        labels={"hour_ist": "Hour of Day (IST)", "aov": "Average Order Value (₹)", "segment": ""},
    )
    fig_aov.update_xaxes(dtick=1)
    st.plotly_chart(style_plotly(fig_aov, 340, "Average Order Value (AOV) by Hour"), width="stretch")

with col4:
    fig_ref = px.line(
        hourly_df, x="hour_ist", y="refund_gmv_pct", color="segment", markers=True,
        color_discrete_map={"Night (00-04 IST)": COLORS["loss"], "Day (04-24 IST)": COLORS["day"]},
        labels={"hour_ist": "Hour of Day (IST)", "refund_gmv_pct": "Refund Rate (% of GMV)", "segment": ""},
    )
    fig_ref.update_xaxes(dtick=1)
    st.plotly_chart(style_plotly(fig_ref, 340, "Refund Rate (% of GMV) by Hour — Post +6h Fix"), width="stretch")

st.markdown('<div class="section-hdr">Weekly Demand & Day-of-Week Heatmap</div>', unsafe_allow_html=True)

c5, c6 = st.columns([1.1, 1.0])
with c5:
    wk_df = run_sql(f"""
        SELECT
            week_num,
            CASE WHEN is_night = 1 THEN 'Night (00-04 IST)' ELSE 'Day (04-24 IST)' END AS segment,
            COUNT(*) AS orders,
            AVG(gmv) AS aov
        FROM orders_delivered
        WHERE {where_sql}
        GROUP BY week_num, is_night
        ORDER BY week_num;
    """)
    fig_wk = px.line(
        wk_df, x="week_num", y="orders", color="segment", markers=True,
        color_discrete_map={"Night (00-04 IST)": COLORS["night"], "Day (04-24 IST)": COLORS["day"]},
        labels={"week_num": "Week # (W9 = 28 Sep Launch)", "orders": "Delivered Orders", "segment": ""},
    )
    fig_wk.update_xaxes(dtick=1)
    st.plotly_chart(style_plotly(fig_wk, 340, "Weekly Order Trend (Night vs Day)"), width="stretch")

with c6:
    dow_df = run_sql(f"""
        SELECT dow_num, day_of_week, hour_ist, COUNT(*) AS orders
        FROM orders_delivered
        WHERE {where_sql} AND is_night = 1
        GROUP BY dow_num, day_of_week, hour_ist
        ORDER BY dow_num, hour_ist;
    """)
    if len(dow_df):
        day_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        piv = dow_df.pivot(index="day_of_week", columns="hour_ist", values="orders").reindex(day_order)
        fig_hm = px.imshow(
            piv, text_auto=True, color_continuous_scale="Blues",
            labels=dict(x="Night Hour (IST)", y="Day of Week", color="Orders"),
        )
        st.plotly_chart(style_plotly(fig_hm, 340, "Night Demand Heatmap (Day of Week × Hour)"), width="stretch")
    else:
        st.info("No night orders in the selected period (night delivery launched in Week 9).")

# Side-by-side comparison table
st.markdown('<div class="section-hdr">Night vs Day Summary Table</div>', unsafe_allow_html=True)
disp = seg_df.drop(columns=["is_night"]).copy()
disp.columns = ["Segment", "Orders", "AOV (₹)", "Avg Discount (₹)", "Avg Fee (₹)", "On-Time %", "Avg Deliv Min", "Refund % (GMV)", "Refund % (Orders)"]
st.dataframe(
    disp.style.format({
        "Orders": "{:,}", "AOV (₹)": "₹{:,.2f}", "Avg Discount (₹)": "₹{:,.2f}",
        "Avg Fee (₹)": "₹{:,.2f}", "On-Time %": "{:.2f}%", "Avg Deliv Min": "{:.2f}",
        "Refund % (GMV)": "{:.2f}%", "Refund % (Orders)": "{:.2f}%",
    }),
    width="stretch", hide_index=True,
)
