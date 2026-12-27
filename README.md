# Zippto Night Owl — Are Late-Night Orders Making or Losing Money?

**India AI Open · Round 2 · Data Analyst (Gen AI Build)**

> **Bottom Line for the CFO:** **Keep Night Owl, end the ₹25 free-delivery waiver immediately, and consolidate Hyderabad & Gurugram from 4 to 2 night-enabled hub stores each.**
> Night orders lose **−₹21.52/order** today (−₹6.32L over 8 weeks) — *not* because demand is weak (+₹48.71/order before fixed store cost; 85.72% repeat rate; 80.31% on-time), but because fixed night store costs (₹70.23/order) and an unconditional free-delivery waiver whose lift decayed from **+36.6% (W9) to −0.03% (W16, p = 0.994)** erode margin.

## Quick Links (In This Repo)
- **Executive Report & 1-Page CFO Memo (PDF):** [`report/Zippto_Night_Owl_Report.pdf`](report/Zippto_Night_Owl_Report.pdf)
- **Interactive Web Dashboard (Zero-Login HTML):** [`docs/index.html`](docs/index.html) (enable GitHub Pages on `/docs`)
- **Streamlit Dashboard App:** [`app.py`](app.py) (`streamlit run app.py`)
- **Reproducible SQL Queries (12 Questions):** [`sql/answers_12_questions.sql`](sql/answers_12_questions.sql)
- **Reproducible Python Pipeline:** [`src/analyze.py`](src/analyze.py)
- **Structured Outputs:** [`outputs/results.json`](outputs/results.json) & CSVs in [`outputs/`](outputs/)

## Key Findings at a Glance

| # | Business Question | Answer |
|---|---|---|
| 1 | Delivered orders after cleaning (all 16 weeks) | **316,981** |
| 2 | Net GMV by city since launch (ranked) | **#1 Bengaluru** (₹32.12M) · **#2 Mumbai** (₹29.16M) · **#3 Gurugram** (₹17.02M) · **#4 Hyderabad** (₹16.82M) |
| 3 | Share of orders since launch that are night (%) | **16.89%** (29,343 / 173,726) |
| 4 | Average order value (GMV) since launch | **Night: ₹475.08** · **Day: ₹575.30** |
| 5 | On-time % since launch | **Night: 80.31%** · **Day: 66.58%** |
| 6 | Contribution margin per order (incl. all night store-nights) | **Night: −₹21.52** · **Day: +₹97.17** *(before store cost: +₹48.71)* |
| 7 | City with most negative night CM/order | **Hyderabad** (−₹52.14 / night order) |
| 8 | Night repeat rate (≥2 night orders since launch) | **85.72%** (7,687 / 8,968) |
| 9 | Refund rate (refunded GMV % of GMV) | **Night: 2.72%** · **Day: 1.81%** |
| 10 | Duplicate order rows removed | **3,702** (1,133 exact + 2,569 cross-system `app`/`legacy_pos`) |
| 11 | Raw rows with timestamps in UTC | **102,224** (30.04% of raw rows) |
| 12 | Experiment: night orders/user & % lift | **Free Delivery: 0.7467** · **Control: 0.6501** · **Lift: +14.85%** *(decayed to −0.03% by W16)* |

## Repository Structure
```text
├── app.py                              # Interactive Streamlit dashboard + Ask the Data
├── requirements.txt                    # Python dependencies
├── docs/index.html                     # Standalone zero-login dashboard (GitHub Pages ready)
├── report/
│   ├── Zippto_Night_Owl_Report.pdf     # 4-page PDF report with Page 1 CFO Memo
│   └── Zippto_Night_Owl_Report.html    # Source HTML report
├── sql/
│   └── answers_12_questions.sql        # Full cleaning CTE + Q1–Q12 SQL queries
├── src/
│   ├── analyze.py                      # End-to-end cleaning, unit econ, experiment & forecast
│   ├── generate_report.py              # Builds HTML + renders PDF report
│   └── build_static_dashboard.py       # Builds docs/index.html
├── dashboard_data/                     # Compact pre-aggregated cubes for dashboards
├── outputs/                            # JSON & CSV tables for all metrics
└── assets/                             # Publication-grade charts (PNG)
```

## Reproduce Locally
```bash
pip install -r requirements.txt
# Set ZIPPTO_DATA_DIR to the extracted dataset folder if different
python src/analyze.py
python src/generate_report.py
python src/build_static_dashboard.py
streamlit run app.py
```

## AI Judgment Summary (M7)
- **Where AI helped:** Vectorized UTC→IST parsing, SQL CTE templating, statistical tests (SRM, Welch t-tests, DiD), chart styling, and interactive dashboard scaffolding.
- **How we verified:** Independent dual implementation (Python + SQL), referential-integrity assertions (0 unmatched stores/customers, 10,005/10,005 refunds linked), and manipulation check (100% of `free_delivery` night orders paid ₹0 vs ₹25 control).
- **One place AI was wrong:** Naive `orders.drop_duplicates()` caught only **1,133 exact duplicates**, missing **2,569 cross-system duplicates** spanning `app` (IST) and `legacy_pos` (UTC). Normalizing city and IST *before* deduplicating by `order_id` resolved all **3,702** duplicates.
