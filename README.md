<<<<<<< HEAD
# 🦉 Zippto Night Owl Analytics

**Are late-night (00:00–04:00 IST) grocery orders making or losing money?**

An end-to-end **Business Data Analytics + Unit Economics + A/B Experimentation + Interactive Dashboard** project analyzing 16 weeks (3 Aug – 22 Nov 2026) of Zippto quick-commerce order data (~340K raw rows, 316,981 cleaned delivered orders, 42,000 randomized experiment users, 896 operating store-nights).

---

## 🎯 Executive Verdict: **MODIFY** (Do Not Exit & Do Not Scale Free Delivery)

- **Headline Economics:** Night orders (16.89% of post-launch volume) lost **₹6.32 L** across Weeks 9–16 (**−₹21.52/order** vs **+₹97.17/order** Day).
- **84% of losses sit in 2 cities:** **Hyderabad (−₹52.14/order)** and **Gurugram (−₹50.65/order)** suffer low store utilization (~23 orders/store-night vs ~45 in Bengaluru). **Bengaluru is near break-even (−₹1.77/order)** and store **SBEN01 is already profitable (+₹0.25/order)**!
- **Smoking-Gun Experiment Finding (Novelty Decay!):** Free delivery appears to lift night orders/user by **+14.85%** (`p = 1.66e-10`) on an 8-week average — **but weekly breakdown reveals a classic novelty effect**: lift plunged from **+36.57% in W9 to −0.03% in W16**, while costing **4.5× more negative margin per assigned user** (−₹24.58 vs −₹5.41).
- **Action Plan (+₹10.2 L to +₹12.5 L / 8-week swing):**
  1. **Retire flat free night delivery** → restore ₹25 fee (free only ≥ ₹799). Drops break-even from 61.9 to 37.0 orders/store-night.
  2. **Consolidate Hyderabad & Gurugram** from 4 to 2 night hub stores each → saves ₹5.15 L in fixed overhead per 8 weeks.
  3. **Test ₹35 late-night fee (02–04 AM)** and fix the `+6 hour` refund timestamp lag in BI reporting.

---

## 📊 Official 12 Business Questions — Quick Reference

Full verified answers + SQL queries: [`reports/answers_table.md`](reports/answers_table.md) & [`sql/business_questions.sql`](sql/business_questions.sql).

| # | Question | Verified Answer |
|---|---|---|
| Q1 | Cleaned delivered orders (all 16 weeks) | **316,981** |
| Q2 | Net GMV by city since launch (ranked) | #1 Bengaluru: ₹3.21 Cr · #2 Mumbai: ₹2.92 Cr · #3 Gurugram: ₹1.70 Cr · #4 Hyderabad: ₹1.68 Cr |
| Q3 | Night share of orders since launch | **16.89%** (29,343 / 173,726) |
| Q4 | Average Order Value (GMV) since launch | Night: **₹475.08** · Day: **₹575.30** |
| Q5 | On-time delivery % since launch | Night: **80.31%** · Day: **66.58%** |
| Q6 | Contribution margin / order since launch | Night: **−₹21.52** *(excl. refund adj.)* · Day: **+₹97.17** |
| Q7 | City with most negative night CM / order | **Hyderabad (−₹52.14 / order)** |
| Q8 | Night repeat rate (2+ / 1+ night orders) | **85.72%** (7,687 / 8,968 customers) |
| Q9 | Refund rate (refunded GMV % of GMV) | Night: **2.72%** · Day: **1.81%** |
| Q10 | Duplicate order rows removed | **3,702** (1,133 exact + 2,569 cross-system/spelling) |
| Q11 | Raw rows stamped in UTC | **102,224** (`legacy_pos`, trailing `'Z'`) |
| Q12 | Experiment lift (night orders / assigned user) | Free: **0.7467** vs Ctrl: **0.6501** (**+14.85%**, `p = 1.66e-10`; W16 = **−0.03%**) |

---

## 🧹 6 Planted Data Quality Traps Resolved

See full audit trail in [`reports/data_quality_report.md`](reports/data_quality_report.md):
1. **Cross-system & spelling duplicates (Q10):** Naive deduplication removes only 1,133 rows; deduplicating on `order_id` removes all **3,702**.
2. **Mixed UTC & IST timestamps (Q11):** **102,224** `legacy_pos` rows converted from UTC → IST (+05:30).
3. **13 city spelling variants (incl. trailing spaces):** `'bengaluru '`, `'hyderabad '`, `'BLR'`, `'Bangalore'`, `'Bombay'`, `'Gurgaon'`, `'Hyd'` → 4 canonical cities (0 store mismatches).
4. **QA / Test contamination:** **917** raw rows (900 unique `order_id`s, `customer_id = 'C_TEST_QA'`) removed.
5. **Refund timestamp offset (+6.00 hours!):** Every `-R` refund row is stamped exactly 6 hours after its parent order; joined by `base_order_id` to eliminate 4,303 misattributed day/night refunds.
6. **Complete store-nights overhead:** All **896** operating store-nights (16 night-enabled stores × 56 nights = ₹20,60,800) are preserved and allocated properly.

---

## 🗂️ Repository Structure

```
zippto-night-owl-analytics/
├── data/
│   ├── raw/                        # Original v1.1 CSVs, cost_sheet.json, questions.md
│   └── processed/                  # Cleaned CSVs, zippto.db (SQLite), analysis_results.json
├── src/
│   ├── audit_data.py               # Initial schema & trap audit
│   ├── audit_deep.py               # Edge-case duplicate, UTC & +6h refund proof
│   ├── clean_data.py               # Reproducible cleaning pipeline -> CSVs + SQLite DB
│   ├── run_analysis.py             # SQL 12-Q runner, stats, cohorts, break-even, forecast
│   └── generate_cfo_report.py      # High-DPI charts + one-page CFO PDF generator
├── sql/
│   ├── data_quality.sql            # 11 SQL DQ checks (Q10, Q11, orphans, +6h lag)
│   ├── business_questions.sql      # All 12 official business questions (SQLite)
│   └── profitability.sql           # Hourly, store-level, city×hour & weekend margin SQL
├── dashboard/
│   ├── app.py                      # Page 1: Executive Overview
│   ├── utils.py                    # Shared SQLite loader, theme CSS, Plotly helpers
│   └── pages/
│       ├── 2_Night_vs_Day.py       # Page 2: Demand, SLA, Refunds & DOW Heatmap
│       ├── 3_Profitability.py      # Page 3: Waterfall, Stores & Break-Even Simulator
│       ├── 4_Customer_and_Experiment.py # Page 4: Retention, SRM, CIs & Novelty Effect
│       └── 5_AI_Insights.py        # Page 5: Ask-the-Data SQL Bot & 4-Wk ML Forecast
├── reports/
│   ├── cfo_report.pdf              # One-page executive CFO memorandum
│   ├── answers_table.md            # Verified 12-question answer table
│   ├── data_quality_report.md      # Full cleaning funnel & trap audit
│   └── charts/                     # Embedded high-DPI CFO figures
├── requirements.txt
└── README.md
```

---

## 🚀 How to Run Locally

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Unzip raw orders dataset (stored compressed for GitHub size limits)
#    PowerShell: Expand-Archive data/raw/orders.csv.zip -DestinationPath data/raw/
#    macOS/Linux: unzip data/raw/orders.csv.zip -d data/raw/

# 3. Rebuild cleaned datasets & SQLite DB (~14 seconds)
python src/clean_data.py

# 4. Execute all 12 SQL questions, statistical tests & forecast
python src/run_analysis.py

# 5. Regenerate one-page CFO PDF report
python src/generate_cfo_report.py

# 6. Launch the 5-page dark-mode interactive Streamlit dashboard
streamlit run dashboard/app.py
```

---

## 🧮 Tech Stack
Python · Pandas · NumPy · SQLite (SQL) · SciPy · Scikit-learn · Plotly · Matplotlib · ReportLab · Streamlit
=======
# zippto-night-owl-analytics
End-to-end quick-commerce unit economics, A/B experimentation &amp; AI insights dashboard answering: are midnight-to-4 AM grocery orders making or losing money? Built with Python, SQLite, SciPy, Scikit-learn, Plotly &amp; Streamlit.
>>>>>>> 492b5c53f09dac3ce742a45dc80a7a364bfce07e
