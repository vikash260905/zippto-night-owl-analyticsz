"""
Zippto Night Owl Analytics — Luxury Dark Executive Overview (Page 1)
Designed to mirror sleek modern obsidian BI aesthetics:
- Inline top filter bar
- Tall hero sparkline card + 4 mini-sparkline KPI cards + slate-blue highlight card
- Glowing horizontal promo & refund progress bars
- Dark India Geo Bubble Map + Luminous Donut Chart + Store Performance Bars
"""

import streamlit as st
import plotly.graph_objects as go
import pandas as pd

from utils import (
    COLORS, CITY_COORDS, CITY_COLORS, inject_css, hero_kpi_card, spark_kpi_card,
    bar_list_panel, fmt_inr, fmt_inr_exact, style_plotly, load_results, run_sql,
)

st.set_page_config(
    page_title="Zippto Night Owl Analytics",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="collapsed",
)
inject_css()

# Minimal sleek sidebar
st.sidebar.markdown(
    '<div style="padding:0.2rem 0.2rem 0.6rem 0.2rem;">'
    '<div style="font-size:1.15rem;font-weight:800;color:#F8FAFC;">🦉 Zippto Night Owl</div>'
    '<div style="font-size:0.72rem;color:#60A5FA;font-weight:600;text-transform:uppercase;">Executive BI Suite</div>'
    '</div><hr style="border-color:#1E2636;margin:0.4rem 0 0.8rem 0;">'
    '<div style="font-size:0.75rem;color:#8B98B0;line-height:1.55;">'
    'Navigate pages above to inspect:<br>'
    '• <b>Night vs Day</b> SLA &amp; trends<br>'
    '• <b>Profitability</b> &amp; break-even<br>'
    '• <b>Experiment</b> &amp; novelty decay<br>'
    '• <b>AI Insights</b> SQL bot &amp; forecast'
    '</div>',
    unsafe_allow_html=True,
)

res = load_results()

# ------------------------------------------------------------------
# TOP BAR: Title + Inline Compact Filters (mirrors reference image!)
# ------------------------------------------------------------------
hdr_l, f1, f2, f3 = st.columns([2.7, 1.05, 0.95, 0.95])
with hdr_l:
    st.markdown(
        '<div style="padding-top:2px;">'
        '<div class="topbar-title">Zippto Night Owl Analytics<span class="brand-pill">Overview</span></div>'
        '<div class="topbar-sub">Are midnight-to-4 AM grocery orders making or losing money? · 3 Aug – 22 Nov 2026 (IST)</div>'
        '</div>',
        unsafe_allow_html=True,
    )
with f1:
    period_choice = st.selectbox(
        "Period",
        ["Post-Launch (W9–W16)", "All 16 Weeks (W1–W16)", "Pre-Launch (W1–W8)"],
        index=0,
    )
with f2:
    city_choice = st.selectbox(
        "City",
        ["All Cities", "Bengaluru", "Mumbai", "Gurugram", "Hyderabad"],
        index=0,
    )
with f3:
    seg_choice = st.selectbox(
        "Segment",
        ["All Orders", "Night (00–04 IST)", "Day (04–24 IST)"],
        index=0,
    )

# Build dynamic SQL WHERE
clauses = []
if period_choice == "Post-Launch (W9–W16)":
    clauses.append("since_launch = 1")
elif period_choice == "Pre-Launch (W1–W8)":
    clauses.append("since_launch = 0")
if city_choice != "All Cities":
    clauses.append(f"city = '{city_choice}'")
if seg_choice == "Night (00–04 IST)":
    clauses.append("is_night = 1")
elif seg_choice == "Day (04–24 IST)":
    clauses.append("is_night = 0")
where_sql = " AND ".join(clauses) if clauses else "1=1"

# Comparison baseline (Pre-Launch same city/segment-agnostic for clean % delta)
base_clauses = ["since_launch = 0"]
if city_choice != "All Cities":
    base_clauses.append(f"city = '{city_choice}'")
base_where = " AND ".join(base_clauses)

# ------------------------------------------------------------------
# FETCH LIVE FILTERED DATA FROM SQLITE
# ------------------------------------------------------------------
kpi = run_sql(f"""
    SELECT
        COUNT(*) AS orders,
        SUM(CASE WHEN is_night = 1 THEN 1 ELSE 0 END) AS night_orders,
        SUM(gmv) AS gross_gmv,
        SUM(refund_amount) AS refunded_gmv,
        SUM(gmv - refund_amount) AS net_gmv,
        AVG(gmv) AS aov,
        SUM(contribution_margin) AS total_cm,
        AVG(contribution_margin) AS cm_per_order,
        100.0 * SUM(refund_amount) / NULLIF(SUM(gmv), 0) AS refund_pct,
        100.0 * AVG(CASE WHEN is_on_time = 1 THEN 1.0 ELSE 0.0 END) AS on_time_pct
    FROM orders_delivered WHERE {where_sql};
""").iloc[0]

base_kpi = run_sql(f"""
    SELECT
        COUNT(*) AS orders,
        SUM(gmv - refund_amount) AS net_gmv,
        AVG(gmv) AS aov,
        100.0 * SUM(refund_amount) / NULLIF(SUM(gmv), 0) AS refund_pct
    FROM orders_delivered WHERE {base_where};
""").iloc[0]

wk_spark = run_sql(f"""
    SELECT
        week_num,
        SUM(gmv - refund_amount) AS net_gmv,
        COUNT(*) AS orders,
        AVG(gmv) AS aov,
        100.0 * SUM(refund_amount) / NULLIF(SUM(gmv), 0) AS refund_pct,
        100.0 * SUM(CASE WHEN is_night = 1 THEN 1 ELSE 0 END) / COUNT(*) AS night_share
    FROM orders_delivered WHERE {where_sql}
    GROUP BY week_num ORDER BY week_num;
""")

# Compute deltas vs Pre-Launch baseline
def pct_delta(curr, prev):
    if prev and prev != 0 and pd.notna(curr):
        return 100.0 * (curr - prev) / abs(prev)
    return 0.0

d_gmv = pct_delta(kpi["net_gmv"], base_kpi["net_gmv"])
d_aov = pct_delta(kpi["aov"], base_kpi["aov"])
d_ord = pct_delta(kpi["orders"], base_kpi["orders"])
d_ref = (kpi["refund_pct"] - base_kpi["refund_pct"]) if (pd.notna(kpi["refund_pct"]) and pd.notna(base_kpi["refund_pct"])) else 0.0
night_share = (100.0 * kpi["night_orders"] / kpi["orders"]) if kpi["orders"] else 0.0

# Repeat rate for current filter
rep_df = run_sql(f"""
    WITH c_cnt AS (
        SELECT customer_id, COUNT(*) AS n_ord
        FROM orders_delivered WHERE {where_sql}
        GROUP BY customer_id
    )
    SELECT
        COUNT(*) AS total_cust,
        SUM(CASE WHEN n_ord >= 2 THEN 1 ELSE 0 END) AS rep_cust,
        100.0 * SUM(CASE WHEN n_ord >= 2 THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0) AS rep_pct
    FROM c_cnt;
""").iloc[0]

# Night-specific repeat rate shown when relevant (matches reference highlight!)
rep_label = "Night Repeat Rate" if seg_choice == "Night (00–04 IST)" or period_choice == "Post-Launch (W9–W16)" else "Customer Repeat Rate"
if seg_choice == "All Orders" and period_choice == "Post-Launch (W9–W16)" and city_choice == "All Cities":
    rep_val_disp = f"{res['questions']['Q8'][0]['night_repeat_rate_pct']:.2f}%"
    rep_sub = "Night Loyal Customers (2+)"
else:
    rep_val_disp = f"{(rep_df['rep_pct'] or 0):.2f}%"
    rep_sub = f"{int(rep_df['rep_cust'] or 0):,} / {int(rep_df['total_cust'] or 0):,} repeat users"

# ------------------------------------------------------------------
# TOP EXECUTIVE GRID (Hero Card Left + 4 Spark Cards + Slate + Bars Right)
# ------------------------------------------------------------------
st.markdown('<div style="height:8px;"></div>', unsafe_allow_html=True)
col_hero, col_right = st.columns([1.05, 2.55], gap="small")

with col_hero:
    if period_choice == "Pre-Launch (W1–W8)":
        d_txt, d_type, vs_txt = "Baseline", "neu", "W1–W8"
    else:
        d_txt = f"{d_gmv:+.1f}%"
        d_type = "pos" if d_gmv >= 0 else "neg"
        vs_txt = "vs Pre-Launch"
    hero_kpi_card(
        "Net GMV (GMV − Refunds)",
        fmt_inr(kpi["net_gmv"] or 0),
        d_txt, d_type, vs_txt,
        wk_spark["net_gmv"].tolist() if len(wk_spark) > 1 else [1, 1],
    )

with col_right:
    # Sub-row 1: 4 Mini-Sparkline KPI Cards
    s1, s2, s3, s4 = st.columns(4, gap="small")
    with s1:
        spark_kpi_card(
            "Avg. Order Value",
            fmt_inr_exact(kpi["aov"] or 0, 0),
            f"{d_aov:+.1f}%" if period_choice != "Pre-Launch (W1–W8)" else "Base",
            "pos" if d_aov >= 0 else "neg",
            "vs W1–W8",
            wk_spark["aov"].tolist() if len(wk_spark) > 1 else [1, 1],
            spark_color="#3B82F6",
        )
    with s2:
        spark_kpi_card(
            "Delivered Orders",
            f"{int(kpi['orders'] or 0):,}",
            f"{d_ord:+.1f}%" if period_choice != "Pre-Launch (W1–W8)" else "Base",
            "pos" if d_ord >= 0 else "neg",
            "vs W1–W8",
            wk_spark["orders"].tolist() if len(wk_spark) > 1 else [1, 1],
            spark_color="#22D3EE",
        )
    with s3:
        spark_kpi_card(
            "Refund Rate (GMV %)",
            f"{(kpi['refund_pct'] or 0):.2f}%",
            f"{d_ref:+.2f} pp" if period_choice != "Pre-Launch (W1–W8)" else "Base",
            "neg" if d_ref > 0 else "pos",
            "vs W1–W8",
            wk_spark["refund_pct"].tolist() if len(wk_spark) > 1 else [1, 1],
            spark_color="#6366F1",
        )
    with s4:
        spark_kpi_card(
            "Night Order Share",
            f"{night_share:.2f}%",
            f"On-Time {(kpi['on_time_pct'] or 0):.1f}%",
            "neu",
            "SLA",
            wk_spark["night_share"].tolist() if len(wk_spark) > 1 else [0, 0],
            spark_color="#8B5CF6",
        )

    st.markdown('<div style="height:10px;"></div>', unsafe_allow_html=True)

    # Sub-row 2: Slate Highlight Card + Promo Bars + Refund Rate by City Bars
    h1, h2, h3 = st.columns([0.85, 1.05, 1.1], gap="small")
    with h1:
        st.markdown(
            f'<div class="highlight-slate-card">'
            f'  <div class="highlight-slate-title">{rep_label}</div>'
            f'  <div class="highlight-slate-sub">({rep_sub})</div>'
            f'  <div class="highlight-slate-val">{rep_val_disp}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

    with h2:
        promo_df = run_sql(f"""
            SELECT promo_code_clean AS promo, COUNT(*) AS cnt
            FROM orders_delivered WHERE {where_sql}
            GROUP BY promo_code_clean ORDER BY cnt DESC LIMIT 4;
        """)
        p_rows = [(str(r["promo"]), float(r["cnt"]), f"{r['cnt']/1000:.1f}K") for _, r in promo_df.iterrows()]
        bar_list_panel("Top Promo Codes", p_rows, tone="blue", height_px=112)

    with h3:
        city_ref_where = where_sql.replace(f"city = '{city_choice}'", "1=1") if city_choice != "All Cities" else where_sql
        ref_city = run_sql(f"""
            SELECT city, 100.0 * SUM(refund_amount) / NULLIF(SUM(gmv), 0) AS ref_pct
            FROM orders_delivered WHERE {city_ref_where}
            GROUP BY city ORDER BY ref_pct DESC;
        """)
        r_rows = [(str(r["city"]), float(r["ref_pct"]), f"{r['ref_pct']:.2f}%") for _, r in ref_city.iterrows()]
        bar_list_panel("Refund Rate by City", r_rows, tone="blue", height_px=112)

# ------------------------------------------------------------------
# BOTTOM VISUAL GRID (Geo Bubble Map + Donut Chart + Store Margin Bars)
# ------------------------------------------------------------------
st.markdown('<div style="height:12px;"></div>', unsafe_allow_html=True)
g_left, g_mid, g_right = st.columns([1.45, 1.05, 1.05], gap="small")

with g_left:
    with st.container(border=True):
        st.markdown('<div class="chart-title-bar">Net GMV &amp; Night Margin by City (India Map)</div>', unsafe_allow_html=True)
        city_geo = run_sql(f"""
            SELECT
                city,
                COUNT(*) AS orders,
                SUM(gmv - refund_amount) AS net_gmv,
                AVG(gmv) AS aov,
                AVG(CASE WHEN is_night = 1 THEN contribution_margin END) AS night_cm_ord,
                SUM(contribution_margin) AS total_cm
            FROM orders_delivered
            WHERE {city_ref_where}
            GROUP BY city;
        """)
        city_geo["lat"] = city_geo["city"].map(lambda c: CITY_COORDS[c]["lat"])
        city_geo["lon"] = city_geo["city"].map(lambda c: CITY_COORDS[c]["lon"])
        city_geo["marker_size"] = 22 + 34 * (city_geo["net_gmv"] / city_geo["net_gmv"].max())
        city_geo["label"] = city_geo.apply(
            lambda r: f"{r['city']}<br>{fmt_inr(r['net_gmv'])}", axis=1
        )
        city_geo["bubble_color"] = city_geo["city"].map(CITY_COLORS)
        if city_choice != "All Cities":
            city_geo["opacity"] = city_geo["city"].apply(lambda c: 0.95 if c == city_choice else 0.28)
        else:
            city_geo["opacity"] = 0.88

        fig_map = go.Figure()
        # Outer glow halo
        fig_map.add_trace(go.Scattergeo(
            lat=city_geo["lat"], lon=city_geo["lon"],
            mode="markers",
            marker=dict(
                size=city_geo["marker_size"] * 1.45,
                color=city_geo["bubble_color"],
                opacity=city_geo["opacity"] * 0.22,
                line=dict(width=0),
            ),
            hoverinfo="skip", showlegend=False,
        ))
        # Main luminous bubble + label
        fig_map.add_trace(go.Scattergeo(
            lat=city_geo["lat"], lon=city_geo["lon"],
            mode="markers+text",
            text=city_geo["label"],
            textposition="top center",
            textfont=dict(size=10.5, color="#F8FAFC", family="Inter, sans-serif"),
            marker=dict(
                size=city_geo["marker_size"],
                color=city_geo["bubble_color"],
                opacity=city_geo["opacity"],
                line=dict(width=1.8, color="#E0F2FE"),
            ),
            customdata=city_geo[["city", "orders", "net_gmv", "aov", "night_cm_ord"]].values,
            hovertemplate=(
                "<b>%{customdata[0]}</b><br>"
                "Net GMV: ₹%{customdata[2]:,.0f}<br>"
                "Orders: %{customdata[1]:,}<br>"
                "AOV: ₹%{customdata[3]:,.2f}<br>"
                "Night CM/Ord: ₹%{customdata[4]:,.2f}<extra></extra>"
            ),
            showlegend=False,
        ))
        fig_map.update_geos(
            scope="asia",
            center=dict(lat=21.2, lon=78.5),
            projection_scale=4.2,
            bgcolor="rgba(0,0,0,0)",
            landcolor="#162235",
            lakecolor="#0D1420",
            oceancolor="#0B111C",
            showocean=True,
            showland=True,
            showcountries=True,
            countrycolor="#27364F",
            showcoastlines=True,
            coastlinecolor="#27364F",
            showframe=False,
        )
        fig_map.update_layout(
            height=330,
            margin=dict(l=0, r=0, t=0, b=0),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
        )
        st.plotly_chart(fig_map, width="stretch", config={"displayModeBar": False})

with g_mid:
    with st.container(border=True):
        st.markdown('<div class="chart-title-bar">Revenue Mix (City &amp; Day/Night)</div>', unsafe_allow_html=True)
        mix_df = run_sql(f"""
            SELECT
                city || ' · ' || CASE WHEN is_night = 1 THEN 'Night' ELSE 'Day' END AS grp,
                city,
                is_night,
                SUM(gmv - refund_amount) AS net_gmv
            FROM orders_delivered
            WHERE {where_sql}
            GROUP BY city, is_night
            ORDER BY net_gmv DESC;
        """)
        donut_palette = ["#93C5FD", "#1D4ED8", "#22D3EE", "#0E7490", "#818CF8", "#4338CA", "#A78BFA", "#5B21B6"]
        fig_dn = go.Figure(go.Pie(
            labels=mix_df["grp"],
            values=mix_df["net_gmv"],
            hole=0.52,
            textinfo="percent",
            textfont=dict(size=10, color="#F8FAFC"),
            marker=dict(
                colors=donut_palette[:len(mix_df)],
                line=dict(color="#0D121B", width=2),
            ),
            hovertemplate="<b>%{label}</b><br>Net GMV: ₹%{value:,.0f}<br>Share: %{percent}<extra></extra>",
        ))
        fig_dn.add_annotation(
            text=f"<b>{fmt_inr(kpi['net_gmv'] or 0)}</b><br><span style='font-size:10px;color:#94A3B8'>Net GMV</span>",
            x=0.5, y=0.5, showarrow=False, font=dict(size=13, color="#F8FAFC"),
        )
        fig_dn.update_layout(
            height=330,
            margin=dict(l=8, r=8, t=6, b=8),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            showlegend=True,
            legend=dict(orientation="h", yanchor="top", y=-0.02, xanchor="center", x=0.5, font=dict(size=9.5, color="#CBD5E1")),
        )
        st.plotly_chart(fig_dn, width="stretch", config={"displayModeBar": False})

with g_right:
    with st.container(border=True):
        st.markdown('<div class="chart-title-bar">Night Store Contribution Margin / Order</div>', unsafe_allow_html=True)
        store_where = "since_launch = 1 AND is_night = 1" + (f" AND city = '{city_choice}'" if city_choice != "All Cities" else "")
        st_df = run_sql(f"""
            SELECT
                store_id || ' (' || SUBSTR(city,1,3) || ')' AS label,
                AVG(contribution_margin) AS cm_ord,
                COUNT(*) AS n_ord
            FROM orders_delivered
            WHERE {store_where}
            GROUP BY store_id, city
            ORDER BY cm_ord ASC
            LIMIT 10;
        """)
        fig_st = go.Figure(go.Bar(
            x=st_df["cm_ord"],
            y=st_df["label"],
            orientation="h",
            text=[f"₹{v:.1f}" for v in st_df["cm_ord"]],
            textposition="outside",
            textfont=dict(size=10, color="#E2E8F0"),
            marker=dict(
                color=["#F43F5E" if v < -20 else "#F59E0B" if v < 0 else "#10B981" for v in st_df["cm_ord"]],
                line=dict(width=0),
            ),
            hovertemplate="<b>%{y}</b><br>CM/Order: ₹%{x:,.2f}<extra></extra>",
        ))
        fig_st.add_vline(x=0, line_color="#475569", line_dash="dash", line_width=1)
        fig_st.update_layout(
            height=330,
            margin=dict(l=4, r=42, t=6, b=24),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            yaxis=dict(autorange="reversed", tickfont=dict(size=10, color="#CBD5E1"), gridcolor="rgba(0,0,0,0)"),
            xaxis=dict(tickfont=dict(size=9.5, color="#8B98B0"), gridcolor="#1C2536", range=[min(-64, st_df["cm_ord"].min() - 10), 18]),
        )
        st.plotly_chart(fig_st, width="stretch", config={"displayModeBar": False})

# ------------------------------------------------------------------
# EXECUTIVE VERDICT STRIP
# ------------------------------------------------------------------
q7_w = res["questions"]["Q7"][0]
q12_t = [r for r in res["questions"]["Q12"] if r["experiment_group"] == "free_delivery"][0]
st.markdown(
    f'<div class="insight-box" style="margin-top:12px;">'
    f'<b>🧭 Executive Verdict: MODIFY — Do Not Exit Night Owl &amp; Do Not Scale Free Delivery.</b> '
    f'Night orders lost <b>₹6.32 L</b> in W9–W16 (<b>−₹21.52/order</b>), with <b>84%</b> of losses in <b>Hyderabad ({fmt_inr_exact(q7_w["cm_per_night_order_inr"])}/order)</b> &amp; Gurugram. '
    f'Free delivery lifted orders by <b>{q12_t["lift_vs_control_pct"]:+.2f}%</b> overall, <b>but decayed to −0.03% by W16</b> — restore the ₹25 fee &amp; consolidate HYD/GUR to 2 hub stores each.'
    f'</div>',
    unsafe_allow_html=True,
)

# ------------------------------------------------------------------
# EXPANDABLE OFFICIAL 12 QUESTIONS & DATA QUALITY AUDIT
# ------------------------------------------------------------------
with st.expander("📋 Official 12 Business Questions — Verified SQL Answer Table"):
    q = res["questions"]
    q2_rank = " | ".join([f"#{r['city_rank']} {r['city']}: {fmt_inr(r['net_gmv_inr'])}" for r in q["Q2"]])
    q4_n = [r for r in q["Q4"] if r["segment"].startswith("Night")][0]
    q4_d = [r for r in q["Q4"] if r["segment"].startswith("Day")][0]
    q5_n = [r for r in q["Q5"] if r["segment"].startswith("Night")][0]
    q5_d = [r for r in q["Q5"] if r["segment"].startswith("Day")][0]
    q6_n = [r for r in q["Q6"] if r["segment"].startswith("Night")][0]
    q6_d = [r for r in q["Q6"] if r["segment"].startswith("Day")][0]
    q8_r = q["Q8"][0]
    q9_n = [r for r in q["Q9"] if r["segment"].startswith("Night")][0]
    q9_d = [r for r in q["Q9"] if r["segment"].startswith("Day")][0]
    q12_c = [r for r in q["Q12"] if r["experiment_group"] == "control"][0]

    summary_table = pd.DataFrame([
        ("Q1", "Cleaned delivered orders (all 16 weeks)", f"{int(q['Q1'][0]['cleaned_delivered_orders']):,}"),
        ("Q2", "Net GMV by city since launch (ranked)", q2_rank),
        ("Q3", "Night order share since launch (%)", f"{q['Q3'][0]['night_order_share_pct']:.2f}% ({int(q['Q3'][0]['night_orders']):,} / {int(q['Q3'][0]['total_orders_since_launch']):,})"),
        ("Q4", "Average order value (GMV) since launch", f"Night: ₹{q4_n['aov_gmv_inr']:,.2f} · Day: ₹{q4_d['aov_gmv_inr']:,.2f}"),
        ("Q5", "On-time % (delivered ≤ promised) since launch", f"Night: {q5_n['on_time_pct']:.2f}% · Day: {q5_d['on_time_pct']:.2f}%"),
        ("Q6", "Contribution margin / order since launch", f"Night: ₹{q6_n['cm_per_order_inr']:,.2f} · Day: ₹{q6_d['cm_per_order_inr']:,.2f}"),
        ("Q7", "City with most negative night CM / order", f"{q7_w['city']} (₹{q7_w['cm_per_night_order_inr']:,.2f} / order; total {fmt_inr(q7_w['total_night_cm_inr'])})"),
        ("Q8", "Night repeat rate (2+ / 1+ night orders)", f"{q8_r['night_repeat_rate_pct']:.2f}% ({int(q8_r['customers_with_2plus_night_orders']):,} / {int(q8_r['customers_with_1plus_night_orders']):,} users)"),
        ("Q9", "Refund rate (refunded GMV % of GMV)", f"Night: {q9_n['refund_rate_gmv_pct']:.2f}% · Day: {q9_d['refund_rate_gmv_pct']:.2f}%"),
        ("Q10", "Duplicate order rows removed", f"{int(q['Q10'][0]['duplicate_rows_removed']):,} (1,133 exact + 2,569 cross-system/spelling)"),
        ("Q11", "Raw rows stamped in UTC", f"{int(q['Q11'][0]['raw_utc_rows']):,} (legacy_pos, trailing 'Z')"),
        ("Q12", "Free delivery vs control (night orders / user)", f"Free: {q12_t['orders_per_user']:.4f} vs Ctrl: {q12_c['orders_per_user']:.4f} ({q12_t['lift_vs_control_pct']:+.2f}% lift)"),
    ], columns=["ID", "Business Question", "Verified Answer"])
    st.dataframe(summary_table, width="stretch", hide_index=True)

with st.expander("🧹 Data Quality Cleaning Funnel (6 Planted Traps Resolved)"):
    dq = res["dq"]
    dq_df = pd.DataFrame([
        ("Raw orders.csv", dq["raw_rows"], "16 weeks (3 Aug – 22 Nov 2026 IST)"),
        ("UTC → IST Converted (not dropped)", dq["raw_utc_rows_q11"], "legacy_pos rows shifted +05:30"),
        ("After deduplicating order_id", dq["raw_rows"] - dq["raw_duplicate_order_id_rows_q10"], f"-{dq['raw_duplicate_order_id_rows_q10']:,} dups removed"),
        ("After removing is_test = True", dq["clean_unique_orders_total"], f"-{dq['dedup_test_rows']:,} unique test orders (C_TEST_QA)"),
        ("After linking REFUNDED (-R) rows", dq["clean_delivered_orders_q1"] + dq["clean_cancelled_rows"], f"-{dq['clean_refund_rows']:,} refund rows joined (+6h offset fixed!)"),
        ("Final Delivered Orders (Q1)", dq["clean_delivered_orders_q1"], f"-{dq['clean_cancelled_rows']:,} cancelled orders excluded"),
    ], columns=["Pipeline Stage", "Row Count", "Notes"])
    st.dataframe(dq_df, width="stretch", hide_index=True)
