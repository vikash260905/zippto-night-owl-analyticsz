"""
Zippto Night Owl Analytics — Master SQL + Statistical Analysis Runner
Executes all 12 official SQL queries against data/processed/zippto.db,
runs statistical hypothesis tests, novelty effect checks, retention cohorts,
break-even modeling, and a 4-week demand forecast.
Outputs:
  - data/processed/analysis_results.json
  - reports/answers_table.md
  - reports/data_quality_report.md
"""

import json
import sqlite3
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import Ridge

ROOT = Path(__file__).resolve().parent.parent
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
REPORTS.mkdir(parents=True, exist_ok=True)
DB_PATH = PROCESSED / "zippto.db"


def query(conn, sql, label=""):
    import time
    t0 = time.time()
    df = pd.read_sql_query(sql, conn)
    if label:
        print(f"  [SQL] {label}: {len(df)} rows in {time.time() - t0:.2f}s", flush=True)
    return df


def df_to_md(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    header = "| " + " | ".join(str(c) for c in cols) + " |"
    sep = "| " + " | ".join("---" for _ in cols) + " |"
    rows = []
    for _, r in df.iterrows():
        vals = []
        for c in cols:
            v = r[c]
            if isinstance(v, float):
                vals.append(f"{v:,.2f}")
            elif isinstance(v, (int, np.integer)):
                vals.append(f"{int(v):,}")
            else:
                vals.append(str(v))
        rows.append("| " + " | ".join(vals) + " |")
    return "\n".join([header, sep] + rows)


def welch_ci(a, b, alpha=0.05):
    """Welch two-sample t-test and 95% CI for (mean(a) - mean(b))."""
    n1, n2 = len(a), len(b)
    m1, m2 = np.mean(a), np.mean(b)
    v1, v2 = np.var(a, ddof=1), np.var(b, ddof=1)
    diff = m1 - m2
    se = np.sqrt(v1 / n1 + v2 / n2)
    df = (v1 / n1 + v2 / n2) ** 2 / (((v1 / n1) ** 2) / (n1 - 1) + ((v2 / n2) ** 2) / (n2 - 1))
    t_stat = diff / se
    p_val = 2 * stats.t.sf(np.abs(t_stat), df)
    t_crit = stats.t.ppf(1 - alpha / 2, df)
    return {
        "mean_treat": float(m1),
        "mean_ctrl": float(m2),
        "diff": float(diff),
        "lift_pct": float(100.0 * diff / m2) if m2 != 0 else None,
        "se": float(se),
        "ci_low": float(diff - t_crit * se),
        "ci_high": float(diff + t_crit * se),
        "t_stat": float(t_stat),
        "p_value": float(p_val),
        "significant_5pct": bool(p_val < 0.05),
    }


def prop_z_test(k1, n1, k2, n2, alpha=0.05):
    """Two-proportion z-test and Wald 95% CI for (p1 - p2)."""
    p1, p2 = k1 / n1, k2 / n2
    diff = p1 - p2
    p_pool = (k1 + k2) / (n1 + n2)
    se_pool = np.sqrt(p_pool * (1 - p_pool) * (1 / n1 + 1 / n2))
    z_stat = diff / se_pool
    p_val = 2 * stats.norm.sf(np.abs(z_stat))
    se_wald = np.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
    z_crit = stats.norm.ppf(1 - alpha / 2)
    return {
        "rate_treat_pct": float(100 * p1),
        "rate_ctrl_pct": float(100 * p2),
        "diff_pp": float(100 * diff),
        "lift_pct": float(100 * diff / p2) if p2 > 0 else None,
        "ci_low_pp": float(100 * (diff - z_crit * se_wald)),
        "ci_high_pp": float(100 * (diff + z_crit * se_wald)),
        "z_stat": float(z_stat),
        "p_value": float(p_val),
        "significant_5pct": bool(p_val < 0.05),
    }


def main():
    print("=" * 80)
    print("ZIPPTO NIGHT OWL — MASTER ANALYSIS & STATISTICAL SUITE")
    print("=" * 80)

    conn = sqlite3.connect(DB_PATH)
    # Ensure optimal indexes for fast joins
    for idx in [
        "CREATE INDEX IF NOT EXISTS idx_cust_id ON customers(customer_id)",
        "CREATE INDEX IF NOT EXISTS idx_deliv_sl_n_cust ON orders_delivered(since_launch, is_night, customer_id)",
        "CREATE INDEX IF NOT EXISTS idx_raw_oid ON raw_orders(order_id)",
        "CREATE INDEX IF NOT EXISTS idx_raw_src ON raw_orders(source_system)",
    ]:
        conn.execute(idx)
    conn.commit()
    with open(PROCESSED / "dq_summary.json", "r", encoding="utf-8") as f:
        dq = json.load(f)

    # ------------------------------------------------------------------
    # PART 1: EXECUTE ALL 12 OFFICIAL QUESTIONS VIA SQL
    # ------------------------------------------------------------------
    q1 = query(conn, "SELECT COUNT(*) AS cleaned_delivered_orders FROM orders_delivered;")
    q2 = query(conn, """
        SELECT
            RANK() OVER (ORDER BY SUM(gmv - refund_amount) DESC) AS city_rank,
            city,
            COUNT(*) AS delivered_orders,
            ROUND(SUM(gmv), 2) AS gross_gmv_inr,
            ROUND(SUM(refund_amount), 2) AS refunded_gmv_inr,
            ROUND(SUM(gmv - refund_amount), 2) AS net_gmv_inr
        FROM orders_delivered
        WHERE since_launch = 1
        GROUP BY city
        ORDER BY net_gmv_inr DESC;
    """)
    q3 = query(conn, """
        SELECT
            COUNT(*) AS total_orders_since_launch,
            SUM(CASE WHEN is_night = 1 THEN 1 ELSE 0 END) AS night_orders,
            SUM(CASE WHEN is_night = 0 THEN 1 ELSE 0 END) AS day_orders,
            ROUND(100.0 * SUM(CASE WHEN is_night = 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_order_share_pct
        FROM orders_delivered
        WHERE since_launch = 1;
    """)
    q4 = query(conn, """
        SELECT
            CASE WHEN is_night = 1 THEN 'Night (00-04 IST)' ELSE 'Day (04-24 IST)' END AS segment,
            COUNT(*) AS orders,
            ROUND(AVG(gmv), 2) AS aov_gmv_inr,
            ROUND(AVG(gmv - discount), 2) AS avg_gmv_after_discount_inr
        FROM orders_delivered
        WHERE since_launch = 1
        GROUP BY is_night
        ORDER BY is_night DESC;
    """)
    q5 = query(conn, """
        SELECT
            CASE WHEN is_night = 1 THEN 'Night (00-04 IST)' ELSE 'Day (04-24 IST)' END AS segment,
            COUNT(*) AS orders,
            SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) AS on_time_orders,
            ROUND(100.0 * SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) / COUNT(*), 2) AS on_time_pct,
            ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min,
            ROUND(AVG(promised_minutes), 2) AS avg_promised_min
        FROM orders_delivered
        WHERE since_launch = 1
        GROUP BY is_night
        ORDER BY is_night DESC;
    """)
    q6 = query(conn, """
        WITH store_night_totals AS (
            SELECT SUM(night_store_cost) AS total_night_store_cost FROM store_nights
        ),
        segment_econ AS (
            SELECT
                is_night,
                COUNT(*) AS orders,
                SUM(0.22 * (gmv - discount) + delivery_fee) AS net_revenue,
                SUM(rider_cost) AS total_rider_cost,
                SUM(packaging_cost) AS total_packaging_cost,
                SUM(0.22 * refund_amount) AS refund_margin_loss
            FROM orders_delivered
            WHERE since_launch = 1
            GROUP BY is_night
        )
        SELECT
            CASE WHEN e.is_night = 1 THEN 'Night (00-04 IST)' ELSE 'Day (04-24 IST)' END AS segment,
            e.orders,
            ROUND(e.net_revenue / e.orders, 2) AS net_rev_per_order,
            ROUND(e.total_rider_cost / e.orders, 2) AS rider_cost_per_order,
            ROUND(e.total_packaging_cost / e.orders, 2) AS packaging_cost_per_order,
            ROUND((CASE WHEN e.is_night = 1 THEN s.total_night_store_cost ELSE 0 END) / e.orders, 2) AS store_cost_per_order,
            ROUND((e.net_revenue - e.total_rider_cost - e.total_packaging_cost
                   - (CASE WHEN e.is_night = 1 THEN s.total_night_store_cost ELSE 0 END)) / e.orders, 2) AS cm_per_order_inr,
            ROUND(e.net_revenue - e.total_rider_cost - e.total_packaging_cost
                  - (CASE WHEN e.is_night = 1 THEN s.total_night_store_cost ELSE 0 END), 2) AS total_cm_inr,
            ROUND((e.net_revenue - e.refund_margin_loss - e.total_rider_cost - e.total_packaging_cost
                   - (CASE WHEN e.is_night = 1 THEN s.total_night_store_cost ELSE 0 END)) / e.orders, 2) AS cm_per_order_ex_refund_inr
        FROM segment_econ e
        CROSS JOIN store_night_totals s
        ORDER BY e.is_night DESC;
    """)
    q7 = query(conn, """
        WITH city_store_cost AS (
            SELECT city, SUM(night_store_cost) AS total_store_cost FROM store_nights GROUP BY city
        ),
        city_night_orders AS (
            SELECT
                city,
                COUNT(*) AS night_orders,
                SUM(0.22 * (gmv - discount) + delivery_fee) AS net_revenue,
                SUM(rider_cost) AS total_rider_cost,
                SUM(packaging_cost) AS total_packaging_cost,
                SUM(0.22 * refund_amount) AS refund_margin_loss,
                AVG(gmv) AS aov
            FROM orders_delivered
            WHERE since_launch = 1 AND is_night = 1
            GROUP BY city
        )
        SELECT
            c.city,
            c.night_orders,
            ROUND(c.aov, 2) AS aov_inr,
            ROUND(c.net_revenue / c.night_orders, 2) AS net_rev_per_order,
            ROUND(c.total_rider_cost / c.night_orders, 2) AS rider_cost_per_order,
            ROUND(c.total_packaging_cost / c.night_orders, 2) AS packaging_per_order,
            ROUND(s.total_store_cost / c.night_orders, 2) AS store_cost_per_order,
            ROUND((c.net_revenue - c.total_rider_cost - c.total_packaging_cost - s.total_store_cost) / c.night_orders, 2) AS cm_per_night_order_inr,
            ROUND(c.net_revenue - c.total_rider_cost - c.total_packaging_cost - s.total_store_cost, 2) AS total_night_cm_inr,
            ROUND((c.net_revenue - c.refund_margin_loss - c.total_rider_cost - c.total_packaging_cost - s.total_store_cost) / c.night_orders, 2) AS cm_per_night_order_ex_refund_inr
        FROM city_night_orders c
        JOIN city_store_cost s ON c.city = s.city
        ORDER BY cm_per_night_order_inr ASC;
    """)
    q8 = query(conn, """
        WITH cust_night AS (
            SELECT customer_id, COUNT(*) AS night_orders
            FROM orders_delivered
            WHERE since_launch = 1 AND is_night = 1
            GROUP BY customer_id
        )
        SELECT
            COUNT(*) AS customers_with_1plus_night_orders,
            SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS customers_with_2plus_night_orders,
            ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_repeat_rate_pct
        FROM cust_night;
    """)
    q9 = query(conn, """
        SELECT
            CASE WHEN is_night = 1 THEN 'Night (00-04 IST)' ELSE 'Day (04-24 IST)' END AS segment,
            COUNT(*) AS orders,
            SUM(CASE WHEN is_refunded = 1 THEN 1 ELSE 0 END) AS refunded_orders,
            ROUND(SUM(gmv), 2) AS gross_gmv_inr,
            ROUND(SUM(refund_amount), 2) AS refunded_gmv_inr,
            ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 2) AS refund_rate_gmv_pct,
            ROUND(100.0 * SUM(CASE WHEN is_refunded = 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS refund_rate_orders_pct
        FROM orders_delivered
        WHERE since_launch = 1
        GROUP BY is_night
        ORDER BY is_night DESC;
    """)
    q10 = query(conn, """
        SELECT
            COUNT(*) AS raw_rows,
            COUNT(DISTINCT order_id) AS unique_order_ids,
            COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed
        FROM raw_orders;
    """)
    q11 = query(conn, """
        SELECT COUNT(*) AS raw_utc_rows
        FROM raw_orders
        WHERE source_system = 'legacy_pos' AND created_at LIKE '%Z';
    """)
    q12 = query(conn, """
        WITH night_per_cust AS (
            SELECT
                customer_id,
                COUNT(*) AS night_orders,
                SUM(gmv) AS night_gmv,
                SUM(contribution_margin) AS night_cm
            FROM orders_delivered
            WHERE since_launch = 1 AND is_night = 1
            GROUP BY customer_id
        ),
        user_night AS (
            SELECT
                e.experiment_group,
                e.customer_id,
                COALESCE(d.night_orders, 0) AS night_orders,
                COALESCE(d.night_gmv, 0) AS night_gmv,
                COALESCE(d.night_cm, 0) AS night_cm
            FROM experiment_assignment e
            LEFT JOIN night_per_cust d ON e.customer_id = d.customer_id
        ),
        group_stats AS (
            SELECT
                experiment_group,
                COUNT(*) AS assigned_users,
                SUM(night_orders) AS total_night_orders,
                SUM(CASE WHEN night_orders >= 1 THEN 1 ELSE 0 END) AS converting_users,
                ROUND(100.0 * SUM(CASE WHEN night_orders >= 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS conversion_rate_pct,
                1.0 * SUM(night_orders) / COUNT(*) AS orders_per_user,
                ROUND(SUM(night_gmv) / NULLIF(SUM(night_orders), 0), 2) AS night_aov_inr,
                ROUND(SUM(night_cm) / NULLIF(SUM(night_orders), 0), 2) AS night_cm_per_order_inr,
                ROUND(SUM(night_cm) / COUNT(*), 2) AS night_cm_per_user_inr
            FROM user_night
            GROUP BY experiment_group
        )
        SELECT
            g.*,
            ROUND(100.0 * (g.orders_per_user - c.orders_per_user) / c.orders_per_user, 2) AS lift_vs_control_pct
        FROM group_stats g
        CROSS JOIN (SELECT orders_per_user FROM group_stats WHERE experiment_group = 'control') c
        ORDER BY g.experiment_group DESC;
    """, "Q12")

    print("\n--- OFFICIAL 12 QUESTIONS RESULTS ---")
    for label, df in [("Q1", q1), ("Q2", q2), ("Q3", q3), ("Q4", q4), ("Q5", q5), ("Q6", q6),
                      ("Q7", q7), ("Q8", q8), ("Q9", q9), ("Q10", q10), ("Q11", q11), ("Q12", q12)]:
        print(f"\n[{label}]")
        print(df.to_string(index=False))

    # ------------------------------------------------------------------
    # PART 2: EXPERIMENT STATISTICAL TESTING & NOVELTY EFFECTS
    # ------------------------------------------------------------------
    print("\n" + "=" * 80)
    print("EXPERIMENT STATISTICAL TESTS & NOVELTY EFFECT")
    print("=" * 80)

    user_exp = query(conn, """
        WITH ord_agg AS (
            SELECT
                customer_id,
                SUM(CASE WHEN since_launch = 1 AND is_night = 1 THEN 1 ELSE 0 END) AS night_orders_sl,
                SUM(CASE WHEN since_launch = 1 AND is_night = 0 THEN 1 ELSE 0 END) AS day_orders_sl,
                SUM(CASE WHEN since_launch = 0 THEN 1 ELSE 0 END) AS pre_launch_orders,
                SUM(CASE WHEN since_launch = 1 AND is_night = 1 THEN gmv ELSE 0 END) AS night_gmv_sl,
                SUM(CASE WHEN since_launch = 1 AND is_night = 1 THEN contribution_margin ELSE 0 END) AS night_cm_sl,
                SUM(CASE WHEN since_launch = 1 AND is_night = 1 THEN net_revenue - rider_cost - packaging_cost ELSE 0 END) AS night_cm_var_sl
            FROM orders_delivered
            GROUP BY customer_id
        )
        SELECT
            e.customer_id,
            e.experiment_group,
            c.city,
            COALESCE(d.night_orders_sl, 0) AS night_orders_sl,
            COALESCE(d.day_orders_sl, 0) AS day_orders_sl,
            COALESCE(d.pre_launch_orders, 0) AS pre_launch_orders,
            COALESCE(d.night_gmv_sl, 0) AS night_gmv_sl,
            COALESCE(d.night_cm_sl, 0) AS night_cm_sl,
            COALESCE(d.night_cm_var_sl, 0) AS night_cm_var_sl
        FROM experiment_assignment e
        JOIN customers c ON e.customer_id = c.customer_id
        LEFT JOIN ord_agg d ON e.customer_id = d.customer_id;
    """, "user_exp")

    t_df = user_exp[user_exp["experiment_group"] == "free_delivery"]
    c_df = user_exp[user_exp["experiment_group"] == "control"]

    # SRM test (expected 50/50 split)
    srm_stat, srm_p = stats.chisquare([len(t_df), len(c_df)], [len(user_exp) / 2, len(user_exp) / 2])
    srm = {"n_treat": int(len(t_df)), "n_ctrl": int(len(c_df)), "chi2": float(srm_stat), "p_value": float(srm_p), "srm_ok": bool(srm_p >= 0.05)}

    # Key tests
    test_orders_per_user = welch_ci(t_df["night_orders_sl"].values, c_df["night_orders_sl"].values)
    test_conversion = prop_z_test(
        int((t_df["night_orders_sl"] >= 1).sum()), len(t_df),
        int((c_df["night_orders_sl"] >= 1).sum()), len(c_df),
    )
    test_day_cannibalization = welch_ci(t_df["day_orders_sl"].values, c_df["day_orders_sl"].values)
    test_pre_balance = welch_ci(t_df["pre_launch_orders"].values, c_df["pre_launch_orders"].values)
    test_cm_per_user = welch_ci(t_df["night_cm_sl"].values, c_df["night_cm_sl"].values)
    test_cm_var_per_user = welch_ci(t_df["night_cm_var_sl"].values, c_df["night_cm_var_sl"].values)

    # Order-level AOV & CM test (night orders since launch)
    night_orders = query(conn, """
        SELECT experiment_group, week_num, city, hour_ist, gmv, discount, delivery_fee,
               net_revenue, rider_cost, packaging_cost, allocated_night_store_cost, contribution_margin,
               is_refunded, refund_amount, is_on_time
        FROM orders_delivered
        WHERE since_launch = 1 AND is_night = 1;
    """)
    nt_o = night_orders[night_orders["experiment_group"] == "free_delivery"]
    nc_o = night_orders[night_orders["experiment_group"] == "control"]
    test_aov = welch_ci(nt_o["gmv"].values, nc_o["gmv"].values)
    test_cm_order = welch_ci(nt_o["contribution_margin"].values, nc_o["contribution_margin"].values)

    # Repeat rate by experiment group
    t_conv = t_df[t_df["night_orders_sl"] >= 1]
    c_conv = c_df[c_df["night_orders_sl"] >= 1]
    test_repeat_exp = prop_z_test(
        int((t_conv["night_orders_sl"] >= 2).sum()), len(t_conv),
        int((c_conv["night_orders_sl"] >= 2).sum()), len(c_conv),
    )

    # Weekly novelty effect (Weeks 9-16)
    weekly_exp = query(conn, """
        SELECT
            week_num,
            experiment_group,
            COUNT(*) AS night_orders,
            COUNT(DISTINCT customer_id) AS unique_customers,
            ROUND(AVG(gmv), 2) AS aov_inr,
            ROUND(AVG(contribution_margin), 2) AS cm_per_order,
            ROUND(SUM(contribution_margin), 2) AS total_cm
        FROM orders_delivered
        WHERE since_launch = 1 AND is_night = 1
        GROUP BY week_num, experiment_group
        ORDER BY week_num, experiment_group;
    """)
    weekly_pivot = weekly_exp.pivot(index="week_num", columns="experiment_group", values=["night_orders", "unique_customers", "aov_inr", "cm_per_order"])
    novelty_rows = []
    n_t, n_c = len(t_df), len(c_df)
    for w in range(9, 17):
        ot = int(weekly_pivot.loc[w, ("night_orders", "free_delivery")])
        oc = int(weekly_pivot.loc[w, ("night_orders", "control")])
        ut = int(weekly_pivot.loc[w, ("unique_customers", "free_delivery")])
        uc = int(weekly_pivot.loc[w, ("unique_customers", "control")])
        opu_t, opu_c = ot / n_t, oc / n_c
        lift = 100.0 * (opu_t - opu_c) / opu_c
        novelty_rows.append({
            "week_num": w,
            "week_label": f"W{w}",
            "orders_treat": ot,
            "orders_ctrl": oc,
            "opu_treat": round(opu_t, 5),
            "opu_ctrl": round(opu_c, 5),
            "lift_pct": round(lift, 2),
            "conv_treat_pct": round(100 * ut / n_t, 2),
            "conv_ctrl_pct": round(100 * uc / n_c, 2),
            "aov_treat": float(weekly_pivot.loc[w, ("aov_inr", "free_delivery")]),
            "aov_ctrl": float(weekly_pivot.loc[w, ("aov_inr", "control")]),
            "cm_treat": float(weekly_pivot.loc[w, ("cm_per_order", "free_delivery")]),
            "cm_ctrl": float(weekly_pivot.loc[w, ("cm_per_order", "control")]),
        })

    print(f"SRM Check: treat={srm['n_treat']:,}, ctrl={srm['n_ctrl']:,}, chi2={srm['chi2']:.3f}, p={srm['p_value']:.4f} (OK={srm['srm_ok']})")
    print(f"Pre-launch balance (day orders/user): diff={test_pre_balance['diff']:.4f}, p={test_pre_balance['p_value']:.4f}")
    print(f"Night orders/user: treat={test_orders_per_user['mean_treat']:.5f}, ctrl={test_orders_per_user['mean_ctrl']:.5f}, lift={test_orders_per_user['lift_pct']:+.2f}%, 95%CI=[{test_orders_per_user['ci_low']:.4f},{test_orders_per_user['ci_high']:.4f}], p={test_orders_per_user['p_value']:.2e}")
    print(f"Conversion rate: treat={test_conversion['rate_treat_pct']:.2f}%, ctrl={test_conversion['rate_ctrl_pct']:.2f}%, diff={test_conversion['diff_pp']:+.2f}pp, p={test_conversion['p_value']:.2e}")
    print(f"Day orders/user (cannibalization check): treat={test_day_cannibalization['mean_treat']:.4f}, ctrl={test_day_cannibalization['mean_ctrl']:.4f}, lift={test_day_cannibalization['lift_pct']:+.2f}%, p={test_day_cannibalization['p_value']:.4f}")
    print(f"Night AOV: treat=INR {test_aov['mean_treat']:.2f}, ctrl=INR {test_aov['mean_ctrl']:.2f}, diff={test_aov['diff']:+.2f}, p={test_aov['p_value']:.4f}")
    print(f"Night CM/order: treat=INR {test_cm_order['mean_treat']:.2f}, ctrl=INR {test_cm_order['mean_ctrl']:.2f}, diff={test_cm_order['diff']:+.2f}")
    print(f"Night CM/assigned user (all-in): treat=INR {test_cm_per_user['mean_treat']:.2f}, ctrl=INR {test_cm_per_user['mean_ctrl']:.2f}, diff={test_cm_per_user['diff']:+.2f}, p={test_cm_per_user['p_value']:.2e}")
    print(f"Night CM/assigned user (var only): treat=INR {test_cm_var_per_user['mean_treat']:.2f}, ctrl=INR {test_cm_var_per_user['mean_ctrl']:.2f}, diff={test_cm_var_per_user['diff']:+.2f}, p={test_cm_var_per_user['p_value']:.2e}")
    print(f"Night repeat rate (among converters): treat={test_repeat_exp['rate_treat_pct']:.2f}%, ctrl={test_repeat_exp['rate_ctrl_pct']:.2f}%, diff={test_repeat_exp['diff_pp']:+.2f}pp, p={test_repeat_exp['p_value']:.4f}")
    print("\nWeekly Novelty Effect (W9-W16):")
    print(pd.DataFrame(novelty_rows)[["week_label", "orders_treat", "orders_ctrl", "opu_treat", "opu_ctrl", "lift_pct", "aov_treat", "aov_ctrl"]].to_string(index=False))

    # ------------------------------------------------------------------
    # PART 3: CUSTOMER BEHAVIOR & COHORT RETENTION
    # ------------------------------------------------------------------
    print("\n" + "=" * 80)
    print("CUSTOMER BEHAVIOR & RETENTION")
    print("=" * 80)

    cust_seg = query(conn, """
        SELECT
            customer_id,
            SUM(CASE WHEN is_night = 1 THEN 1 ELSE 0 END) AS night_orders,
            SUM(CASE WHEN is_night = 0 THEN 1 ELSE 0 END) AS day_orders
        FROM orders_delivered
        WHERE since_launch = 1
        GROUP BY customer_id;
    """)
    cust_seg["segment"] = np.where(
        (cust_seg["night_orders"] > 0) & (cust_seg["day_orders"] > 0), "Both Day & Night",
        np.where(cust_seg["night_orders"] > 0, "Night Only", "Day Only"),
    )
    seg_summary = cust_seg.groupby("segment").agg(
        customers=("customer_id", "count"),
        avg_day_orders=("day_orders", "mean"),
        avg_night_orders=("night_orders", "mean"),
    ).round(2).reset_index()
    print(seg_summary.to_string(index=False))

    # Day repeat rate since launch (for comparison)
    day_cust = cust_seg[cust_seg["day_orders"] >= 1]
    day_repeat_rate = float(100.0 * (day_cust["day_orders"] >= 2).mean())

    # Night repeat rate by city
    night_rep_city = query(conn, """
        WITH cn AS (
            SELECT city, customer_id, COUNT(*) AS night_orders
            FROM orders_delivered
            WHERE since_launch = 1 AND is_night = 1
            GROUP BY city, customer_id
        )
        SELECT
            city,
            COUNT(*) AS night_customers,
            SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
            ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS repeat_rate_pct
        FROM cn
        GROUP BY city
        ORDER BY repeat_rate_pct DESC;
    """)
    print("\nNight Repeat Rate by City:")
    print(night_rep_city.to_string(index=False))

    # Weekly cohort retention matrix (night customers acquired in W9..W15)
    cw = query(conn, """
        SELECT DISTINCT customer_id, week_num
        FROM orders_delivered
        WHERE since_launch = 1 AND is_night = 1;
    """)
    first_w = cw.groupby("customer_id")["week_num"].min().rename("cohort_week")
    cw = cw.merge(first_w, on="customer_id")
    cohort_sizes = first_w.value_counts().sort_index()
    cw["weeks_since"] = cw["week_num"] - cw["cohort_week"]
    coh_counts = cw.groupby(["cohort_week", "weeks_since"])["customer_id"].nunique().unstack(fill_value=0)
    coh_pct = coh_counts.div(cohort_sizes, axis=0).mul(100).round(1)
    print("\nNight Customer Weekly Retention (% of cohort ordering at night again):")
    print(coh_pct.to_string())

    # ------------------------------------------------------------------
    # PART 4: BREAK-EVEN ANALYSIS & DEEP PROFITABILITY
    # ------------------------------------------------------------------
    print("\n" + "=" * 80)
    print("BREAK-EVEN & PROFITABILITY SENSITIVITY")
    print("=" * 80)

    night_by_hour = query(conn, """
        SELECT hour_ist, COUNT(*) AS orders,
               ROUND(AVG(gmv), 2) AS aov,
               ROUND(AVG(discount), 2) AS avg_disc,
               ROUND(AVG(delivery_fee), 2) AS avg_fee,
               ROUND(AVG(net_revenue), 2) AS avg_net_rev,
               ROUND(AVG(rider_cost), 2) AS avg_rider,
               ROUND(AVG(packaging_cost), 2) AS avg_pkg,
               ROUND(AVG(allocated_night_store_cost), 2) AS avg_store,
               ROUND(AVG(contribution_margin), 2) AS cm_per_order,
               ROUND(SUM(contribution_margin), 2) AS total_cm
        FROM orders_delivered
        WHERE since_launch = 1 AND is_night = 1
        GROUP BY hour_ist ORDER BY hour_ist;
    """)
    print("\nNight Profitability by Hour:")
    print(night_by_hour.to_string(index=False))

    store_night_prof = query(conn, """
        WITH sn_cost AS (
            SELECT store_id, city, COUNT(*) AS operating_nights, SUM(night_store_cost) AS fixed_cost
            FROM store_nights GROUP BY store_id, city
        ),
        sn_ord AS (
            SELECT store_id, COUNT(*) AS night_orders, AVG(gmv) AS aov,
                   SUM(net_revenue) AS net_rev, SUM(rider_cost) AS rider, SUM(packaging_cost) AS pkg
            FROM orders_delivered
            WHERE since_launch = 1 AND is_night = 1
            GROUP BY store_id
        )
        SELECT c.store_id, c.city, o.night_orders,
               ROUND(1.0 * o.night_orders / c.operating_nights, 1) AS orders_per_night,
               ROUND(o.aov, 2) AS aov,
               ROUND((o.net_rev - o.rider - o.pkg) / o.night_orders, 2) AS cm_before_store,
               ROUND(c.fixed_cost / o.night_orders, 2) AS store_per_order,
               ROUND((o.net_rev - o.rider - o.pkg - c.fixed_cost) / o.night_orders, 2) AS cm_per_order,
               ROUND(o.net_rev - o.rider - o.pkg - c.fixed_cost, 2) AS total_cm
        FROM sn_cost c JOIN sn_ord o ON c.store_id = o.store_id
        ORDER BY cm_per_order ASC;
    """)
    print("\nStore-Level Night Profitability (Bottom 6 & Top 4):")
    print(store_night_prof.to_string(index=False))

    # Break-even math: CM/order = 0.22*(AOV - disc) + fee - 58 - 7 - 2300/N
    avg_disc_night = float(night_orders["discount"].mean())
    avg_aov_night = float(night_orders["gmv"].mean())
    avg_fee_night = float(night_orders["delivery_fee"].mean())
    var_margin_at_cur = 0.22 * (avg_aov_night - avg_disc_night) + avg_fee_night - 58.0 - 7.0
    breakeven_orders_per_sn_cur = 2300.0 / var_margin_at_cur if var_margin_at_cur > 0 else None
    breakeven_matrix = []
    for fee in [0, 15, 25, 35, 49]:
        cm_before_store = 0.22 * (avg_aov_night - avg_disc_night) + fee - 65.0
        req_opn = round(2300.0 / cm_before_store, 1) if cm_before_store > 0 else None
        # Also break-even AOV at current avg 32.75 orders/store-night
        cur_opn = 29343 / 896
        req_aov = (65.0 + 2300.0 / cur_opn - fee) / 0.22 + avg_disc_night
        breakeven_matrix.append({
            "delivery_fee_inr": fee,
            "cm_before_store_inr": round(cm_before_store, 2),
            "required_orders_per_store_night": req_opn,
            "required_aov_at_current_vol_inr": round(req_aov, 2),
            "current_avg_aov_inr": round(avg_aov_night, 2),
            "current_orders_per_sn": round(cur_opn, 2),
        })
    print("\nBreak-Even Matrix (Night, fixed store cost = INR 2,300/night, rider+pkg = INR 65/order):")
    print(pd.DataFrame(breakeven_matrix).to_string(index=False))

    # ------------------------------------------------------------------
    # PART 5: 4-WEEK NIGHT DEMAND FORECAST (Weeks 17-20)
    # ------------------------------------------------------------------
    daily_night = query(conn, """
        SELECT order_date_ist, dow_num, COUNT(*) AS night_orders, SUM(gmv) AS night_gmv
        FROM orders_delivered
        WHERE since_launch = 1 AND is_night = 1
        GROUP BY order_date_ist, dow_num
        ORDER BY order_date_ist;
    """)
    daily_night["date"] = pd.to_datetime(daily_night["order_date_ist"])
    daily_night["t"] = np.arange(len(daily_night))
    dow_dummies = pd.get_dummies(daily_night["dow_num"], prefix="dow", drop_first=True, dtype=float)
    X = pd.concat([daily_night[["t"]], dow_dummies], axis=1)
    y = daily_night["night_orders"].values
    model = Ridge(alpha=1.0)
    model.fit(X, y)
    y_hat = model.predict(X)
    resid_std = float(np.std(y - y_hat, ddof=X.shape[1] + 1))

    future_dates = pd.date_range("2026-11-23", periods=28, freq="D")
    future_df = pd.DataFrame({"date": future_dates, "t": np.arange(len(daily_night), len(daily_night) + 28)})
    future_df["dow_num"] = future_df["date"].dt.day_of_week
    f_dummies = pd.get_dummies(future_df["dow_num"], prefix="dow", drop_first=True, dtype=float)
    for col in dow_dummies.columns:
        if col not in f_dummies.columns:
            f_dummies[col] = 0.0
    X_fut = pd.concat([future_df[["t"]], f_dummies[dow_dummies.columns]], axis=1)
    preds = np.maximum(0, model.predict(X_fut))
    future_df["predicted_orders"] = np.round(preds, 1)
    future_df["lower_95"] = np.round(np.maximum(0, preds - 1.96 * resid_std), 1)
    future_df["upper_95"] = np.round(preds + 1.96 * resid_std, 1)
    future_df["week_num"] = 17 + (np.arange(28) // 7)
    weekly_fc = future_df.groupby("week_num").agg(
        total_predicted_orders=("predicted_orders", "sum"),
        lower_95=("lower_95", "sum"),
        upper_95=("upper_95", "sum"),
    ).round(0).reset_index()
    print(f"\n4-Week Night Demand Forecast (Ridge + DOW seasonality, trend={model.coef_[0]:+.2f} orders/day, resid_std={resid_std:.1f}):")
    print(weekly_fc.to_string(index=False))

    # ------------------------------------------------------------------
    # SAVE ALL RESULTS JSON
    # ------------------------------------------------------------------
    results = {
        "dq": dq,
        "questions": {
            "Q1": q1.to_dict(orient="records"),
            "Q2": q2.to_dict(orient="records"),
            "Q3": q3.to_dict(orient="records"),
            "Q4": q4.to_dict(orient="records"),
            "Q5": q5.to_dict(orient="records"),
            "Q6": q6.to_dict(orient="records"),
            "Q7": q7.to_dict(orient="records"),
            "Q8": q8.to_dict(orient="records"),
            "Q9": q9.to_dict(orient="records"),
            "Q10": q10.to_dict(orient="records"),
            "Q11": q11.to_dict(orient="records"),
            "Q12": q12.to_dict(orient="records"),
        },
        "experiment_stats": {
            "srm": srm,
            "pre_launch_balance": test_pre_balance,
            "orders_per_user": test_orders_per_user,
            "conversion_rate": test_conversion,
            "day_cannibalization": test_day_cannibalization,
            "night_aov": test_aov,
            "cm_per_order": test_cm_order,
            "cm_per_user_all_in": test_cm_per_user,
            "cm_per_user_var_only": test_cm_var_per_user,
            "repeat_rate_among_converters": test_repeat_exp,
            "weekly_novelty": novelty_rows,
        },
        "retention": {
            "day_repeat_rate_pct": round(day_repeat_rate, 2),
            "segment_summary": seg_summary.to_dict(orient="records"),
            "night_repeat_by_city": night_rep_city.to_dict(orient="records"),
            "cohort_pct": coh_pct.fillna("").to_dict(),
            "cohort_sizes": {int(k): int(v) for k, v in cohort_sizes.items()},
        },
        "profitability": {
            "night_by_hour": night_by_hour.to_dict(orient="records"),
            "store_night_prof": store_night_prof.to_dict(orient="records"),
            "breakeven_matrix": breakeven_matrix,
            "avg_discount_night": round(avg_disc_night, 2),
            "avg_aov_night": round(avg_aov_night, 2),
            "avg_fee_night": round(avg_fee_night, 2),
            "var_margin_at_current": round(var_margin_at_cur, 2),
            "breakeven_orders_per_sn_current": round(breakeven_orders_per_sn_cur, 1) if breakeven_orders_per_sn_cur else None,
        },
        "forecast": {
            "trend_orders_per_day": round(float(model.coef_[0]), 3),
            "resid_std": round(resid_std, 2),
            "daily_history": daily_night[["order_date_ist", "night_orders", "night_gmv"]].to_dict(orient="records"),
            "daily_forecast": future_df.assign(date_str=future_df["date"].dt.strftime("%Y-%m-%d"))[
                ["date_str", "week_num", "predicted_orders", "lower_95", "upper_95"]
            ].to_dict(orient="records"),
            "weekly_forecast": weekly_fc.to_dict(orient="records"),
        },
    }
    with open(PROCESSED / "analysis_results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    # ------------------------------------------------------------------
    # WRITE REPORTS/ANSWERS_TABLE.MD
    # ------------------------------------------------------------------
    q2_str = " | ".join([f"#{int(r['city_rank'])} {r['city']}: ₹{r['net_gmv_inr']:,.2f}" for _, r in q2.iterrows()])
    q4_n = q4[q4["segment"].str.startswith("Night")].iloc[0]
    q4_d = q4[q4["segment"].str.startswith("Day")].iloc[0]
    q5_n = q5[q5["segment"].str.startswith("Night")].iloc[0]
    q5_d = q5[q5["segment"].str.startswith("Day")].iloc[0]
    q6_n = q6[q6["segment"].str.startswith("Night")].iloc[0]
    q6_d = q6[q6["segment"].str.startswith("Day")].iloc[0]
    q7_worst = q7.iloc[0]
    q8_r = q8.iloc[0]
    q9_n = q9[q9["segment"].str.startswith("Night")].iloc[0]
    q9_d = q9[q9["segment"].str.startswith("Day")].iloc[0]
    q12_t = q12[q12["experiment_group"] == "free_delivery"].iloc[0]
    q12_c = q12[q12["experiment_group"] == "control"].iloc[0]

    answers_md = f"""# Zippto Night Owl — Official 12 Business Questions Answer Table

All metrics are computed on **cleaned, delivered, non-test, deduplicated orders** with timestamps converted from UTC to **IST** and city names standardized across all 4 canonical cities. Full SQL queries are stored in [`sql/business_questions.sql`](../sql/business_questions.sql) and executed directly against `data/processed/zippto.db`.

**Core definitions:**
- **Night** = 00:00:00–03:59:59 IST (`is_night = 1`); **Day** = 04:00:00–23:59:59 IST (`is_night = 0`).
- **Since launch** = on or after **28 September 2026, 00:00 IST** (Weeks 9–16, 56 days/nights).
- **Refund linkage** = `orders_refunds.base_order_id` (`order_id` stripped of `-R`) joined to `orders_delivered.order_id` (critical because every raw refund row is stamped exactly **+6 hours** after its original order!).
- **Unit economics** (`cost_sheet.json` exact formula): `Net Revenue = 0.22 × (GMV − Discount) + Delivery Fee`; `CM = Net Revenue − Rider Cost − Packaging (₹7) − Allocated Night Store Cost (₹2,300/store-night across all 896 operating store-nights)`. *(Sensitivity after deducting 22% gross margin lost on refunded GMV is also noted for Q6/Q7.)*

| # | Question | Answer | SQL Query Reference |
|---|---|---|---|
| **Q1** | Delivered orders after cleaning (all 16 weeks) | **{int(q1.iloc[0, 0]):,}** | `business_questions.sql` — Q1 |
| **Q2** | Net GMV by city since launch (ranked) | {q2_str} | `business_questions.sql` — Q2 |
| **Q3** | Night share of orders since launch (%) | **{q3.iloc[0]['night_order_share_pct']:.2f}%** ({int(q3.iloc[0]['night_orders']):,} / {int(q3.iloc[0]['total_orders_since_launch']):,}) | `business_questions.sql` — Q3 |
| **Q4** | Average order value (GMV) since launch | Night: **₹{q4_n['aov_gmv_inr']:,.2f}** · Day: **₹{q4_d['aov_gmv_inr']:,.2f}** | `business_questions.sql` — Q4 |
| **Q5** | On-time delivery % since launch (`delivered ≤ promised`) | Night: **{q5_n['on_time_pct']:.2f}%** · Day: **{q5_d['on_time_pct']:.2f}%** | `business_questions.sql` — Q5 |
| **Q6** | Contribution margin per order since launch | Night: **₹{q6_n['cm_per_order_inr']:,.2f}** (excl. refund adj.) / ₹{q6_n['cm_per_order_ex_refund_inr']:,.2f} (incl. refund adj.) · Day: **₹{q6_d['cm_per_order_inr']:,.2f}** / ₹{q6_d['cm_per_order_ex_refund_inr']:,.2f} | `business_questions.sql` — Q6 |
| **Q7** | City with most negative night CM per order | **{q7_worst['city']}** (**₹{q7_worst['cm_per_night_order_inr']:,.2f}/order**, total **₹{q7_worst['total_night_cm_inr']:,.2f}**) | `business_questions.sql` — Q7 |
| **Q8** | Night repeat rate (2+ night orders / 1+ night orders since launch) | **{q8_r['night_repeat_rate_pct']:.2f}%** ({int(q8_r['customers_with_2plus_night_orders']):,} / {int(q8_r['customers_with_1plus_night_orders']):,} customers) | `business_questions.sql` — Q8 |
| **Q9** | Refund rate (refunded GMV % of GMV) since launch | Night: **{q9_n['refund_rate_gmv_pct']:.2f}%** · Day: **{q9_d['refund_rate_gmv_pct']:.2f}%** | `business_questions.sql` — Q9 |
| **Q10** | Duplicate order rows removed | **{int(q10.iloc[0]['duplicate_rows_removed']):,}** raw duplicate `order_id` rows *(3,477 DELIVERED, 123 REFUNDED, 102 CANCELLED; 3,685 non-test + 17 test; 1,133 exact full-row dups)* | `business_questions.sql` — Q10 |
| **Q11** | Raw rows stamped in UTC | **{int(q11.iloc[0]['raw_utc_rows']):,}** (`source_system = 'legacy_pos'`, ending in `'Z'`) | `business_questions.sql` — Q11 |
| **Q12** | Experiment: night orders/assigned user & % lift | Free Delivery: **{q12_t['orders_per_user']:.4f}** ({int(q12_t['total_night_orders']):,} / {int(q12_t['assigned_users']):,}) · Control: **{q12_c['orders_per_user']:.4f}** ({int(q12_c['total_night_orders']):,} / {int(q12_c['assigned_users']):,}) · Lift: **{q12_t['lift_vs_control_pct']:+.2f}%** (p = {test_orders_per_user['p_value']:.2e}) | `business_questions.sql` — Q12 |

---

## Detailed City Ranking (Q2) & Night Margin by City (Q7)

### Q2 — Net GMV by City (Since Launch)
{df_to_md(q2)}

### Q6 — Contribution Margin Waterfall per Order (Since Launch)
{df_to_md(q6)}

### Q7 — Night Contribution Margin by City (Since Launch)
{df_to_md(q7)}

### Q12 — Experiment Summary (Assigned-User Level, Since Launch)
{df_to_md(q12)}

*Note:* The free-delivery experiment increases night orders per assigned user by **{q12_t['lift_vs_control_pct']:+.2f}%** (95% CI on difference: [{test_orders_per_user['ci_low']:.4f}, {test_orders_per_user['ci_high']:.4f}], Welch t = {test_orders_per_user['t_stat']:.2f}, p = {test_orders_per_user['p_value']:.2e}). SRM check passes cleanly (p = {srm['p_value']:.4f}). However, waiving the ₹25 delivery fee erodes unit margin further — free-delivery users generate **₹{test_cm_per_user['diff']:.2f}** less contribution margin per assigned user than control!
"""
    (REPORTS / "answers_table.md").write_text(answers_md, encoding="utf-8")

    # ------------------------------------------------------------------
    # WRITE REPORTS/DATA_QUALITY_REPORT.MD
    # ------------------------------------------------------------------
    city_lines = "\n".join([f"| `{repr(k)}` | {v:,} | Standardized |" for k, v in dq["raw_city_counts"].items()])
    dq_md = f"""# Zippto Night Owl — Data Quality Audit & Cleaning Report

| Stage | Row Count | Change | Notes |
|---|---|---|---|
| Raw `orders.csv` | {dq['raw_rows']:,} | — | 16 weeks (3 Aug – 22 Nov 2026 IST; refund tail to 23 Nov 05:03 IST) |
| UTC Timestamp Conversion | {dq['raw_rows']:,} | **0 dropped** | **{dq['raw_utc_rows_q11']:,}** `legacy_pos` rows (trailing `Z`) converted UTC → IST (+05:30) |
| City Standardization | {dq['raw_rows']:,} | **0 dropped** | **13 raw variants** (incl. trailing spaces!) mapped to 4 canonical cities |
| Duplicate Removal (`order_id`) | {dq['raw_rows'] - dq['raw_duplicate_order_id_rows_q10']:,} | **−{dq['raw_duplicate_order_id_rows_q10']:,}** | 1,133 exact full-row dups + 2,569 hidden cross-system/city-variant dups |
| Test Orders (`is_test = True`) | {dq['clean_unique_orders_total']:,} | **−{dq['dedup_test_rows']:,}** | 917 raw rows (900 unique `order_id`s), all `customer_id = 'C_TEST_QA'` |
| Exclude `REFUNDED` negative rows | {dq['clean_delivered_orders_q1'] + dq['clean_cancelled_rows']:,} | **−{dq['clean_refund_rows']:,}** | Joined via `base_order_id` (strip `-R`) onto parent delivered order |
| Exclude `CANCELLED` orders | **{dq['clean_delivered_orders_q1']:,}** | **−{dq['clean_cancelled_rows']:,}** | Final cleaned delivered order table used for business questions |

## 6 Planted Data Quality Traps Found & Resolved

1. **Hidden Cross-System & City-Variant Duplicates (Q10):** Naive `DROP_DUPLICATES()` / `SELECT DISTINCT *` removes only **{dq['raw_exact_full_row_duplicates']:,}** rows, missing **2,569** duplicate pairs where one copy came from `legacy_pos` (UTC) and the other from `app` (IST), or differed in city spelling. Deduplicating on `order_id` (verified **0** column diffs after normalization!) removes all **{dq['raw_duplicate_order_id_rows_q10']:,}** duplicate rows.
2. **Mixed UTC & IST Timestamps (Q11):** Exactly **{dq['raw_utc_rows_q11']:,}** rows (30.0%) come from `legacy_pos` stamped in ISO UTC (`...T...Z`), distorting hourly demand before conversion. After converting to `Asia/Kolkata` (+05:30), the `app` : `legacy_pos` ratio stabilizes cleanly at ~70:30 across all 24 hours.
3. **13 City Spelling Variants (incl. Trailing Whitespace):** `'bengaluru '` and `'hyderabad '` carry invisible trailing spaces, alongside `'Bangalore'`, `'BLR'`, `'Bombay'`, `'Gurgaon'`, and `'Hyd'`. Standardizing with `.strip().lower()` yields **0 mismatches** against `stores.csv`.
4. **QA / Test Order Contamination:** **917** raw rows (`is_test = True`, all `customer_id = 'C_TEST_QA'`) do not exist in `customers.csv` or `experiment_assignment.csv` and are cleanly removed.
5. **Refund Timestamp Offset Trap (+6 Hours!):** Every `REFUNDED` row (`order_id` suffixed `-R`) is stamped **exactly +6.00 hours** after its parent delivered order. Grouping refunds by their own timestamp wrongly shifts **1,357** night refunds into day hours and **2,946** day refunds into night hours! Joining by `base_order_id` restores exact segment & city refund attribution (100% match, 0 orphans).
6. **Fixed Night Store Cost Allocation:** `cost_sheet.json` requires spreading **₹2,300/store-night** across all night-enabled stores (`16 × 56 = 896` store-nights = **₹20,60,800**) since launch, explicitly preserving zero-order store-nights in the `store_nights` table (**0** zero-order store-nights observed in this dataset; min 10, max 66, mean 32.75 orders/store-night).

## Raw City Variants Mapped

| Raw Value (`repr`) | Raw Rows | Status |
|---|---|---|
{city_lines}
"""
    (REPORTS / "data_quality_report.md").write_text(dq_md, encoding="utf-8")

    conn.close()
    print("\nSaved analysis_results.json, answers_table.md, and data_quality_report.md!")
    print("=" * 80)


if __name__ == "__main__":
    main()
