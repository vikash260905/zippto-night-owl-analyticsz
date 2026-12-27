# Zippto Night Owl — Official 12 Business Questions Answer Table

All metrics are computed on **cleaned, delivered, non-test, deduplicated orders** with timestamps converted from UTC to **IST** and city names standardized across all 4 canonical cities. Full SQL queries are stored in [`sql/business_questions.sql`](../sql/business_questions.sql) and executed directly against `data/processed/zippto.db`.

**Core definitions:**
- **Night** = 00:00:00–03:59:59 IST (`is_night = 1`); **Day** = 04:00:00–23:59:59 IST (`is_night = 0`).
- **Since launch** = on or after **28 September 2026, 00:00 IST** (Weeks 9–16, 56 days/nights).
- **Refund linkage** = `orders_refunds.base_order_id` (`order_id` stripped of `-R`) joined to `orders_delivered.order_id` (critical because every raw refund row is stamped exactly **+6 hours** after its original order!).
- **Unit economics** (`cost_sheet.json` exact formula): `Net Revenue = 0.22 × (GMV − Discount) + Delivery Fee`; `CM = Net Revenue − Rider Cost − Packaging (₹7) − Allocated Night Store Cost (₹2,300/store-night across all 896 operating store-nights)`. *(Sensitivity after deducting 22% gross margin lost on refunded GMV is also noted for Q6/Q7.)*

| # | Question | Answer | SQL Query Reference |
|---|---|---|---|
| **Q1** | Delivered orders after cleaning (all 16 weeks) | **316,981** | `business_questions.sql` — Q1 |
| **Q2** | Net GMV by city since launch (ranked) | #1 Bengaluru: ₹32,123,771.74 | #2 Mumbai: ₹29,164,027.49 | #3 Gurugram: ₹17,017,372.66 | #4 Hyderabad: ₹16,815,852.52 | `business_questions.sql` — Q2 |
| **Q3** | Night share of orders since launch (%) | **16.89%** (29,343 / 173,726) | `business_questions.sql` — Q3 |
| **Q4** | Average order value (GMV) since launch | Night: **₹475.08** · Day: **₹575.30** | `business_questions.sql` — Q4 |
| **Q5** | On-time delivery % since launch (`delivered ≤ promised`) | Night: **80.31%** · Day: **66.58%** | `business_questions.sql` — Q5 |
| **Q6** | Contribution margin per order since launch | Night: **₹-21.52** (excl. refund adj.) / ₹-24.36 (incl. refund adj.) · Day: **₹97.17** / ₹94.88 | `business_questions.sql` — Q6 |
| **Q7** | City with most negative night CM per order | **Hyderabad** (**₹-52.14/order**, total **₹-263,896.17**) | `business_questions.sql` — Q7 |
| **Q8** | Night repeat rate (2+ night orders / 1+ night orders since launch) | **85.72%** (7,687 / 8,968 customers) | `business_questions.sql` — Q8 |
| **Q9** | Refund rate (refunded GMV % of GMV) since launch | Night: **2.72%** · Day: **1.81%** | `business_questions.sql` — Q9 |
| **Q10** | Duplicate order rows removed | **3,702** raw duplicate `order_id` rows *(3,477 DELIVERED, 123 REFUNDED, 102 CANCELLED; 3,685 non-test + 17 test; 1,133 exact full-row dups)* | `business_questions.sql` — Q10 |
| **Q11** | Raw rows stamped in UTC | **102,224** (`source_system = 'legacy_pos'`, ending in `'Z'`) | `business_questions.sql` — Q11 |
| **Q12** | Experiment: night orders/assigned user & % lift | Free Delivery: **0.7467** (15,754 / 21,098) · Control: **0.6501** (13,589 / 20,902) · Lift: **+14.85%** (p = 1.66e-10) | `business_questions.sql` — Q12 |

---

## Detailed City Ranking (Q2) & Night Margin by City (Q7)

### Q2 — Net GMV by City (Since Launch)
| city_rank | city | delivered_orders | gross_gmv_inr | refunded_gmv_inr | net_gmv_inr |
| --- | --- | --- | --- | --- | --- |
| 1 | Bengaluru | 58,749 | 32,768,928.70 | 645,156.96 | 32,123,771.74 |
| 2 | Mumbai | 53,326 | 29,750,190.00 | 586,162.51 | 29,164,027.49 |
| 3 | Gurugram | 31,009 | 17,351,666.92 | 334,294.26 | 17,017,372.66 |
| 4 | Hyderabad | 30,642 | 17,133,019.82 | 317,167.30 | 16,815,852.52 |

### Q6 — Contribution Margin Waterfall per Order (Since Launch)
| segment | orders | net_rev_per_order | rider_cost_per_order | packaging_cost_per_order | store_cost_per_order | cm_per_order_inr | total_cm_inr | cm_per_order_ex_refund_inr |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Night (00-04 IST) | 29,343 | 113.71 | 58.00 | 7.00 | 70.23 | -21.52 | -631,513.43 | -24.36 |
| Day (04-24 IST) | 144,383 | 138.99 | 34.81 | 7.00 | 0.00 | 97.17 | 14,030,313.76 | 94.88 |

### Q7 — Night Contribution Margin by City (Since Launch)
| city | night_orders | aov_inr | net_rev_per_order | rider_cost_per_order | packaging_per_order | store_cost_per_order | cm_per_night_order_inr | total_night_cm_inr | cm_per_night_order_ex_refund_inr |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Hyderabad | 5,061 | 478.21 | 114.65 | 58.00 | 7.00 | 101.80 | -52.14 | -263,896.17 | -54.67 |
| Gurugram | 5,239 | 471.39 | 112.68 | 58.00 | 7.00 | 98.34 | -50.65 | -265,379.95 | -53.49 |
| Mumbai | 8,973 | 472.94 | 113.01 | 58.00 | 7.00 | 57.42 | -9.41 | -84,421.58 | -12.34 |
| Bengaluru | 10,070 | 477.32 | 114.39 | 58.00 | 7.00 | 51.16 | -1.77 | -17,815.72 | -4.69 |

### Q12 — Experiment Summary (Assigned-User Level, Since Launch)
| experiment_group | assigned_users | total_night_orders | converting_users | conversion_rate_pct | orders_per_user | night_aov_inr | night_cm_per_order_inr | night_cm_per_user_inr | lift_vs_control_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| free_delivery | 21,098 | 15,754 | 4,542 | 21.53 | 0.75 | 475.54 | -32.91 | -24.58 | 14.85 |
| control | 20,902 | 13,589 | 4,426 | 21.18 | 0.65 | 474.54 | -8.31 | -5.41 | 0.00 |

*Note:* The free-delivery experiment increases night orders per assigned user by **+14.85%** (95% CI on difference: [0.0670, 0.1262], Welch t = 6.39, p = 1.66e-10). SRM check passes cleanly (p = 0.3389). However, waiving the ₹25 delivery fee erodes unit margin further — free-delivery users generate **₹-19.17** less contribution margin per assigned user than control!
