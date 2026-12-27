"""
Zippto Night Owl — Interactive Streamlit Dashboard
M5 Dashboard + Bonus "Ask the Data" Chat
Run locally: streamlit run app.py
"""
from __future__ import annotations

import json
from pathlib import Path
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent
CUBE = pd.read_csv(ROOT / "dashboard_data" / "orders_cube.csv")
REP = pd.read_csv(ROOT / "dashboard_data" / "repeat_summary.csv")
with open(ROOT / "outputs" / "results.json", "r", encoding="utf-8") as f:
    RES = json.load(f)
FC_DAILY = pd.read_csv(ROOT / "outputs" / "forecast_4w_daily.csv")

Q = RES["questions"]
EXP = RES["experiment"]
AUDIT = RES["audit"]
HALO = RES["bonus_day_halo"]
FC = RES["bonus_forecast"]

st.set_page_config(page_title="Zippto Night Owl Dashboard", layout="wide")
st.title("Zippto Night Owl — Are Late-Night Orders Making or Losing Money?")
st.caption("Cleaned data · 28 Sep – 22 Nov 2026 IST (Weeks 9–16) · India AI Open Round 2")

st.info(
    "**CFO Decision:** Keep Night Owl, **end the ₹25 free-delivery waiver immediately** "
    "(lift decayed from +36.6% in W9 to −0.03% in W16), and **consolidate Hyderabad & Gurugram** "
    "from 4 to 2 night hub stores each."
)

# Sidebar Filters
st.sidebar.header("Filters")
cities = st.sidebar.multiselect("City", sorted(CUBE["city_clean"].unique()), default=sorted(CUBE["city_clean"].unique()))
bands = st.sidebar.multiselect("Hour Band (IST)", ["00-04 Night", "06-12 Morning", "12-17 Afternoon", "17-22 Evening", "22-24 Late Evening"], default=["00-04 Night", "06-12 Morning", "12-17 Afternoon", "17-22 Evening", "22-24 Late Evening"])
wk_min, wk_max = st.sidebar.slider("Week Range (Post-Launch)", 9, 16, (9, 16))
groups = st.sidebar.multiselect("Experiment Group", ["free_delivery", "control"], default=["free_delivery", "control"])

df = CUBE[
    CUBE["city_clean"].isin(cities)
    & CUBE["hour_band"].isin(bands)
    & CUBE["week_num"].between(wk_min, wk_max)
    & CUBE["experiment_group"].isin(groups)
].copy()

rep_f = REP[REP["city_clean"].isin(cities) & REP["experiment_group"].isin(groups)]

tab1, tab2, tab3, tab4 = st.tabs(["Overview & Unit Economics", "Experiment & Novelty", "12 Questions & Quality", "Forecast & Ask the Data"])

with tab1:
    tot_ord = int(df["orders"].sum())
    tot_gmv = float(df["gmv"].sum())
    tot_cm = float(df["cm_after_store"].sum())
    aov = tot_gmv / tot_ord if tot_ord else 0
    cm_ord = tot_cm / tot_ord if tot_ord else 0
    ot = 100 * float(df["on_time_orders"].sum()) / tot_ord if tot_ord else 0
    u1, u2 = int(rep_f["users_1plus"].sum()), int(rep_f["users_2plus"].sum())
    rep_pct = 100 * u2 / u1 if u1 else 0

    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Orders", f"{tot_ord:,}")
    c2.metric("Gross GMV", f"₹{tot_gmv:,.0f}")
    c3.metric("AOV", f"₹{aov:,.2f}")
    c4.metric("CM / Order", f"₹{cm_ord:,.2f}")
    c5.metric("Night Repeat %", f"{rep_pct:.2f}%")
    c6.metric("On-Time %", f"{ot:.2f}%")

    col_a, col_b = st.columns(2)
    with col_a:
        hb = df.groupby("hour_band", as_index=False).agg(orders=("orders", "sum"), cm=("cm_after_store", "sum"))
        hb["cm_per_order"] = hb["cm"] / hb["orders"]
        fig = px.bar(hb, x="hour_band", y="cm_per_order", color=hb["cm_per_order"] < 0,
                     color_discrete_map={True: "#e11d48", False: "#0d9488"},
                     title="CM / Order by Hour Band (₹)")
        fig.update_layout(showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
    with col_b:
        cp = df.groupby(["city_clean", "is_night"], as_index=False).agg(orders=("orders", "sum"), cm=("cm_after_store", "sum"))
        cp["period"] = cp["is_night"].map({True: "Night", False: "Day"})
        cp["cm_per_order"] = cp["cm"] / cp["orders"]
        fig2 = px.bar(cp, x="city_clean", y="cm_per_order", color="period", barmode="group",
                      title="CM / Order by City: Night vs Day (₹)",
                      color_discrete_map={"Night": "#e11d48", "Day": "#4f46e5"})
        st.plotly_chart(fig2, use_container_width=True)

    st.subheader("Drill-Down Table (City × Hour Band)")
    drill = df.groupby(["city_clean", "hour_band"], as_index=False).agg(
        orders=("orders", "sum"), gmv=("gmv", "sum"), net_rev=("net_revenue", "sum"),
        cm_total=("cm_after_store", "sum"), on_time=("on_time_orders", "sum"), refund=("refund_gmv", "sum")
    )
    drill["aov"] = (drill["gmv"] / drill["orders"]).round(2)
    drill["cm_per_order"] = (drill["cm_total"] / drill["orders"]).round(2)
    drill["on_time_pct"] = (100 * drill["on_time"] / drill["orders"]).round(2)
    drill["refund_pct"] = (100 * drill["refund"] / drill["gmv"]).round(2)
    st.dataframe(drill[["city_clean", "hour_band", "orders", "aov", "cm_per_order", "cm_total", "on_time_pct", "refund_pct"]], use_container_width=True)

with tab2:
    nov = pd.DataFrame(EXP["novelty_by_week"])
    st.plotly_chart(px.line(nov, x="week_label", y="lift_pct", markers=True, text="lift_pct",
                            title="Novelty Decay: Weekly % Lift in Night Orders / User"), use_container_width=True)
    st.dataframe(pd.DataFrame.from_dict(EXP["metrics"], orient="index").reset_index().rename(columns={"index": "metric"}), use_container_width=True)

with tab3:
    st.subheader("12 Business Questions — Answers")
    st.json(Q)
    st.subheader("Data Quality Audit")
    st.json(AUDIT)

with tab4:
    st.subheader("4-Week Night Demand Forecast (W17–W20)")
    fig_fc = go.Figure()
    fig_fc.add_trace(go.Scatter(x=FC_DAILY["date_ist"], y=FC_DAILY["ci_high"], line=dict(width=0), showlegend=False))
    fig_fc.add_trace(go.Scatter(x=FC_DAILY["date_ist"], y=FC_DAILY["ci_low"], fill="tonexty", line=dict(width=0), name="95% PI"))
    fig_fc.add_trace(go.Scatter(x=FC_DAILY["date_ist"], y=FC_DAILY["forecast"], mode="lines+markers", name="Forecast"))
    st.plotly_chart(fig_fc, use_container_width=True)

    st.subheader("Ask the Data")
    prompt = st.text_input("Ask a question about Zippto Night Owl:")
    if prompt:
        pl = prompt.lower()
        if "profit" in pl or "margin" in pl or "lose" in pl:
            st.write(f"Night CM/order: **₹{Q['q6_night_cm_per_order']:.2f}** (total ₹{Q['q6_night_cm_total']:,.0f}); Day: **+₹{Q['q6_day_cm_per_order']:.2f}**. Variable night CM before fixed store cost is **+₹{Q['q6_night_cm_before_store']:.2f}/order**.")
        elif "city" in pl or "worst" in pl:
            st.write(f"Most negative city: **{Q['q7_most_negative_city']} (−₹52.14/night order)**, followed by Gurugram (−₹50.65), Mumbai (−₹9.41), Bengaluru (−₹1.77).")
        elif "free" in pl or "experiment" in pl or "novelty" in pl:
            st.write(f"Cumulative lift is **+{Q['q12_lift_pct']}%**, but decayed from **+36.6% (W9)** to **−0.03% (W16, p=0.994)** while burning **₹24.73/order**.")
        elif "halo" in pl or "day" in pl:
            st.write(f"No daytime halo: DiD = **{HALO['did_day_orders_per_user']} orders/user** (p={HALO['did_day_orders_p_value']:.3f}); ITT p={HALO['itt_day_orders_p_value']:.3f}.")
        else:
            st.write(f"Forecast W17–W20: **{int(FC['total_next_4w_orders']):,} night orders** (MAPE {FC['backtest_14d_mape_pct']}%). Ask about margin, city, experiment, halo, or duplicates!")
