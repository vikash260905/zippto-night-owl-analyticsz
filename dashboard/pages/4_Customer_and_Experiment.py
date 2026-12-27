"""
Page 4 — Customer Retention & Free-Delivery A/B Experiment Analysis
Statistical tests (SRM, Welch t-test, z-test, 95% CIs), weekly novelty effect, pre-launch balance, cohorts.
"""

import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd

from utils import (
    COLORS, inject_css, hero, kpi_card, fmt_inr_exact,
    style_plotly, load_results, run_sql, render_sidebar_filters,
)

st.set_page_config(page_title="Customers & Experiment | Zippto Night Owl", page_icon="🧪", layout="wide")
inject_css()

render_sidebar_filters(show_period=False, show_cities=False)
res = load_results()
exp = res["experiment_stats"]
ret = res["retention"]
q8 = res["questions"]["Q8"][0]
q12 = pd.DataFrame(res["questions"]["Q12"])
q12_t = q12[q12["experiment_group"] == "free_delivery"].iloc[0]
q12_c = q12[q12["experiment_group"] == "control"].iloc[0]

hero(
    "🧪 Customer Behavior & Free-Delivery Experiment (Q8 & Q12)",
    "Assigned-user-level evaluation across all 42,000 randomized customers (21,098 Free Delivery vs 20,902 Control) since 28 Sep 2026.",
)

# Top Experiment KPI Row
c1, c2, c3, c4, c5 = st.columns(5)
with c1:
    kpi_card("Free Delivery Orders/User", f"{q12_t['orders_per_user']:.4f}", f"{int(q12_t['total_night_orders']):,} orders / {int(q12_t['assigned_users']):,} users", dark=True)
with c2:
    kpi_card("Control Orders/User", f"{q12_c['orders_per_user']:.4f}", f"{int(q12_c['total_night_orders']):,} orders / {int(q12_c['assigned_users']):,} users")
with c3:
    sig_txt = "Stat. Sig (p < 0.001)" if exp["orders_per_user"]["p_value"] < 0.001 else f"p={exp['orders_per_user']['p_value']:.4f}"
    kpi_card("Order Lift (Q12)", f"{exp['orders_per_user']['lift_pct']:+.2f}%", sig_txt, sub_cls="pos")
with c4:
    kpi_card("Conversion Rate Diff", f"{exp['conversion_rate']['diff_pp']:+.2f} pp", f"{exp['conversion_rate']['rate_treat_pct']:.2f}% vs {exp['conversion_rate']['rate_ctrl_pct']:.2f}%")
with c5:
    kpi_card("Night Repeat Rate (Q8)", f"{q8['night_repeat_rate_pct']:.2f}%", f"Day baseline: {ret['day_repeat_rate_pct']:.2f}%")

# SRM & Economic Trade-off Banner
srm = exp["srm"]
cm_u = exp["cm_per_user_all_in"]
cm_cls = "alert-loss" if cm_u["diff"] < 0 else "alert-profit"
st.markdown(
    f'<div class="{cm_cls}">'
    f'<b>✅ Experiment Validity:</b> SRM check passes (χ² = {srm["chi2"]:.3f}, p = {srm["p_value"]:.4f}) · '
    f'Pre-launch day orders/user balance passes (p = {exp["pre_launch_balance"]["p_value"]:.4f}) · '
    f'Daytime cannibalization check (p = {exp["day_cannibalization"]["p_value"]:.4f}).<br>'
    f'<b>⚠️ Margin Impact:</b> Free delivery waives ₹25/order, changing Night CM/assigned user by '
    f'<b>₹{cm_u["diff"]:+.2f}</b> (Treat: ₹{cm_u["mean_treat"]:.2f} vs Ctrl: ₹{cm_u["mean_ctrl"]:.2f}, p = {cm_u["p_value"]:.2e}).'
    f'</div>',
    unsafe_allow_html=True,
)

# Experiment Charts — Group Comparison & Weekly Novelty Effect
st.markdown('<div class="section-hdr">A/B Experiment Performance & Weekly Novelty Effect (W9–W16)</div>', unsafe_allow_html=True)
col1, col2 = st.columns(2)

nov_df = pd.DataFrame(exp["weekly_novelty"])
with col1:
    fig_opu = go.Figure()
    fig_opu.add_trace(go.Scatter(
        x=nov_df["week_label"], y=nov_df["opu_treat"], mode="lines+markers",
        name="Free Delivery (₹0 fee)", line=dict(color=COLORS["treat"], width=3), marker=dict(size=8),
    ))
    fig_opu.add_trace(go.Scatter(
        x=nov_df["week_label"], y=nov_df["opu_ctrl"], mode="lines+markers",
        name="Control (₹25 fee)", line=dict(color=COLORS["control"], width=3), marker=dict(size=8),
    ))
    fig_opu.update_yaxes(title="Night Orders per Assigned User")
    fig_opu.update_xaxes(title="Week Post-Launch")
    st.plotly_chart(style_plotly(fig_opu, 350, "Weekly Night Orders per Assigned User"), width="stretch")

with col2:
    fig_lift = px.bar(
        nov_df, x="week_label", y="lift_pct", text="lift_pct",
        color_discrete_sequence=[COLORS["treat"]],
        labels={"week_label": "Week Post-Launch", "lift_pct": "Lift vs Control (%)"},
    )
    fig_lift.update_traces(texttemplate="%{text:+.1f}%", textposition="outside")
    fig_lift.add_hline(y=exp["orders_per_user"]["lift_pct"], line_dash="dash", line_color=COLORS["night"],
                       annotation_text=f"Overall Lift: {exp['orders_per_user']['lift_pct']:+.1f}%")
    st.plotly_chart(style_plotly(fig_lift, 350, "Weekly % Lift in Night Orders/User (Novelty Check)"), width="stretch")

# Full Statistical Test Scorecard
st.markdown('<div class="section-hdr">Statistical Significance Scorecard (95% Confidence Intervals)</div>', unsafe_allow_html=True)
stats_rows = [
    ("Night Orders / Assigned User", f"{exp['orders_per_user']['mean_treat']:.4f}", f"{exp['orders_per_user']['mean_ctrl']:.4f}",
     f"{exp['orders_per_user']['diff']:+.4f} ({exp['orders_per_user']['lift_pct']:+.2f}%)",
     f"[{exp['orders_per_user']['ci_low']:.4f}, {exp['orders_per_user']['ci_high']:.4f}]",
     f"{exp['orders_per_user']['p_value']:.2e}", "Yes" if exp["orders_per_user"]["significant_5pct"] else "No"),
    ("Night Conversion Rate (%)", f"{exp['conversion_rate']['rate_treat_pct']:.2f}%", f"{exp['conversion_rate']['rate_ctrl_pct']:.2f}%",
     f"{exp['conversion_rate']['diff_pp']:+.2f} pp ({exp['conversion_rate']['lift_pct']:+.2f}%)",
     f"[{exp['conversion_rate']['ci_low_pp']:.2f}, {exp['conversion_rate']['ci_high_pp']:.2f}] pp",
     f"{exp['conversion_rate']['p_value']:.2e}", "Yes" if exp["conversion_rate"]["significant_5pct"] else "No"),
    ("Night AOV (₹ / order)", f"₹{exp['night_aov']['mean_treat']:.2f}", f"₹{exp['night_aov']['mean_ctrl']:.2f}",
     f"₹{exp['night_aov']['diff']:+.2f}",
     f"[₹{exp['night_aov']['ci_low']:.2f}, ₹{exp['night_aov']['ci_high']:.2f}]",
     f"{exp['night_aov']['p_value']:.4f}", "Yes" if exp["night_aov"]["significant_5pct"] else "No"),
    ("Night Repeat Rate (among converters)", f"{exp['repeat_rate_among_converters']['rate_treat_pct']:.2f}%", f"{exp['repeat_rate_among_converters']['rate_ctrl_pct']:.2f}%",
     f"{exp['repeat_rate_among_converters']['diff_pp']:+.2f} pp",
     f"[{exp['repeat_rate_among_converters']['ci_low_pp']:.2f}, {exp['repeat_rate_among_converters']['ci_high_pp']:.2f}] pp",
     f"{exp['repeat_rate_among_converters']['p_value']:.4f}", "Yes" if exp["repeat_rate_among_converters"]["significant_5pct"] else "No"),
    ("Night CM / Assigned User (all-in)", f"₹{exp['cm_per_user_all_in']['mean_treat']:.2f}", f"₹{exp['cm_per_user_all_in']['mean_ctrl']:.2f}",
     f"₹{exp['cm_per_user_all_in']['diff']:+.2f}",
     f"[₹{exp['cm_per_user_all_in']['ci_low']:.2f}, ₹{exp['cm_per_user_all_in']['ci_high']:.2f}]",
     f"{exp['cm_per_user_all_in']['p_value']:.2e}", "Yes" if exp["cm_per_user_all_in"]["significant_5pct"] else "No"),
    ("Day Orders / User (Cannibalization)", f"{exp['day_cannibalization']['mean_treat']:.4f}", f"{exp['day_cannibalization']['mean_ctrl']:.4f}",
     f"{exp['day_cannibalization']['diff']:+.4f}",
     f"[{exp['day_cannibalization']['ci_low']:.4f}, {exp['day_cannibalization']['ci_high']:.4f}]",
     f"{exp['day_cannibalization']['p_value']:.4f}", "Yes" if exp["day_cannibalization"]["significant_5pct"] else "No"),
    ("Pre-Launch Orders / User (Balance)", f"{exp['pre_launch_balance']['mean_treat']:.4f}", f"{exp['pre_launch_balance']['mean_ctrl']:.4f}",
     f"{exp['pre_launch_balance']['diff']:+.4f}",
     f"[{exp['pre_launch_balance']['ci_low']:.4f}, {exp['pre_launch_balance']['ci_high']:.4f}]",
     f"{exp['pre_launch_balance']['p_value']:.4f}", "Yes" if exp["pre_launch_balance"]["significant_5pct"] else "No"),
]
st.dataframe(
    pd.DataFrame(stats_rows, columns=["Metric", "Free Delivery", "Control", "Diff (Lift)", "95% CI", "p-value", "Sig. (α=0.05)"]),
    width="stretch", hide_index=True,
)

# Customer Retention & Segments
st.markdown('<div class="section-hdr">Customer Retention, City Repeat Rates & Weekly Cohort Heatmap</div>', unsafe_allow_html=True)
col3, col4 = st.columns([1.0, 1.15])

with col3:
    rep_city = pd.DataFrame(ret["night_repeat_by_city"])
    fig_rc = px.bar(
        rep_city, x="city", y="repeat_rate_pct", text="repeat_rate_pct",
        color="city", color_discrete_sequence=[COLORS["night"], COLORS["day"], COLORS["warning"], COLORS["profit"]],
        labels={"city": "City", "repeat_rate_pct": "Night Repeat Rate (%)"},
    )
    fig_rc.update_traces(texttemplate="%{text:.2f}%", textposition="outside")
    fig_rc.update_layout(showlegend=False)
    st.plotly_chart(style_plotly(fig_rc, 340, "Night Repeat Rate by City (2+ Night Orders)"), width="stretch")

    seg_df = pd.DataFrame(ret["segment_summary"])
    st.caption("Customer Segment Breakdown (Post-Launch W9–W16):")
    st.dataframe(seg_df, width="stretch", hide_index=True)

with col4:
    # Build cohort heatmap from JSON
    coh_raw = ret["cohort_pct"]
    coh_df = pd.DataFrame(coh_raw)
    coh_df = coh_df.apply(pd.to_numeric, errors="coerce")
    coh_df.index = [f"W{i} (n={ret['cohort_sizes'].get(str(i), ret['cohort_sizes'].get(i, 0)):,})" for i in coh_df.index]
    coh_df.columns = [f"+{c}w" for c in coh_df.columns]
    fig_coh = px.imshow(
        coh_df, text_auto=".1f", color_continuous_scale="Blues",
        labels=dict(x="Weeks Since First Night Order", y="Acquisition Cohort", color="% Active"),
    )
    st.plotly_chart(style_plotly(fig_coh, 410, "Weekly Night Customer Cohort Retention (%)"), width="stretch")
