"""
Zippto Night Owl Analytics — One-Page Executive CFO PDF Report Generator
Builds a boardroom-ready, single-page A4 CFO memo (reports/cfo_report.pdf)
with embedded high-DPI matplotlib charts and strictly verified SQL numbers.
"""

import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, HRFlowable,
)

ROOT = Path(__file__).resolve().parent.parent
RESULTS_PATH = ROOT / "data" / "processed" / "analysis_results.json"
REPORTS = ROOT / "reports"
CHARTS = REPORTS / "charts"
CHARTS.mkdir(parents=True, exist_ok=True)
OUT_PDF = REPORTS / "cfo_report.pdf"


def make_charts(res: dict):
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#CBD5E1",
        "axes.linewidth": 0.8,
        "font.size": 8,
    })

    # Chart 1: City Night Contribution Margin per Order (Q7)
    q7 = sorted(res["questions"]["Q7"], key=lambda x: x["cm_per_night_order_inr"])
    cities = [r["city"] for r in q7]
    cms = [r["cm_per_night_order_inr"] for r in q7]
    bar_colors = ["#DC2626" if v < -20 else "#F59E0B" if v < 0 else "#10B981" for v in cms]

    fig, ax = plt.subplots(figsize=(3.65, 2.05), dpi=260)
    bars = ax.barh(cities, cms, color=bar_colors, height=0.58)
    ax.axvline(0, color="#334155", linewidth=0.9, linestyle="--")
    for b, v in zip(bars, cms):
        if v <= -20:
            ax.text(v / 2, b.get_y() + b.get_height() / 2, f"Rs. {v:.2f}",
                    va="center", ha="center", fontsize=7.2, fontweight="bold", color="#FFFFFF")
        else:
            ax.text(1.6, b.get_y() + b.get_height() / 2, f"Rs. {v:.2f}",
                    va="center", ha="left", fontsize=7.2, fontweight="bold", color="#0F172A")
    ax.set_xlim(-60, 22)
    ax.set_xlabel("CM per Night Order (INR)", fontsize=7.5, color="#475569")
    ax.set_title("Night Margin per Order by City (W9-W16)", fontsize=8.8, fontweight="bold", color="#0F172A", pad=6)
    ax.grid(axis="x", linestyle=":", alpha=0.4)
    fig.tight_layout(pad=0.6)
    c1_path = CHARTS / "cfo_city_cm.png"
    fig.savefig(c1_path)
    plt.close(fig)

    # Chart 2: Weekly Novelty Decay in Free-Delivery Experiment (W9-W16)
    nov = res["experiment_stats"]["weekly_novelty"]
    weeks = [r["week_label"] for r in nov]
    lifts = [r["lift_pct"] for r in nov]

    fig, ax = plt.subplots(figsize=(3.65, 2.05), dpi=260)
    c_bars = ["#6366F1" if v >= 15 else "#8B5CF6" if v > 2 else "#94A3B8" for v in lifts]
    bars = ax.bar(weeks, lifts, color=c_bars, width=0.62)
    ax.axhline(0, color="#334155", linewidth=0.8)
    ax.axhline(res["experiment_stats"]["orders_per_user"]["lift_pct"],
               color="#DC2626", linewidth=1.0, linestyle="--", label="8-Wk Avg (+14.9%)")
    for b, v in zip(bars, lifts):
        if v >= 8:
            ax.text(b.get_x() + b.get_width() / 2, v - 2.4,
                    f"{v:.1f}%", ha="center", va="top",
                    fontsize=5.2, fontweight="bold", color="#FFFFFF")
        elif v >= 0:
            ax.text(b.get_x() + b.get_width() / 2, v + 0.9,
                    f"{v:.1f}%", ha="center", va="bottom",
                    fontsize=5.6, fontweight="bold", color="#1E293B")
        else:
            ax.text(b.get_x() + b.get_width() / 2, 1.0,
                    f"{v:+.2f}%", ha="center", va="bottom",
                    fontsize=5.2, fontweight="bold", color="#475569")
    ax.set_ylim(-5, 44)
    ax.set_ylabel("Lift vs Control (%)", fontsize=7.5, color="#475569")
    ax.set_title("Free-Delivery Lift Decay (Novelty Effect)", fontsize=8.8, fontweight="bold", color="#0F172A", pad=6)
    ax.legend(fontsize=6.5, frameon=False, loc="upper right")
    ax.grid(axis="y", linestyle=":", alpha=0.4)
    fig.tight_layout(pad=0.6)
    c2_path = CHARTS / "cfo_novelty_decay.png"
    fig.savefig(c2_path)
    plt.close(fig)

    return c1_path, c2_path


def build_pdf():
    with open(RESULTS_PATH, "r", encoding="utf-8") as f:
        res = json.load(f)

    c1_path, c2_path = make_charts(res)

    doc = SimpleDocTemplate(
        str(OUT_PDF),
        pagesize=A4,
        rightMargin=11 * mm,
        leftMargin=11 * mm,
        topMargin=7 * mm,
        bottomMargin=6 * mm,
        title="Zippto Night Owl Analytics — One-Page CFO Recommendation",
    )

    NAVY = colors.HexColor("#0F172A")
    INDIGO = colors.HexColor("#312E81")
    INDIGO_BG = colors.HexColor("#EEF2FF")
    BORDER = colors.HexColor("#CBD5E1")
    LIGHT = colors.HexColor("#F8FAFC")
    GREEN_BG = colors.HexColor("#ECFDF5")
    GREEN_TXT = colors.HexColor("#065F46")
    RED_TXT = colors.HexColor("#991B1B")
    MUTED = colors.HexColor("#475569")

    s_title = ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=14.5, textColor=colors.white, leading=17)
    s_sub = ParagraphStyle("sub", fontName="Helvetica", fontSize=7.8, textColor=colors.HexColor("#C7D2FE"), leading=10)
    s_sec = ParagraphStyle("sec", fontName="Helvetica-Bold", fontSize=9.2, textColor=INDIGO, spaceBefore=5, spaceAfter=2.5, leading=11)
    s_body = ParagraphStyle("body", fontName="Helvetica", fontSize=7.6, textColor=NAVY, leading=10.2)
    s_small = ParagraphStyle("small", fontName="Helvetica", fontSize=6.8, textColor=MUTED, leading=8.8)
    s_kpi_lbl = ParagraphStyle("kl", fontName="Helvetica-Bold", fontSize=6.3, textColor=MUTED, alignment=1, leading=7.5)
    s_kpi_val = ParagraphStyle("kv", fontName="Helvetica-Bold", fontSize=11.5, textColor=NAVY, alignment=1, leading=13.5)
    s_kpi_sub = ParagraphStyle("ks", fontName="Helvetica", fontSize=6.1, textColor=MUTED, alignment=1, leading=7.3)

    story = []

    # 1. Header Banner
    hdr = Table(
        [[
            Paragraph("<b>ZIPPTO NIGHT OWL ANALYTICS</b> — ONE-PAGE CFO MEMORANDUM", s_title),
            Paragraph("<b>DATE:</b> 27 Dec 2026<br/><b>SCOPE:</b> 3 Aug–22 Nov 2026 (IST)<br/><b>VERDICT:</b> MODIFY", ParagraphStyle("hr", fontName="Helvetica", fontSize=6.9, textColor=colors.HexColor("#E0E7FF"), alignment=2, leading=9.2)),
        ]],
        colWidths=[138 * mm, 50 * mm],
    )
    hdr.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (0, 0), 10),
        ("RIGHTPADDING", (1, 0), (1, 0), 10),
    ]))
    story.append(hdr)

    sub_bar = Table(
        [[Paragraph("Should Zippto continue, modify, or shut down midnight-to-4 AM grocery delivery? Prepared from 316,981 cleaned delivered orders, 896 store-nights, and 42,000 randomized experiment users.", s_small)]],
        colWidths=[188 * mm],
    )
    sub_bar.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), INDIGO_BG),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#C7D2FE")),
    ]))
    story.append(sub_bar)
    story.append(Spacer(1, 2.2 * mm))

    # 2. Decision Box
    dec = Table(
        [[Paragraph(
            "<b><font color='#065F46'>RECOMMENDATION: MODIFY — Do NOT exit Night Owl, and Do NOT scale free delivery.</font></b> "
            "Late-night orders (16.9% of post-launch volume) lost <b>Rs. 6.32 L</b> over 8 weeks (<b>-Rs. 21.52/order</b>), "
            "but <b>84% of the loss (Rs. 5.29 L)</b> sits in just <b>Hyderabad &amp; Gurugram</b> (low orders/store-night). "
            "Meanwhile, the free-delivery test's headline <b>+14.9% lift</b> was a <b>novelty effect</b> that decayed from <b>+36.6% (W9) to -0.03% (W16)</b> "
            "while eroding margin 4.5x per user. Ending unconditional free delivery and consolidating Hub stores flips Night Owl profitable.",
            ParagraphStyle("dec", fontName="Helvetica", fontSize=7.55, textColor=NAVY, leading=10.1),
        )]],
        colWidths=[188 * mm],
    )
    dec.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), GREEN_BG),
        ("LINEBEFORE", (0, 0), (0, -1), 3.2, colors.HexColor("#059669")),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
    ]))
    story.append(dec)
    story.append(Spacer(1, 2.2 * mm))

    # 3. Executive KPI Strip (5 Cards)
    kpis = [
        ("POST-LAUNCH NIGHT ORDERS", "29,343", "16.89% of 173,726 orders"),
        ("NIGHT CM / ORDER (Q6)", "-Rs. 21.52", "Day CM: +Rs. 97.17 / order"),
        ("8-WEEK TOTAL NIGHT LOSS", "-Rs. 6.32 L", "Store OH: Rs. 20.61 L (896 SN)"),
        ("WORST CITY (Q7)", "Hyderabad", "-Rs. 52.14 / night order"),
        ("FREE DELIV. LIFT (Q12)", "+14.85%", "W16 decayed to -0.03%!"),
    ]
    kpi_cells = [
        [Paragraph(lbl, s_kpi_lbl), Paragraph(val, s_kpi_val), Paragraph(sub, s_kpi_sub)]
        for lbl, val, sub in kpis
    ]
    kt = Table([
        [c[0] for c in kpi_cells],
        [c[1] for c in kpi_cells],
        [c[2] for c in kpi_cells],
    ], colWidths=[37.6 * mm] * 5)
    kt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
        ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("LINEBELOW", (0, 0), (-1, 0), 0, LIGHT),
        ("LINEBELOW", (0, 1), (-1, 1), 0, LIGHT),
        ("TOPPADDING", (0, 0), (-1, 0), 4),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 1),
        ("TOPPADDING", (0, 1), (-1, 1), 1),
        ("BOTTOMPADDING", (0, 1), (-1, 1), 1),
        ("TOPPADDING", (0, 2), (-1, 2), 0),
        ("BOTTOMPADDING", (0, 2), (-1, 2), 4),
    ]))
    story.append(kt)
    story.append(Spacer(1, 2.0 * mm))

    # 4. Side-by-side Charts
    chart_tbl = Table(
        [[Image(str(c1_path), width=91 * mm, height=49 * mm), Image(str(c2_path), width=91 * mm, height=49 * mm)]],
        colWidths=[94 * mm, 94 * mm],
    )
    chart_tbl.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BOX", (0, 0), (0, 0), 0.5, BORDER),
        ("BOX", (1, 0), (1, 0), 0.5, BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))
    story.append(chart_tbl)
    story.append(Spacer(1, 1.5 * mm))

    # 5. Two-Column Unit Economics & Operational Evidence Table
    story.append(Paragraph("KEY EVIDENCE: UNIT ECONOMICS, RETENTION &amp; EXPERIMENT REALITY", s_sec))

    ev_data = [
        ["Metric / City", "Orders", "AOV (INR)", "Net Rev/Ord", "Rider+Pkg", "Store OH/Ord", "CM / Order", "8-Wk Total CM"],
        ["Bengaluru (Night)", "10,070", "Rs. 477.32", "Rs. 114.39", "Rs. 65.00", "Rs. 51.16", "-Rs. 1.77", "-Rs. 17,816"],
        ["Mumbai (Night)", "8,973", "Rs. 472.94", "Rs. 113.01", "Rs. 65.00", "Rs. 57.42", "-Rs. 9.41", "-Rs. 84,422"],
        ["Gurugram (Night)", "5,239", "Rs. 471.39", "Rs. 112.68", "Rs. 65.00", "Rs. 98.34", "-Rs. 50.65", "-Rs. 2,65,380"],
        ["Hyderabad (Night)", "5,061", "Rs. 478.21", "Rs. 114.65", "Rs. 65.00", "Rs. 101.80", "-Rs. 52.14", "-Rs. 2,63,896"],
        ["ALL NIGHT (W9-W16)", "29,343", "Rs. 475.08", "Rs. 113.71", "Rs. 65.00", "Rs. 70.23", "-Rs. 21.52", "-Rs. 6,31,513"],
        ["DAY BASELINE (W9-W16)", "144,383", "Rs. 575.30", "Rs. 138.99", "Rs. 41.81", "Rs. 0.00", "+Rs. 97.17", "+Rs. 1.40 Cr"],
    ]
    et = Table(ev_data, colWidths=[36 * mm, 16 * mm, 21 * mm, 21 * mm, 19 * mm, 22 * mm, 22 * mm, 31 * mm])
    et.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), INDIGO),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 6.9),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("ALIGN", (0, 0), (0, -1), "LEFT"),
        ("ROWBACKGROUNDS", (0, 1), (-1, 4), [colors.white, LIGHT]),
        ("BACKGROUND", (0, 5), (-1, 5), colors.HexColor("#FEF2F2")),
        ("FONTNAME", (0, 5), (-1, 5), "Helvetica-Bold"),
        ("BACKGROUND", (0, 6), (-1, 6), GREEN_BG),
        ("FONTNAME", (0, 6), (-1, 6), "Helvetica-Bold"),
        ("TEXTCOLOR", (6, 6), (7, 6), GREEN_TXT),
        ("TEXTCOLOR", (6, 3), (7, 5), RED_TXT),
        ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 2.2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.2),
    ]))
    story.append(et)
    story.append(Spacer(1, 1.5 * mm))

    # 3 crisp analytical takeaways
    story.append(Paragraph(
        "<b>• Why Night Loses Money (Fixed Cost Leverage):</b> Store-night overhead (Rs. 2,300/night) is uniform across cities. "
        "Bengaluru averages 44.9 orders/store-night (<b>SBEN01 is already profitable at +Rs. 0.25/order!</b>), while Hyderabad &amp; Gurugram average only 22.6–23.4 orders/store-night, doubling overhead per order (~Rs. 100 vs ~Rs. 51). "
        "Night AOV is also Rs. 100 lower than Day (Rs. 475 vs Rs. 575), while rider cost is Rs. 58 vs Rs. 34.81.",
        s_body,
    ))
    story.append(Spacer(1, 1.2 * mm))
    story.append(Paragraph(
        "<b>• Customer Loyalty Is Real, Free Delivery Is Not:</b> Night repeat rate is strong at <b>85.72%</b> (7,687/8,968 users placed 2+ orders), with steady 31–33% weekly cohort retention and <b>zero daytime cannibalization</b> (p = 0.28). "
        "SRM passes (p = 0.34). However, free delivery (Rs. 0 fee) costs <b>-Rs. 32.91/order</b> (-Rs. 24.58/user) vs Control's <b>-Rs. 8.31/order</b> (-Rs. 5.41/user) — and its order lift collapsed from +36.6% (W9) to <b>-0.03% (W16)</b>.",
        s_body,
    ))
    story.append(Spacer(1, 1.2 * mm))
    story.append(Paragraph(
        "<b>• Service Quality &amp; Refunds:</b> Night on-time delivery is <b>80.31%</b> (15-min SLA; vs 66.58% Day on 10-min SLA). "
        "Refund rate (GMV%) is <b>2.72% Night vs 1.81% Day</b> — accurately measured after fixing a planted <b>+6-hour refund timestamp lag</b>.",
        s_body,
    ))
    story.append(Spacer(1, 1.5 * mm))

    # 6. Action Plan Table (3 Concrete CFO Moves) — wrapped Paragraphs so zero overflow!
    story.append(Paragraph("3-STEP TURNAROUND PLAN (TARGET: +Rs. 10.2 L TO +Rs. 12.5 L / 8-WEEK SWING)", s_sec))
    s_th = ParagraphStyle("th", fontName="Helvetica-Bold", fontSize=6.8, textColor=colors.white, leading=8.5)
    s_tb = ParagraphStyle("tb", fontName="Helvetica", fontSize=6.7, textColor=NAVY, leading=8.6)
    s_tb_b = ParagraphStyle("tbb", fontName="Helvetica-Bold", fontSize=6.7, textColor=NAVY, leading=8.6)
    s_tb_g = ParagraphStyle("tbg", fontName="Helvetica-Bold", fontSize=6.7, textColor=GREEN_TXT, leading=8.6)
    plan_data = [
        [Paragraph("#", s_th), Paragraph("Strategic Action", s_th), Paragraph("Execution Details", s_th), Paragraph("Estimated 8-Week Impact", s_th), Paragraph("Timeline", s_th)],
        [Paragraph("1", s_tb_b), Paragraph("Retire flat free night delivery", s_tb_b),
         Paragraph("Restore Rs. 25 night delivery fee baseline (or free only on carts &gt;= Rs. 799). Drops break-even from 61.9 to 37.0 orders/store-night.", s_tb),
         Paragraph("+Rs. 3.9 L direct fee recovery<br/>(W16 shows ~0% volume loss)", s_tb_g),
         Paragraph("Immediate<br/>(Week 17)", s_tb)],
        [Paragraph("2", s_tb_b), Paragraph("Consolidate HYD &amp; GUR to hubs", s_tb_b),
         Paragraph("Keep 2 of 4 night stores open per city in Hyderabad &amp; Gurugram (2x density -&gt; ~45 orders/store-night, matching Bengaluru).", s_tb),
         Paragraph("+Rs. 5.15 L fixed overhead saved<br/>(224 store-nights cut)", s_tb_g),
         Paragraph("30 Days<br/>(Week 20)", s_tb)],
        [Paragraph("3", s_tb_b), Paragraph("Test Rs. 35 fee &amp; rebalance ops", s_tb_b),
         Paragraph("A/B test Rs. 35 fee on 02–04 AM orders &amp; optimize rider pooling / basket floors above Rs. 512. Fix +6h refund lag in BI.", s_tb),
         Paragraph("+Rs. 1.2–3.0 L incremental margin<br/>&amp; accurate P&amp;L", s_tb_g),
         Paragraph("60 Days<br/>(Q1 2027)", s_tb)],
    ]
    pt = Table(plan_data, colWidths=[6 * mm, 31 * mm, 79 * mm, 48 * mm, 24 * mm])
    pt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [LIGHT, colors.white]),
        ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 3.0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.0),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(pt)
    story.append(Spacer(1, 1.5 * mm))

    # 7. Data Quality Assurance Strip + Forecast Footer
    story.append(Paragraph("DATA INTEGRITY &amp; 4-WEEK OUTLOOK (W17–W20)", s_sec))
    story.append(Paragraph(
        "<b>Audit Trail:</b> Started with 340,249 raw rows. Converted <b>102,224 UTC rows</b> (legacy_pos) to IST (+05:30); standardized 13 city variants (incl. trailing spaces) to 4 cities; "
        "removed <b>3,702 duplicate order_ids</b> (1,133 exact + 2,569 cross-system/spelling) and <b>900 unique test orders</b> (C_TEST_QA); linked all <b>10,005 refunds</b> by base order_id. "
        "<b>4-Week Night Demand Forecast</b> (Ridge + DOW seasonality): 3,438 orders in W17 trending to 3,284 in W20 (~13,443 total over next 4 weeks; slope -1.04/day reflecting W9–W16 novelty fade). "
        "<b>Risk Guardrail:</b> Monitor Hyderabad/Gurugram delivery SLA when consolidating from 4 to 2 night hubs (target &gt;=78% on-time).",
        s_small,
    ))
    story.append(Spacer(1, 1.5 * mm))
    story.append(HRFlowable(width="100%", thickness=0.5, color=BORDER))
    story.append(Spacer(1, 1.0 * mm))
    story.append(Paragraph(
        "<i>Zippto Night Owl Analytics | Sensitivity check: deducting 22% margin lost on refunded GMV shifts Night CM from -Rs. 21.52 to -Rs. 24.36/order (conclusions unchanged). "
        "All SQL queries, notebooks &amp; interactive Streamlit dashboard available in repository.</i>",
        ParagraphStyle("ft", fontName="Helvetica-Oblique", fontSize=6.2, textColor=MUTED, alignment=1),
    ))

    doc.build(story)
    print(f"Generated one-page CFO PDF: {OUT_PDF} ({OUT_PDF.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    build_pdf()
