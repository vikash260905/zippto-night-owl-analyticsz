"""
Page 3 — Unit Economics & Profitability Analysis
Contribution margin waterfall, city & hour breakdown, all 16 night stores, interactive break-even simulator.
"""

import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd

from utils import (
    COLORS, inject_css, hero, kpi_card, fmt_inr, fmt_inr_exact,
    style_plotly, load_results, run_sql, render_sidebar_filters,
)

st.set_page_config(page_title="Profitability | Zippto Night Owl", page_icon="💰", layout="wide")
inject_css()

_, cities = render_sidebar_filters(show_period=False, show_cities=True)
city_in = ", ".join([f"'{c}'" for c in cities])
res = load_results()

hero(
    "💰 Profitability & Unit Economics Analysis",
    "Post-launch (W9–W16) contribution margin including rider costs, ₹7 packaging, and ₹2,300/store-night fixed store overhead across all operating store-nights.",
)

# Exact cost toggle (official cost_sheet vs refund-adjusted sensitivity)
adj_mode = st.toggle(
    "Include refund margin sensitivity (deduct 22% × refunded GMV from Net Revenue)",
    value=False,
    help="Official cost_sheet.json defines Net Revenue = 22% × (GMV − discount) + delivery fee. Toggle on to test deducting lost goods margin on refunded orders.",
)
cm_col = "contribution_margin_ex_refund" if adj_mode else "contribution_margin"
nr_col = "net_revenue_ex_refund" if adj_mode else "net_revenue"

# KPI Row — Night Unit Economics
n_econ = run_sql(f"""
    SELECT
        COUNT(*) AS orders,
        AVG({nr_col}) AS avg_nr,
        AVG(rider_cost) AS avg_rider,
        AVG(packaging_cost) AS avg_pkg,
        AVG(allocated_night_store_cost) AS avg_store,
        AVG({cm_col}) AS cm_per_order,
        SUM(rider_cost) AS total_rider,
        SUM(packaging_cost) AS total_pkg,
        SUM(allocated_night_store_cost) AS total_store,
        SUM({cm_col}) AS total_cm
    FROM orders_delivered
    WHERE since_launch = 1 AND is_night = 1 AND city IN ({city_in});
""").iloc[0]

c1, c2, c3, c4, c5 = st.columns(5)
with c1:
    kpi_card("Night Net Rev / Order", fmt_inr_exact(n_econ["avg_nr"]), "22%×(GMV−Disc) + Fee", dark=True)
with c2:
    kpi_card("Rider Cost / Order", fmt_inr_exact(n_econ["avg_rider"]), f"Total: {fmt_inr(n_econ['total_rider'])}")
with c3:
    kpi_card("Packaging / Order", fmt_inr_exact(n_econ["avg_pkg"]), f"Total: {fmt_inr(n_econ['total_pkg'])}")
with c4:
    kpi_card("Store Cost / Order", fmt_inr_exact(n_econ["avg_store"]), f"Total: {fmt_inr(n_econ['total_store'])}")
with c5:
    cls = "pos" if n_econ["cm_per_order"] >= 0 else "neg"
    kpi_card("Night CM / Order", fmt_inr_exact(n_econ["cm_per_order"]), f"Total: {fmt_inr(n_econ['total_cm'])}", sub_cls=cls)

# Waterfall + City Night CM
st.markdown('<div class="section-hdr">Night Order Unit Economics Waterfall & City Margin</div>', unsafe_allow_html=True)
col1, col2 = st.columns([1.05, 1.15])

with col1:
    fig_wf = go.Figure(go.Waterfall(
        orientation="v",
        measure=["relative", "relative", "relative", "relative", "total"],
        x=["Net Revenue", "Rider Cost", "Packaging", "Night Store Overhead", "Contribution Margin"],
        y=[n_econ["avg_nr"], -n_econ["avg_rider"], -n_econ["avg_pkg"], -n_econ["avg_store"], 0],
        text=[
            f"₹{n_econ['avg_nr']:.2f}",
            f"-₹{n_econ['avg_rider']:.2f}",
            f"-₹{n_econ['avg_pkg']:.2f}",
            f"-₹{n_econ['avg_store']:.2f}",
            f"₹{n_econ['cm_per_order']:.2f}",
        ],
        textposition="outside",
        increasing=dict(marker=dict(color=COLORS["profit"])),
        decreasing=dict(marker=dict(color=COLORS["loss"])),
        totals=dict(marker=dict(color=COLORS["profit"] if n_econ["cm_per_order"] >= 0 else "#F43F5E")),
        connector=dict(line=dict(color="#334155", width=1.2)),
    ))
    fig_wf.update_yaxes(title="INR per Night Order")
    st.plotly_chart(style_plotly(fig_wf, 380, "Per-Order Night CM Waterfall (₹)"), width="stretch")

with col2:
    city_cm = run_sql(f"""
        WITH csc AS (
            SELECT city, SUM(night_store_cost) AS store_cost FROM store_nights
            WHERE city IN ({city_in}) GROUP BY city
        ),
        co AS (
            SELECT
                city,
                COUNT(*) AS night_orders,
                SUM({nr_col}) AS net_rev,
                SUM(rider_cost) AS rider,
                SUM(packaging_cost) AS pkg
            FROM orders_delivered
            WHERE since_launch = 1 AND is_night = 1 AND city IN ({city_in})
            GROUP BY city
        )
        SELECT
            co.city,
            co.night_orders,
            ROUND((co.net_rev - co.rider - co.pkg) / co.night_orders, 2) AS cm_before_store,
            ROUND(csc.store_cost / co.night_orders, 2) AS store_cost_per_order,
            ROUND((co.net_rev - co.rider - co.pkg - csc.store_cost) / co.night_orders, 2) AS cm_per_order,
            ROUND(co.net_rev - co.rider - co.pkg - csc.store_cost, 2) AS total_cm
        FROM co JOIN csc ON co.city = csc.city
        ORDER BY cm_per_order ASC;
    """)
    city_cm["color"] = city_cm["cm_per_order"].apply(lambda x: "Profit" if x >= 0 else "Loss")
    fig_c = px.bar(
        city_cm, x="city", y="cm_per_order", color="color", text="cm_per_order",
        color_discrete_map={"Profit": COLORS["profit"], "Loss": COLORS["loss"]},
        labels={"city": "City", "cm_per_order": "CM per Night Order (₹)", "color": ""},
    )
    fig_c.update_traces(texttemplate="₹%{text:.2f}", textposition="outside")
    fig_c.add_hline(y=0, line_dash="dash", line_color="#64748B")
    st.plotly_chart(style_plotly(fig_c, 380, "Contribution Margin per Night Order by City (Q7)"), width="stretch")

# Hourly CM + City x Hour Heatmap
st.markdown('<div class="section-hdr">Profitability by Hour & City × Hour Loss Pockets</div>', unsafe_allow_html=True)
col3, col4 = st.columns([1.1, 1.0])

with col3:
    hr_cm = run_sql(f"""
        SELECT
            hour_ist,
            CASE WHEN is_night = 1 THEN 'Night (00-04 IST)' ELSE 'Day (04-24 IST)' END AS segment,
            COUNT(*) AS orders,
            ROUND(AVG({cm_col}), 2) AS cm_per_order,
            ROUND(SUM({cm_col}), 2) AS total_cm
        FROM orders_delivered
        WHERE since_launch = 1 AND city IN ({city_in})
        GROUP BY hour_ist, is_night
        ORDER BY hour_ist;
    """)
    hr_cm["bar_color"] = hr_cm["cm_per_order"].apply(lambda x: "Profitable" if x >= 0 else "Loss-Making")
    fig_hc = px.bar(
        hr_cm, x="hour_ist", y="cm_per_order", color="bar_color",
        color_discrete_map={"Profitable": COLORS["profit"], "Loss-Making": COLORS["loss"]},
        labels={"hour_ist": "Hour of Day (IST)", "cm_per_order": "CM / Order (₹)", "bar_color": ""},
    )
    fig_hc.update_xaxes(dtick=1)
    fig_hc.add_hline(y=0, line_dash="dash", line_color="#64748B")
    st.plotly_chart(style_plotly(fig_hc, 350, "Contribution Margin / Order Across All 24 Hours"), width="stretch")

with col4:
    ch_cm = run_sql(f"""
        SELECT city, hour_ist, ROUND(AVG({cm_col}), 2) AS cm_per_order
        FROM orders_delivered
        WHERE since_launch = 1 AND is_night = 1 AND city IN ({city_in})
        GROUP BY city, hour_ist;
    """)
    if len(ch_cm):
        piv = ch_cm.pivot(index="city", columns="hour_ist", values="cm_per_order")
        fig_hm = px.imshow(
            piv, text_auto=".1f", color_continuous_scale="RdYlGn", color_continuous_midpoint=0,
            labels=dict(x="Night Hour (IST)", y="City", color="CM/Order (₹)"),
        )
        st.plotly_chart(style_plotly(fig_hm, 350, "City × Night Hour CM / Order Heatmap (₹)"), width="stretch")

# Store-level table
st.markdown('<div class="section-hdr">Store-Level Night Profitability (All Operating Night Stores)</div>', unsafe_allow_html=True)
store_df = run_sql(f"""
    WITH sc AS (
        SELECT store_id, city, COUNT(*) AS nights, SUM(night_store_cost) AS fixed_cost
        FROM store_nights WHERE city IN ({city_in}) GROUP BY store_id, city
    ),
    so AS (
        SELECT
            store_id, COUNT(*) AS night_orders, AVG(gmv) AS aov,
            SUM({nr_col}) AS net_rev, SUM(rider_cost) AS rider, SUM(packaging_cost) AS pkg
        FROM orders_delivered
        WHERE since_launch = 1 AND is_night = 1 AND city IN ({city_in})
        GROUP BY store_id
    )
    SELECT
        sc.store_id, sc.city, so.night_orders,
        ROUND(1.0 * so.night_orders / sc.nights, 1) AS orders_per_night,
        ROUND(so.aov, 2) AS aov_inr,
        ROUND((so.net_rev - so.rider - so.pkg) / so.night_orders, 2) AS cm_before_store,
        ROUND(sc.fixed_cost / so.night_orders, 2) AS store_cost_per_order,
        ROUND((so.net_rev - so.rider - so.pkg - sc.fixed_cost) / so.night_orders, 2) AS cm_per_order,
        ROUND(so.net_rev - so.rider - so.pkg - sc.fixed_cost, 2) AS total_cm_inr
    FROM sc JOIN so ON sc.store_id = so.store_id
    ORDER BY cm_per_order ASC;
""")
st.dataframe(
    store_df.style.format({
        "night_orders": "{:,}", "orders_per_night": "{:.1f}", "aov_inr": "₹{:,.2f}",
        "cm_before_store": "₹{:,.2f}", "store_cost_per_order": "₹{:,.2f}",
        "cm_per_order": "₹{:,.2f}", "total_cm_inr": "₹{:,.0f}",
    }).background_gradient(subset=["cm_per_order"], cmap="RdYlGn"),
    width="stretch", hide_index=True,
)

# Interactive Break-Even Simulator!
st.markdown('<div class="section-hdr">Interactive Night Owl Break-Even Simulator</div>', unsafe_allow_html=True)
s1, s2, s3, s4 = st.columns(4)
with s1:
    sim_fee = st.slider("Night Delivery Fee (₹)", 0, 60, 25, 5)
with s2:
    sim_aov = st.slider("Target Night AOV (₹)", 300, 1000, int(round(res["profitability"]["avg_aov_night"])), 25)
with s3:
    sim_opn = st.slider("Orders / Store-Night", 15, 75, int(round(res["profitability"]["breakeven_matrix"][0]["current_orders_per_sn"])), 1)
with s4:
    sim_store_cost = st.slider("Night Store Cost / Night (₹)", 1000, 3500, 2300, 100)

avg_disc = res["profitability"]["avg_discount_night"]
sim_nr = 0.22 * (sim_aov - avg_disc) + sim_fee
sim_cm_var = sim_nr - 58.0 - 7.0
sim_cm = sim_cm_var - (sim_store_cost / sim_opn)
sim_total_8w = sim_cm * sim_opn * 16 * 56
be_opn = (sim_store_cost / sim_cm_var) if sim_cm_var > 0 else float("inf")

b1, b2, b3, b4 = st.columns(4)
with b1:
    kpi_card("Simulated Net Rev / Order", f"₹{sim_nr:,.2f}", f"Avg disc kept at ₹{avg_disc:.2f}")
with b2:
    kpi_card("Simulated CM / Order", f"₹{sim_cm:,.2f}", "Profitable!" if sim_cm >= 0 else "Loss-making", sub_cls="pos" if sim_cm >= 0 else "neg")
with b3:
    kpi_card("Break-Even Orders / Store-Night", f"{be_opn:.1f}" if be_opn < 999 else "Never", f"Current avg: {res['profitability']['breakeven_matrix'][0]['current_orders_per_sn']:.1f}")
with b4:
    kpi_card("Projected 8-Week Total Night CM", fmt_inr(sim_total_8w), "Across 16 stores × 56 nights", dark=(sim_cm >= 0))
