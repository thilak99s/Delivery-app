"""
Zippto Night Owl — Master Data Cleaning, Analysis, Experiment & Forecasting Pipeline
India AI Open, Round 2 — Data Analyst (Gen AI) Build
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
from scipy import stats

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(
    os.environ.get(
        "ZIPPTO_DATA_DIR",
        r"c:\Users\thila\Downloads\1797833337810-zippto_night_owl_v1.1",
    )
)
OUT_DIR = ROOT / "outputs"
ASSETS_DIR = ROOT / "assets"
DASH_DATA_DIR = ROOT / "dashboard_data"

OUT_DIR.mkdir(parents=True, exist_ok=True)
ASSETS_DIR.mkdir(parents=True, exist_ok=True)
DASH_DATA_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
LAUNCH_DT = pd.Timestamp("2026-09-28 00:00:00")  # Week 9 start (IST)
START_DT = pd.Timestamp("2026-08-03 00:00:00")   # Week 1 start (IST)

CITY_MAP = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}

def hour_band(h: int) -> str:
    if 0 <= h <= 3:
        return "00-04 Night"
    elif 4 <= h <= 5:
        return "04-06 Early Morning"
    elif 6 <= h <= 11:
        return "06-12 Morning"
    elif 12 <= h <= 16:
        return "12-17 Afternoon"
    elif 17 <= h <= 21:
        return "17-22 Evening"
    else:
        return "22-24 Late Evening"

HOUR_BAND_ORDER = [
    "00-04 Night",
    "04-06 Early Morning",
    "06-12 Morning",
    "12-17 Afternoon",
    "17-22 Evening",
    "22-24 Late Evening",
]

# Styling
COLORS = {
    "navy": "#0F172A",
    "indigo": "#4F46E5",
    "teal": "#0D9488",
    "amber": "#D97706",
    "rose": "#E11D48",
    "slate": "#64748B",
    "light_bg": "#F8FAFC",
}
plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.edgecolor": "#CBD5E1",
    "axes.linewidth": 0.8,
    "grid.color": "#E2E8F0",
    "grid.linewidth": 0.6,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})


def load_raw():
    orders = pd.read_csv(DATA_DIR / "orders.csv")
    customers = pd.read_csv(DATA_DIR / "customers.csv")
    stores = pd.read_csv(DATA_DIR / "stores.csv")
    riders = pd.read_csv(DATA_DIR / "riders.csv")
    exp = pd.read_csv(DATA_DIR / "experiment_assignment.csv")
    cost_rider = pd.read_csv(DATA_DIR / "cost_rider_by_hour.csv")
    with open(DATA_DIR / "cost_sheet.json", "r", encoding="utf-8") as f:
        cost_sheet = json.load(f)
    return orders, customers, stores, riders, exp, cost_rider, cost_sheet


def clean_orders(orders: pd.DataFrame, stores: pd.DataFrame, cost_rider: pd.DataFrame, cost_sheet: dict):
    audit = {}
    raw_rows = len(orders)
    audit["raw_rows"] = int(raw_rows)

    # 1. Raw UTC timestamps
    is_utc = orders["source_system"] == "legacy_pos"
    utc_rows = int(is_utc.sum())
    audit["utc_rows_raw"] = utc_rows
    audit["utc_pct_raw"] = round(100 * utc_rows / raw_rows, 2)

    # Naive hour before UTC->IST conversion (for data quality impact)
    naive_hour = pd.to_datetime(orders["created_at"].str.replace("Z", "", regex=False).str.replace("T", " ", regex=False)).dt.hour
    naive_is_night = naive_hour.between(0, 3)

    # 2. Convert legacy_pos UTC -> IST
    ts_ist = pd.Series(pd.NaT, index=orders.index, dtype="datetime64[ns]")
    ts_ist.loc[~is_utc] = pd.to_datetime(orders.loc[~is_utc, "created_at"], format="%Y-%m-%d %H:%M:%S")
    ts_ist.loc[is_utc] = (
        pd.to_datetime(orders.loc[is_utc, "created_at"], utc=True)
        .dt.tz_convert("Asia/Kolkata")
        .dt.tz_localize(None)
    )
    orders = orders.copy()
    orders["created_at_ist"] = ts_ist
    fixed_is_night = orders["created_at_ist"].dt.hour.between(0, 3)
    audit["utc_night_reclassified_total"] = int((naive_is_night != fixed_is_night).sum())
    audit["utc_false_night_to_day"] = int((naive_is_night & ~fixed_is_night).sum())
    audit["utc_missed_day_to_night"] = int((~naive_is_night & fixed_is_night).sum())

    # 3. City spelling standardization
    canonical_cities = {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}
    dirty_city_mask = ~orders["city"].isin(canonical_cities)
    audit["dirty_city_rows_raw"] = int(dirty_city_mask.sum())
    audit["dirty_city_variants"] = orders.loc[dirty_city_mask, "city"].value_counts().to_dict()
    orders["city_clean"] = orders["city"].str.strip().str.lower().map(CITY_MAP)
    assert orders["city_clean"].isna().sum() == 0, "Unmapped city value found!"

    # 4. Exact vs normalized duplicates
    audit["exact_full_row_dups"] = int(orders.drop(columns=["created_at_ist", "city_clean"]).duplicated().sum())
    dup_removed = int(orders.duplicated(subset=["order_id"], keep="first").sum())
    audit["normalized_order_id_dups_removed"] = dup_removed
    audit["cross_system_dups_missed_by_naive"] = dup_removed - audit["exact_full_row_dups"]

    # Track dedup breakdown by status
    dedup = orders.drop_duplicates(subset=["order_id"], keep="first").copy()
    audit["rows_after_dedup"] = int(len(dedup))

    # 5. Test orders
    audit["test_rows_raw"] = int(orders["is_test"].sum())
    audit["test_rows_after_dedup"] = int(dedup["is_test"].sum())
    clean_all = dedup[~dedup["is_test"]].copy()
    audit["rows_after_test_removal"] = int(len(clean_all))

    # 6. Status separation (DELIVERED, REFUNDED, CANCELLED)
    cancelled = clean_all[clean_all["status"] == "CANCELLED"].copy()
    refunded = clean_all[clean_all["status"] == "REFUNDED"].copy()
    delivered = clean_all[clean_all["status"] == "DELIVERED"].copy()

    audit["cancelled_rows_clean"] = int(len(cancelled))
    audit["refunded_rows_clean"] = int(len(refunded))
    audit["delivered_orders_clean"] = int(len(delivered))

    # 7. Link refunds (negative rows with order_id = '<orig>-R')
    refunded["orig_order_id"] = refunded["order_id"].str.replace(r"-R$", "", regex=True)
    ref_agg = (
        refunded.groupby("orig_order_id", as_index=False)["gmv"]
        .sum()
        .rename(columns={"orig_order_id": "order_id", "gmv": "refund_gmv_neg"})
    )
    audit["refunds_matched_to_delivered"] = int(refunded["orig_order_id"].isin(set(delivered["order_id"])).sum())
    audit["refund_gmv_total_abs"] = round(float(-refunded["gmv"].sum()), 2)

    delivered = delivered.merge(ref_agg, on="order_id", how="left")
    delivered["refund_gmv_neg"] = delivered["refund_gmv_neg"].fillna(0.0)
    delivered["refund_gmv_abs"] = -delivered["refund_gmv_neg"]
    delivered["is_refunded"] = delivered["refund_gmv_abs"] > 0

    # 8. Merge stores & rider cost
    delivered = delivered.merge(stores[["store_id", "night_enabled"]], on="store_id", how="left")
    delivered["hour_ist"] = delivered["created_at_ist"].dt.hour
    delivered["hour_band"] = delivered["hour_ist"].map(hour_band)
    delivered["date_ist"] = delivered["created_at_ist"].dt.normalize()
    delivered["is_night"] = delivered["hour_ist"].between(0, 3)
    delivered["period"] = np.where(delivered["is_night"], "Night", "Day")
    delivered["since_launch"] = delivered["created_at_ist"] >= LAUNCH_DT
    delivered["week_num"] = ((delivered["created_at_ist"] - START_DT).dt.days // 7) + 1
    delivered["on_time"] = delivered["delivered_minutes"] <= delivered["promised_minutes"]

    # Check if any orders outside expected 16 weeks
    assert delivered["week_num"].min() == 1 and delivered["week_num"].max() == 16, f"Unexpected week range: {delivered['week_num'].min()}..{delivered['week_num'].max()}"

    # Rider cost
    rider_map = cost_rider.set_index("hour")["rider_cost_per_order"].to_dict()
    delivered["rider_cost"] = delivered["hour_ist"].map(rider_map)

    # Financials (per cost_sheet.json)
    gm_rate = float(cost_sheet["gross_margin_on_goods"])
    pkg_cost = float(cost_sheet["packaging_cost_per_order"])
    store_night_cost = float(cost_sheet["night_store_cost_per_store_per_night_inr"])

    delivered["packaging_cost"] = pkg_cost
    # Net revenue = 22% of (GMV - discount) + delivery fee
    delivered["net_revenue"] = gm_rate * (delivered["gmv"] - delivered["discount"]) + delivered["delivery_fee"]
    # Note: Also compute net revenue excluding refunds for sensitivity check
    delivered["net_gmv"] = delivered["gmv"] - delivered["refund_gmv_abs"]
    delivered["net_revenue_ex_refund"] = gm_rate * (delivered["gmv"] - delivered["refund_gmv_abs"] - delivered["discount"]) + delivered["delivery_fee"]

    # Allocate night store cost across night orders in that store-night (only since launch)
    night_sl_mask = delivered["since_launch"] & delivered["is_night"]
    sn_counts = (
        delivered.loc[night_sl_mask]
        .groupby(["store_id", "date_ist"])["order_id"]
        .transform("count")
    )
    delivered["night_store_cost_alloc"] = 0.0
    delivered.loc[night_sl_mask, "night_store_cost_alloc"] = store_night_cost / sn_counts

    delivered["cm_before_store"] = delivered["net_revenue"] - delivered["rider_cost"] - delivered["packaging_cost"]
    delivered["cm_after_store"] = delivered["cm_before_store"] - delivered["night_store_cost_alloc"]

    # Count total store-nights since launch (including store-nights with 0 orders)
    night_stores = stores.loc[stores["night_enabled"], "store_id"].unique()
    n_days_since_launch = int((delivered.loc[delivered["since_launch"], "date_ist"].max() - LAUNCH_DT).days) + 1
    total_store_nights = len(night_stores) * n_days_since_launch
    active_store_nights = int(delivered.loc[night_sl_mask, ["store_id", "date_ist"]].drop_duplicates().shape[0])
    zero_order_store_nights = total_store_nights - active_store_nights
    total_night_store_cost = total_store_nights * store_night_cost

    audit["night_enabled_stores"] = int(len(night_stores))
    audit["days_since_launch"] = n_days_since_launch
    audit["total_store_nights"] = int(total_store_nights)
    audit["active_store_nights"] = int(active_store_nights)
    audit["zero_order_store_nights"] = int(zero_order_store_nights)
    audit["total_night_store_cost_inr"] = float(total_night_store_cost)

    return delivered, refunded, cancelled, audit


def compute_12_questions(delivered: pd.DataFrame, exp: pd.DataFrame, stores: pd.DataFrame, cost_sheet: dict, audit: dict):
    sl = delivered[delivered["since_launch"]].copy()
    sl_exp = sl.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")

    night = sl[sl["is_night"]]
    day = sl[~sl["is_night"]]

    store_night_cost = float(cost_sheet["night_store_cost_per_store_per_night_inr"])
    n_days = audit["days_since_launch"]
    n_night_stores = audit["night_enabled_stores"]
    total_night_store_cost = n_night_stores * n_days * store_night_cost

    # Q1: Delivered orders (all 16 weeks)
    q1 = int(len(delivered))

    # Q2: Net GMV by city since launch, ranked
    q2_df = (
        sl.groupby("city_clean", as_index=False)
        .agg(orders=("order_id", "count"), gmv=("gmv", "sum"), refunds=("refund_gmv_abs", "sum"), net_gmv=("net_gmv", "sum"))
        .sort_values("net_gmv", ascending=False)
        .reset_index(drop=True)
    )
    q2_df["rank"] = np.arange(1, len(q2_df) + 1)

    # Q3: Share of orders since launch that are night orders (%)
    q3_pct = 100.0 * len(night) / len(sl)

    # Q4: AOV (GMV) of night and day orders since launch
    q4_night_aov = float(night["gmv"].mean())
    q4_day_aov = float(day["gmv"].mean())

    # Q5: On-time % for night and day orders since launch
    q5_night_ot = 100.0 * float(night["on_time"].mean())
    q5_day_ot = 100.0 * float(day["on_time"].mean())

    # Q6: Contribution margin per order (night vs day, including zero-order store-nights!)
    night_cm_total = float(night["cm_before_store"].sum()) - total_night_store_cost
    q6_night_cm = night_cm_total / len(night)
    q6_day_cm = float(day["cm_before_store"].mean())
    # Also sensitivity: net revenue excluding refunded GMV
    night_cm_exref = (float(night["net_revenue_ex_refund"].sum() - night["rider_cost"].sum() - night["packaging_cost"].sum()) - total_night_store_cost) / len(night)
    day_cm_exref = float((day["net_revenue_ex_refund"] - day["rider_cost"] - day["packaging_cost"]).mean())

    # Q7: City with most negative CM per night order
    city_stores = stores[stores["night_enabled"]].groupby("city")["store_id"].count().to_dict()
    city_night_rows = []
    for city, g in night.groupby("city_clean"):
        sc = city_stores[city] * n_days * store_night_cost
        cm_tot = float(g["cm_before_store"].sum()) - sc
        city_night_rows.append({
            "city": city,
            "night_orders": int(len(g)),
            "gmv_per_order": round(float(g["gmv"].mean()), 2),
            "discount_per_order": round(float(g["discount"].mean()), 2),
            "delivery_fee_per_order": round(float(g["delivery_fee"].mean()), 2),
            "net_rev_per_order": round(float(g["net_revenue"].mean()), 2),
            "rider_cost_per_order": round(float(g["rider_cost"].mean()), 2),
            "pkg_cost_per_order": round(float(g["packaging_cost"].mean()), 2),
            "store_cost_total": round(sc, 2),
            "store_cost_per_order": round(sc / len(g), 2),
            "cm_before_store_per_order": round(float(g["cm_before_store"].mean()), 2),
            "cm_per_order": round(cm_tot / len(g), 2),
            "cm_total": round(cm_tot, 2),
            "on_time_pct": round(100.0 * float(g["on_time"].mean()), 2),
            "refund_rate_pct": round(100.0 * float(g["refund_gmv_abs"].sum() / g["gmv"].sum()), 2),
        })
    q7_df = pd.DataFrame(city_night_rows).sort_values("cm_per_order").reset_index(drop=True)

    # Q8: Night repeat rate (customers with >=2 night orders / customers with >=1 night order since launch)
    cust_night_orders = night.groupby("customer_id")["order_id"].count()
    q8_users_1plus = int(len(cust_night_orders))
    q8_users_2plus = int((cust_night_orders >= 2).sum())
    q8_repeat_pct = 100.0 * q8_users_2plus / q8_users_1plus

    # Q9: Refund rate (refunded GMV as % of GMV) for night and day since launch
    q9_night_ref = 100.0 * float(night["refund_gmv_abs"].sum() / night["gmv"].sum())
    q9_day_ref = 100.0 * float(day["refund_gmv_abs"].sum() / day["gmv"].sum())

    # Q10: Duplicate order rows removed
    q10 = audit["normalized_order_id_dups_removed"]

    # Q11: Raw rows with timestamps in UTC
    q11 = audit["utc_rows_raw"]

    # Q12: Experiment night orders per assigned user & % lift
    n_free = int((exp["experiment_group"] == "free_delivery").sum())
    n_ctrl = int((exp["experiment_group"] == "control").sum())
    night_exp = sl_exp[sl_exp["is_night"]]
    ord_free = int((night_exp["experiment_group"] == "free_delivery").sum())
    ord_ctrl = int((night_exp["experiment_group"] == "control").sum())
    rate_free = ord_free / n_free
    rate_ctrl = ord_ctrl / n_ctrl
    lift_pct = 100.0 * (rate_free - rate_ctrl) / rate_ctrl

    questions = {
        "q1_delivered_orders_all_16w": q1,
        "q2_net_gmv_by_city_since_launch": q2_df.to_dict(orient="records"),
        "q3_night_order_share_pct": round(q3_pct, 2),
        "q3_night_orders": int(len(night)),
        "q3_total_orders_since_launch": int(len(sl)),
        "q4_night_aov": round(q4_night_aov, 2),
        "q4_day_aov": round(q4_day_aov, 2),
        "q5_night_on_time_pct": round(q5_night_ot, 2),
        "q5_day_on_time_pct": round(q5_day_ot, 2),
        "q6_night_cm_per_order": round(q6_night_cm, 2),
        "q6_day_cm_per_order": round(q6_day_cm, 2),
        "q6_night_cm_total": round(night_cm_total, 2),
        "q6_day_cm_total": round(float(day["cm_before_store"].sum()), 2),
        "q6_night_cm_before_store": round(float(night["cm_before_store"].mean()), 2),
        "q6_night_store_cost_per_order_exact": round(total_night_store_cost / len(night), 2),
        "q6_night_cm_ex_refund_sensitivity": round(night_cm_exref, 2),
        "q6_day_cm_ex_refund_sensitivity": round(day_cm_exref, 2),
        "q7_most_negative_city": q7_df.iloc[0]["city"],
        "q7_city_night_breakdown": q7_df.to_dict(orient="records"),
        "q8_night_repeat_rate_pct": round(q8_repeat_pct, 2),
        "q8_night_customers_1plus": q8_users_1plus,
        "q8_night_customers_2plus": q8_users_2plus,
        "q9_night_refund_rate_pct": round(q9_night_ref, 2),
        "q9_day_refund_rate_pct": round(q9_day_ref, 2),
        "q10_duplicate_rows_removed": q10,
        "q11_raw_utc_rows": q11,
        "q12_free_delivery_users": n_free,
        "q12_control_users": n_ctrl,
        "q12_free_delivery_night_orders": ord_free,
        "q12_control_night_orders": ord_ctrl,
        "q12_free_delivery_per_user": round(rate_free, 4),
        "q12_control_per_user": round(rate_ctrl, 4),
        "q12_lift_pct": round(lift_pct, 2),
    }
    return questions, q2_df, q7_df


def compute_unit_economics(delivered: pd.DataFrame, stores: pd.DataFrame, cost_sheet: dict, audit: dict):
    sl = delivered[delivered["since_launch"]].copy()
    store_night_cost = float(cost_sheet["night_store_cost_per_store_per_night_inr"])
    n_days = audit["days_since_launch"]
    n_night_stores = audit["night_enabled_stores"]
    total_night_store_cost = n_night_stores * n_days * store_night_cost

    # By hour band
    hb_rows = []
    for hb in HOUR_BAND_ORDER:
        g = sl[sl["hour_band"] == hb]
        if len(g) == 0:
            continue
        sc_tot = total_night_store_cost if hb == "00-04 Night" else 0.0
        cm_tot = float(g["cm_before_store"].sum()) - sc_tot
        hb_rows.append({
            "hour_band": hb,
            "orders": int(len(g)),
            "gmv_per_order": round(float(g["gmv"].mean()), 2),
            "discount_per_order": round(float(g["discount"].mean()), 2),
            "delivery_fee_per_order": round(float(g["delivery_fee"].mean()), 2),
            "net_rev_per_order": round(float(g["net_revenue"].mean()), 2),
            "rider_cost_per_order": round(float(g["rider_cost"].mean()), 2),
            "pkg_cost_per_order": round(float(g["packaging_cost"].mean()), 2),
            "store_cost_per_order": round(sc_tot / len(g), 2),
            "cm_per_order": round(cm_tot / len(g), 2),
            "cm_total": round(cm_tot, 2),
            "on_time_pct": round(100.0 * float(g["on_time"].mean()), 2),
            "refund_rate_pct": round(100.0 * float(g["refund_gmv_abs"].sum() / g["gmv"].sum()), 2),
        })
    hb_df = pd.DataFrame(hb_rows)

    # By individual hour (0-23)
    hr_rows = []
    for h in range(24):
        g = sl[sl["hour_ist"] == h]
        if len(g) == 0:
            continue
        sc_tot = (total_night_store_cost / 4.0) if 0 <= h <= 3 else 0.0
        cm_tot = float(g["cm_before_store"].sum()) - sc_tot
        hr_rows.append({
            "hour": h,
            "orders": int(len(g)),
            "gmv_per_order": round(float(g["gmv"].mean()), 2),
            "net_rev_per_order": round(float(g["net_revenue"].mean()), 2),
            "rider_cost_per_order": round(float(g["rider_cost"].mean()), 2),
            "cm_before_store": round(float(g["cm_before_store"].mean()), 2),
            "cm_per_order": round(cm_tot / len(g), 2),
            "on_time_pct": round(100.0 * float(g["on_time"].mean()), 2),
        })
    hr_df = pd.DataFrame(hr_rows)

    # City x Period (Night vs Day)
    city_stores = stores[stores["night_enabled"]].groupby("city")["store_id"].count().to_dict()
    cp_rows = []
    for city in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
        for period in ["Night", "Day"]:
            g = sl[(sl["city_clean"] == city) & (sl["period"] == period)]
            sc_tot = (city_stores[city] * n_days * store_night_cost) if period == "Night" else 0.0
            cm_tot = float(g["cm_before_store"].sum()) - sc_tot
            cp_rows.append({
                "city": city,
                "period": period,
                "orders": int(len(g)),
                "gmv": round(float(g["gmv"].sum()), 2),
                "net_gmv": round(float(g["net_gmv"].sum()), 2),
                "aov": round(float(g["gmv"].mean()), 2),
                "discount_per_order": round(float(g["discount"].mean()), 2),
                "delivery_fee_per_order": round(float(g["delivery_fee"].mean()), 2),
                "net_rev_per_order": round(float(g["net_revenue"].mean()), 2),
                "rider_cost_per_order": round(float(g["rider_cost"].mean()), 2),
                "pkg_cost_per_order": round(float(g["packaging_cost"].mean()), 2),
                "store_cost_per_order": round(sc_tot / len(g), 2),
                "cm_per_order": round(cm_tot / len(g), 2),
                "cm_total": round(cm_tot, 2),
                "on_time_pct": round(100.0 * float(g["on_time"].mean()), 2),
                "refund_rate_pct": round(100.0 * float(g["refund_gmv_abs"].sum() / g["gmv"].sum()), 2),
            })
    cp_df = pd.DataFrame(cp_rows)

    return hb_df, hr_df, cp_df


def compute_experiment(delivered: pd.DataFrame, customers: pd.DataFrame, exp: pd.DataFrame):
    # Merge user-level frame
    users = customers.merge(exp, on="customer_id", how="inner")
    users["signup_date"] = pd.to_datetime(users["signup_date"])
    users["signup_month"] = users["signup_date"].dt.to_period("M").astype(str)

    # 1. Sample Ratio Mismatch (SRM) check (expected 50/50)
    n_free = int((users["experiment_group"] == "free_delivery").sum())
    n_ctrl = int((users["experiment_group"] == "control").sum())
    srm_chi2, srm_p = stats.chisquare([n_free, n_ctrl], f_exp=[len(users) / 2, len(users) / 2])

    # 2. City balance check
    city_ct = pd.crosstab(users["city"], users["experiment_group"])
    city_chi2, city_p, _, _ = stats.chi2_contingency(city_ct)

    # 3. Pre-launch activity balance (Weeks 1-8)
    pre = delivered[~delivered["since_launch"]]
    pre_user = pre.groupby("customer_id").agg(pre_orders=("order_id", "count"), pre_gmv=("gmv", "sum")).reset_index()
    users = users.merge(pre_user, on="customer_id", how="left")
    users["pre_orders"] = users["pre_orders"].fillna(0)
    users["pre_gmv"] = users["pre_gmv"].fillna(0.0)

    def welch_summary(col_data_f, col_data_c):
        mf, mc = float(col_data_f.mean()), float(col_data_c.mean())
        diff = mf - mc
        sf, sc = float(col_data_f.var(ddof=1)), float(col_data_c.var(ddof=1))
        nf, nc = len(col_data_f), len(col_data_c)
        se = np.sqrt(sf / nf + sc / nc)
        t_stat, p_val = stats.ttest_ind(col_data_f, col_data_c, equal_var=False)
        ci_low, ci_high = diff - 1.96 * se, diff + 1.96 * se
        lift = 100.0 * diff / mc if mc != 0 else np.nan
        return {
            "free_mean": round(mf, 4),
            "control_mean": round(mc, 4),
            "diff": round(diff, 4),
            "ci_low": round(ci_low, 4),
            "ci_high": round(ci_high, 4),
            "rel_lift_pct": round(float(lift), 2),
            "t_stat": round(float(t_stat), 3),
            "p_value": float(p_val),
        }

    f_mask = users["experiment_group"] == "free_delivery"
    c_mask = users["experiment_group"] == "control"

    pre_orders_bal = welch_summary(users.loc[f_mask, "pre_orders"], users.loc[c_mask, "pre_orders"])
    pre_gmv_bal = welch_summary(users.loc[f_mask, "pre_gmv"], users.loc[c_mask, "pre_gmv"])

    # 4. Post-launch night metrics (Weeks 9-16)
    sl_night = delivered[delivered["since_launch"] & delivered["is_night"]].copy()
    post_night_user = sl_night.groupby("customer_id").agg(
        night_orders=("order_id", "count"),
        night_gmv=("gmv", "sum"),
        night_net_rev=("net_revenue", "sum"),
        night_cm_before_store=("cm_before_store", "sum"),
        night_delivery_fee=("delivery_fee", "sum"),
        night_discount=("discount", "sum"),
    ).reset_index()

    users = users.merge(post_night_user, on="customer_id", how="left")
    for c in ["night_orders", "night_gmv", "night_net_rev", "night_cm_before_store", "night_delivery_fee", "night_discount"]:
        users[c] = users[c].fillna(0.0)
    users["night_converted"] = (users["night_orders"] >= 1).astype(int)

    # Order-level AOV & CM (among night orders)
    sl_night_exp = sl_night.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")
    nf_ord = sl_night_exp["experiment_group"] == "free_delivery"
    nc_ord = sl_night_exp["experiment_group"] == "control"

    # Frequency among converters
    conv_users = users[users["night_converted"] == 1]
    cf = conv_users["experiment_group"] == "free_delivery"
    cc = conv_users["experiment_group"] == "control"

    metrics = {
        "night_conversion_rate": welch_summary(users.loc[f_mask, "night_converted"], users.loc[c_mask, "night_converted"]),
        "night_orders_per_user": welch_summary(users.loc[f_mask, "night_orders"], users.loc[c_mask, "night_orders"]),
        "night_orders_per_buyer": welch_summary(conv_users.loc[cf, "night_orders"], conv_users.loc[cc, "night_orders"]),
        "night_gmv_per_user": welch_summary(users.loc[f_mask, "night_gmv"], users.loc[c_mask, "night_gmv"]),
        "night_aov_per_order": welch_summary(sl_night_exp.loc[nf_ord, "gmv"], sl_night_exp.loc[nc_ord, "gmv"]),
        "night_delivery_fee_per_order": welch_summary(sl_night_exp.loc[nf_ord, "delivery_fee"], sl_night_exp.loc[nc_ord, "delivery_fee"]),
        "night_cm_before_store_per_order": welch_summary(sl_night_exp.loc[nf_ord, "cm_before_store"], sl_night_exp.loc[nc_ord, "cm_before_store"]),
        "night_cm_before_store_per_user": welch_summary(users.loc[f_mask, "night_cm_before_store"], users.loc[c_mask, "night_cm_before_store"]),
    }

    # Check if free_delivery actually waived delivery fee on all night orders
    fee_check = sl_night_exp.groupby("experiment_group")["delivery_fee"].value_counts().unstack(fill_value=0).to_dict()

    # 5. Novelty effect check (week-by-week lift in night orders/user, Weeks 9-16)
    novelty_rows = []
    for wk in range(9, 17):
        w_night = sl_night_exp[sl_night_exp["week_num"] == wk]
        f_cnt = int((w_night["experiment_group"] == "free_delivery").sum())
        c_cnt = int((w_night["experiment_group"] == "control").sum())
        rf = f_cnt / n_free
        rc = c_cnt / n_ctrl
        lift = 100.0 * (rf - rc) / rc if rc > 0 else 0.0
        # Variance of user-level counts in week
        fu = w_night[w_night["experiment_group"] == "free_delivery"].groupby("customer_id")["order_id"].count().reindex(users.loc[f_mask, "customer_id"], fill_value=0)
        cu = w_night[w_night["experiment_group"] == "control"].groupby("customer_id")["order_id"].count().reindex(users.loc[c_mask, "customer_id"], fill_value=0)
        res = welch_summary(fu, cu)
        novelty_rows.append({
            "week": wk,
            "week_label": f"W{wk} (post+{wk-8})",
            "free_orders": f_cnt,
            "control_orders": c_cnt,
            "free_per_user": round(rf, 4),
            "control_per_user": round(rc, 4),
            "lift_pct": round(lift, 2),
            "ci_low_diff": res["ci_low"],
            "ci_high_diff": res["ci_high"],
            "p_value": res["p_value"],
            "free_aov": round(float(w_night.loc[w_night["experiment_group"] == "free_delivery", "gmv"].mean()), 2),
            "control_aov": round(float(w_night.loc[w_night["experiment_group"] == "control", "gmv"].mean()), 2),
        })
    novelty_df = pd.DataFrame(novelty_rows)

    exp_summary = {
        "n_free_delivery": n_free,
        "n_control": n_ctrl,
        "srm_chi2": round(float(srm_chi2), 4),
        "srm_p_value": round(float(srm_p), 4),
        "city_balance_chi2": round(float(city_chi2), 4),
        "city_balance_p_value": round(float(city_p), 4),
        "pre_orders_balance": pre_orders_bal,
        "pre_gmv_balance": pre_gmv_bal,
        "fee_check": {str(k): {str(kk): int(vv) for kk, vv in v.items()} for k, v in fee_check.items()},
        "metrics": metrics,
        "novelty_by_week": novelty_rows,
    }
    return exp_summary, novelty_df, users


def compute_bonus(delivered: pd.DataFrame, customers: pd.DataFrame, exp: pd.DataFrame):
    # Bonus 1: Do night users order more during the day too? (Pre/Post DiD!)
    night_users = set(delivered[delivered["since_launch"] & delivered["is_night"]]["customer_id"].unique())
    day_pre = delivered[~delivered["since_launch"] & ~delivered["is_night"]].groupby("customer_id").agg(
        day_orders_pre=("order_id", "count"), day_gmv_pre=("gmv", "sum")
    ).reset_index()
    day_post = delivered[delivered["since_launch"] & ~delivered["is_night"]].groupby("customer_id").agg(
        day_orders_post=("order_id", "count"), day_gmv_post=("gmv", "sum")
    ).reset_index()

    u = customers[["customer_id", "city"]].merge(day_pre, on="customer_id", how="left").merge(day_post, on="customer_id", how="left")
    for c in ["day_orders_pre", "day_gmv_pre", "day_orders_post", "day_gmv_post"]:
        u[c] = u[c].fillna(0.0)
    u["is_night_user"] = u["customer_id"].isin(night_users)
    u["day_orders_diff"] = u["day_orders_post"] - u["day_orders_pre"]
    u["day_gmv_diff"] = u["day_gmv_post"] - u["day_gmv_pre"]

    nu = u[u["is_night_user"]]
    du = u[~u["is_night_user"]]
    did_ord = float(nu["day_orders_diff"].mean() - du["day_orders_diff"].mean())
    did_t, did_p = stats.ttest_ind(nu["day_orders_diff"], du["day_orders_diff"], equal_var=False)
    did_gmv = float(nu["day_gmv_diff"].mean() - du["day_gmv_diff"].mean())
    did_gmv_t, did_gmv_p = stats.ttest_ind(nu["day_gmv_diff"], du["day_gmv_diff"], equal_var=False)

    # Also check via randomized experiment! (Intent-to-treat on day orders — eliminates selection bias!)
    u_exp = u.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")
    f_m = u_exp["experiment_group"] == "free_delivery"
    c_m = u_exp["experiment_group"] == "control"
    itt_day_t, itt_day_p = stats.ttest_ind(u_exp.loc[f_m, "day_orders_post"], u_exp.loc[c_m, "day_orders_post"], equal_var=False)

    halo = {
        "night_users_count": int(len(nu)),
        "day_only_users_count": int(len(du)),
        "night_user_day_orders_pre": round(float(nu["day_orders_pre"].mean()), 4),
        "night_user_day_orders_post": round(float(nu["day_orders_post"].mean()), 4),
        "day_only_day_orders_pre": round(float(du["day_orders_pre"].mean()), 4),
        "day_only_day_orders_post": round(float(du["day_orders_post"].mean()), 4),
        "did_day_orders_per_user": round(did_ord, 4),
        "did_day_orders_p_value": float(did_p),
        "did_day_gmv_per_user": round(did_gmv, 2),
        "did_day_gmv_p_value": float(did_gmv_p),
        "itt_free_delivery_day_orders_post": round(float(u_exp.loc[f_m, "day_orders_post"].mean()), 4),
        "itt_control_day_orders_post": round(float(u_exp.loc[c_m, "day_orders_post"].mean()), 4),
        "itt_day_orders_p_value": float(itt_day_p),
    }

    # Bonus 2: 4-week night demand forecast (daily model with linear trend + day-of-week seasonality)
    daily_night = (
        delivered[delivered["since_launch"] & delivered["is_night"]]
        .groupby("date_ist")
        .size()
        .reset_index(name="night_orders")
        .sort_values("date_ist")
        .reset_index(drop=True)
    )
    daily_night["t"] = np.arange(len(daily_night))
    daily_night["dow"] = daily_night["date_ist"].dt.dayofweek
    dow_dummies = pd.get_dummies(daily_night["dow"], prefix="dow", drop_first=True, dtype=float)
    X = pd.concat([pd.Series(1.0, index=daily_night.index, name="const"), daily_night[["t"]], dow_dummies], axis=1)
    y = daily_night["night_orders"].values.astype(float)

    # Backtest on last 14 days
    X_tr, X_te = X.iloc[:-14].values, X.iloc[-14:].values
    y_tr, y_te = y[:-14], y[-14:]
    beta_bt, _, _, _ = np.linalg.lstsq(X_tr, y_tr, rcond=None)
    pred_te = X_te @ beta_bt
    bt_mae = float(np.mean(np.abs(y_te - pred_te)))
    bt_mape = float(np.mean(np.abs((y_te - pred_te) / y_te)) * 100.0)

    # Fit full 56 days and forecast next 28 days (Weeks 17-20)
    beta, _, _, _ = np.linalg.lstsq(X.values, y, rcond=None)
    resid = y - X.values @ beta
    resid_std = float(np.std(resid, ddof=X.shape[1]))

    last_date = daily_night["date_ist"].max()
    fut_dates = pd.date_range(last_date + pd.Timedelta(days=1), periods=28, freq="D")
    fut_df = pd.DataFrame({"date_ist": fut_dates, "t": np.arange(len(daily_night), len(daily_night) + 28)})
    fut_df["dow"] = fut_df["date_ist"].dt.dayofweek
    fut_dummies = pd.get_dummies(fut_df["dow"], prefix="dow", drop_first=True, dtype=float).reindex(columns=dow_dummies.columns, fill_value=0.0)
    X_fut = pd.concat([pd.Series(1.0, index=fut_df.index, name="const"), fut_df[["t"]], fut_dummies], axis=1).values
    fut_df["forecast"] = X_fut @ beta
    fut_df["ci_low"] = np.maximum(0, fut_df["forecast"] - 1.96 * resid_std)
    fut_df["ci_high"] = fut_df["forecast"] + 1.96 * resid_std
    fut_df["week_num"] = 17 + (np.arange(28) // 7)

    wk_forecast = fut_df.groupby("week_num", as_index=False).agg(
        orders_forecast=("forecast", "sum"),
        ci_low=("ci_low", "sum"),
        ci_high=("ci_high", "sum"),
    )
    wk_hist = (
        delivered[delivered["since_launch"] & delivered["is_night"]]
        .groupby("week_num", as_index=False)["order_id"]
        .count()
        .rename(columns={"order_id": "night_orders"})
    )

    forecast_summary = {
        "model": "OLS with linear trend + day-of-week seasonality (fitted on 56 post-launch days)",
        "daily_trend_slope": round(float(beta[1]), 3),
        "backtest_14d_mae": round(bt_mae, 2),
        "backtest_14d_mape_pct": round(bt_mape, 2),
        "total_next_4w_orders": round(float(fut_df["forecast"].sum()), 0),
        "total_next_4w_ci_low": round(float(fut_df["ci_low"].sum()), 0),
        "total_next_4w_ci_high": round(float(fut_df["ci_high"].sum()), 0),
        "weekly_forecast": wk_forecast.round(0).to_dict(orient="records"),
        "weekly_history": wk_hist.to_dict(orient="records"),
    }

    return halo, forecast_summary, daily_night, fut_df


def save_dashboard_data(delivered: pd.DataFrame, exp: pd.DataFrame):
    sl = delivered[delivered["since_launch"]].merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")
    # Compact pre-aggregated cube for fast Streamlit filtering (no 36MB CSV needed in repo!)
    agg = (
        sl.groupby(["city_clean", "hour_band", "week_num", "experiment_group", "is_night"], as_index=False)
        .agg(
            orders=("order_id", "count"),
            unique_customers=("customer_id", "nunique"),
            gmv=("gmv", "sum"),
            refund_gmv=("refund_gmv_abs", "sum"),
            discount=("discount", "sum"),
            delivery_fee=("delivery_fee", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            night_store_cost_alloc=("night_store_cost_alloc", "sum"),
            cm_before_store=("cm_before_store", "sum"),
            cm_after_store=("cm_after_store", "sum"),
            on_time_orders=("on_time", "sum"),
            delivered_minutes_sum=("delivered_minutes", "sum"),
        )
    )
    agg.to_csv(DASH_DATA_DIR / "orders_cube.csv", index=False)

    # Repeat customer counts by city x week_num x experiment_group x is_night for repeat rate
    # Plus user-level night order counts for overall repeat rate filtering
    user_night = (
        sl[sl["is_night"]]
        .groupby(["city_clean", "experiment_group", "customer_id"], as_index=False)
        .agg(night_orders=("order_id", "count"))
    )
    rep_summary = (
        user_night.groupby(["city_clean", "experiment_group"], as_index=False)
        .agg(
            users_1plus=("customer_id", "nunique"),
            users_2plus=("night_orders", lambda s: int((s >= 2).sum())),
        )
    )
    rep_summary.to_csv(DASH_DATA_DIR / "repeat_summary.csv", index=False)

    # Assigned user counts by city x experiment_group
    cust_raw = pd.read_csv(DATA_DIR / "customers.csv").merge(exp[["customer_id", "experiment_group"]], on="customer_id")
    assigned = cust_raw.groupby(["city", "experiment_group"], as_index=False)["customer_id"].count().rename(columns={"customer_id": "assigned_users"})
    assigned.to_csv(DASH_DATA_DIR / "assigned_users.csv", index=False)


def generate_charts(hb_df, cp_df, novelty_df, daily_night, fut_df, halo):
    # 1. Unit Economics by Hour Band
    fig, ax = plt.subplots(figsize=(9, 4.4), dpi=160)
    x = np.arange(len(hb_df))
    colors = [COLORS["rose"] if v < 0 else COLORS["teal"] for v in hb_df["cm_per_order"]]
    bars = ax.bar(x, hb_df["cm_per_order"], color=colors, width=0.62, edgecolor="none")
    ax.axhline(0, color=COLORS["navy"], linewidth=1.0)
    for bar, v in zip(bars, hb_df["cm_per_order"]):
        offset = 3 if v >= 0 else -4
        va = "bottom" if v >= 0 else "top"
        ax.text(bar.get_x() + bar.get_width() / 2, v + offset, f"₹{v:.1f}", ha="center", va=va, fontsize=9, fontweight="bold", color=COLORS["navy"])
    ax.set_xticks(x)
    ax.set_xticklabels(hb_df["hour_band"], fontsize=8.5, rotation=12, ha="right")
    ax.set_ylabel("Contribution Margin per Order (₹)", fontsize=9.5, fontweight="bold")
    ax.set_title("Contribution Margin per Order by Hour Band (Since Launch)", fontsize=11.5, fontweight="bold", pad=12, color=COLORS["navy"])
    ax.grid(axis="y", linestyle="--", alpha=0.6)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(ASSETS_DIR / "cm_by_hour_band.png", bbox_inches="tight")
    plt.close(fig)

    # 2. Night vs Day CM per Order by City
    cities = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
    night_cm = [cp_df[(cp_df["city"] == c) & (cp_df["period"] == "Night")]["cm_per_order"].values[0] for c in cities]
    day_cm = [cp_df[(cp_df["city"] == c) & (cp_df["period"] == "Day")]["cm_per_order"].values[0] for c in cities]
    fig, ax = plt.subplots(figsize=(8.6, 4.3), dpi=160)
    x = np.arange(len(cities))
    w = 0.35
    b1 = ax.bar(x - w / 2, night_cm, w, label="Night (00-04 IST)", color=COLORS["rose"])
    b2 = ax.bar(x + w / 2, day_cm, w, label="Day (04-24 IST)", color=COLORS["indigo"])
    ax.axhline(0, color=COLORS["navy"], linewidth=1.0)
    for bars, col in [(b1, night_cm), (b2, day_cm)]:
        for bar, v in zip(bars, col):
            ax.text(bar.get_x() + bar.get_width() / 2, v + (3 if v >= 0 else -4), f"₹{v:.1f}", ha="center", va="bottom" if v >= 0 else "top", fontsize=8.5, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(cities, fontsize=9.5, fontweight="bold")
    ax.set_ylabel("Contribution Margin per Order (₹)", fontsize=9.5, fontweight="bold")
    ax.set_title("Night vs Day Contribution Margin per Order by City (incl. Night Store Cost)", fontsize=11, fontweight="bold", pad=12, color=COLORS["navy"])
    ax.legend(frameon=False, fontsize=9)
    ax.grid(axis="y", linestyle="--", alpha=0.6)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(ASSETS_DIR / "cm_by_city.png", bbox_inches="tight")
    plt.close(fig)

    # 3. Experiment Novelty Effect Over Weeks
    fig, ax = plt.subplots(figsize=(8.8, 4.2), dpi=160)
    wks = novelty_df["week_label"].tolist()
    x = np.arange(len(wks))
    ax.plot(x, novelty_df["lift_pct"], marker="o", linewidth=2.4, markersize=7, color=COLORS["indigo"], label="Night orders/user % lift")
    ax.axhline(0, color=COLORS["slate"], linewidth=0.9, linestyle="--")
    for xi, yi in zip(x, novelty_df["lift_pct"]):
        ax.text(xi, yi + 1.8, f"{yi:.1f}%", ha="center", va="bottom", fontsize=8.5, fontweight="bold", color=COLORS["navy"])
    ax.set_xticks(x)
    ax.set_xticklabels(wks, fontsize=8.5, rotation=15, ha="right")
    ax.set_ylabel("Lift: Free Delivery vs Control (%)", fontsize=9.5, fontweight="bold")
    ax.set_title("Experiment Novelty Check: Weekly Lift in Night Orders per User", fontsize=11, fontweight="bold", pad=12, color=COLORS["navy"])
    ax.yaxis.set_major_formatter(mtick.PercentFormatter())
    ax.grid(axis="y", linestyle="--", alpha=0.6)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()
    fig.savefig(ASSETS_DIR / "experiment_novelty.png", bbox_inches="tight")
    plt.close(fig)

    # 4. 4-Week Night Demand Forecast
    fig, ax = plt.subplots(figsize=(9.2, 4.2), dpi=160)
    ax.plot(daily_night["date_ist"], daily_night["night_orders"], color=COLORS["indigo"], linewidth=1.6, label="Actual Night Orders")
    ax.plot(fut_df["date_ist"], fut_df["forecast"], color=COLORS["teal"], linewidth=2.2, linestyle="--", label="4-Week Forecast")
    ax.fill_between(fut_df["date_ist"], fut_df["ci_low"], fut_df["ci_high"], color=COLORS["teal"], alpha=0.18, label="95% Prediction Interval")
    ax.axvline(daily_night["date_ist"].max(), color=COLORS["slate"], linestyle=":", linewidth=1.2)
    ax.set_ylabel("Night Orders per Day", fontsize=9.5, fontweight="bold")
    ax.set_title("Night Demand History & 4-Week Forecast (Weeks 17-20)", fontsize=11, fontweight="bold", pad=12, color=COLORS["navy"])
    ax.legend(frameon=False, fontsize=8.5)
    ax.grid(axis="y", linestyle="--", alpha=0.6)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(ASSETS_DIR / "night_demand_forecast.png", bbox_inches="tight")
    plt.close(fig)

    # 5. Margin Waterfall (Night vs Day average order)
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 4.2), dpi=160, sharey=False)
    for ax, period, title in [(axes[0], "Night", "Night Order Unit Economics (₹/order)"), (axes[1], "Day", "Day Order Unit Economics (₹/order)")]:
        sub = cp_df[cp_df["period"] == period]
        tot_ord = sub["orders"].sum()
        net_rev = (sub["net_rev_per_order"] * sub["orders"]).sum() / tot_ord
        rider = -(sub["rider_cost_per_order"] * sub["orders"]).sum() / tot_ord
        pkg = -(sub["pkg_cost_per_order"] * sub["orders"]).sum() / tot_ord
        store = -(sub["store_cost_per_order"] * sub["orders"]).sum() / tot_ord
        cm = net_rev + rider + pkg + store

        labels = ["Net Rev\n(after disc)", "Rider\nCost", "Packaging", "Night Store\nCost", "Contribution\nMargin"]
        vals = [net_rev, rider, pkg, store, cm]
        bottoms = [0, net_rev + rider, net_rev + rider + pkg, net_rev + rider + pkg + store, 0]
        heights = [net_rev, -rider, -pkg, -store, abs(cm)]
        cols = [COLORS["teal"], COLORS["amber"], COLORS["slate"], COLORS["rose"], COLORS["rose"] if cm < 0 else COLORS["indigo"]]
        for i, (lbl, val, b, h, c) in enumerate(zip(labels, vals, bottoms, heights, cols)):
            yb = min(0, cm) if (i == 4 and cm < 0) else b
            ax.bar(i, h, bottom=yb, color=c, width=0.6)
            y_text = (yb + h + 2) if val >= 0 else (yb - 2)
            ax.text(i, y_text, f"₹{val:.1f}", ha="center", va="bottom" if val >= 0 else "top", fontsize=8, fontweight="bold")
        ax.axhline(0, color=COLORS["navy"], linewidth=0.9)
        ax.set_xticks(range(len(labels)))
        ax.set_xticklabels(labels, fontsize=7.5)
        ax.set_title(title, fontsize=10, fontweight="bold", color=COLORS["navy"])
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.grid(axis="y", linestyle="--", alpha=0.5)
        ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(ASSETS_DIR / "margin_waterfall.png", bbox_inches="tight")
    plt.close(fig)


def main():
    print("Loading raw data...")
    orders, customers, stores, riders, exp, cost_rider, cost_sheet = load_raw()

    print("Cleaning orders & auditing data quality...")
    delivered, refunded, cancelled, audit = clean_orders(orders, stores, cost_rider, cost_sheet)

    print("Computing 12 business questions...")
    questions, q2_df, q7_df = compute_12_questions(delivered, exp, stores, cost_sheet, audit)

    print("Computing unit economics...")
    hb_df, hr_df, cp_df = compute_unit_economics(delivered, stores, cost_sheet, audit)

    print("Running experiment readout...")
    exp_summary, novelty_df, _ = compute_experiment(delivered, customers, exp)

    print("Running bonus analyses (day halo & 4-week forecast)...")
    halo, forecast_summary, daily_night, fut_df = compute_bonus(delivered, customers, exp)

    print("Saving compact dashboard data cube...")
    save_dashboard_data(delivered, exp)

    print("Generating charts...")
    generate_charts(hb_df, cp_df, novelty_df, daily_night, fut_df, halo)

    # Save structured JSON outputs
    full_output = {
        "audit": audit,
        "questions": questions,
        "unit_economics_hour_band": hb_df.to_dict(orient="records"),
        "unit_economics_hour": hr_df.to_dict(orient="records"),
        "unit_economics_city_period": cp_df.to_dict(orient="records"),
        "experiment": exp_summary,
        "bonus_day_halo": halo,
        "bonus_forecast": forecast_summary,
    }
    with open(OUT_DIR / "results.json", "w", encoding="utf-8") as f:
        json.dump(full_output, f, indent=2, default=str)

    # Save CSV tables
    q2_df.to_csv(OUT_DIR / "q2_net_gmv_by_city.csv", index=False)
    q7_df.to_csv(OUT_DIR / "q7_city_night_economics.csv", index=False)
    hb_df.to_csv(OUT_DIR / "unit_economics_hour_band.csv", index=False)
    cp_df.to_csv(OUT_DIR / "unit_economics_city_period.csv", index=False)
    novelty_df.to_csv(OUT_DIR / "experiment_novelty_weekly.csv", index=False)
    fut_df[["date_ist", "forecast", "ci_low", "ci_high", "week_num"]].to_csv(OUT_DIR / "forecast_4w_daily.csv", index=False)

    print("\n================ KEY RESULTS ================")
    print(json.dumps({
        "audit": {k: v for k, v in audit.items() if k != "dirty_city_variants"},
        "questions": {k: v for k, v in questions.items() if k not in ("q2_net_gmv_by_city_since_launch", "q7_city_night_breakdown")},
        "experiment_metrics": exp_summary["metrics"],
        "srm_p": exp_summary["srm_p_value"],
        "city_bal_p": exp_summary["city_balance_p_value"],
        "bonus_day_halo": halo,
        "bonus_forecast_summary": {k: v for k, v in forecast_summary.items() if k not in ("weekly_history",)},
    }, indent=2))
    print("\nQ2 Net GMV by City:\n", q2_df.to_string(index=False))
    print("\nQ7 Night Economics by City:\n", q7_df[["city", "night_orders", "gmv_per_order", "net_rev_per_order", "rider_cost_per_order", "store_cost_per_order", "cm_per_order", "cm_total"]].to_string(index=False))
    print("\nHour Band Unit Economics:\n", hb_df.to_string(index=False))
    print("\nNovelty Weekly:\n", novelty_df[["week_label", "free_per_user", "control_per_user", "lift_pct", "p_value"]].to_string(index=False))


if __name__ == "__main__":
    main()
