"""
Builds a single-file, zero-login, GitHub-Pages / Vercel ready interactive dashboard
at docs/index.html using pre-aggregated orders_cube.csv + results.json + Plotly.js.
"""
from __future__ import annotations

import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "outputs"
DASH_DATA_DIR = ROOT / "dashboard_data"
DOCS_DIR = ROOT / "docs"
DOCS_DIR.mkdir(parents=True, exist_ok=True)

cube = pd.read_csv(DASH_DATA_DIR / "orders_cube.csv")
rep = pd.read_csv(DASH_DATA_DIR / "repeat_summary.csv")
assigned = pd.read_csv(DASH_DATA_DIR / "assigned_users.csv")
with open(OUT_DIR / "results.json", "r", encoding="utf-8") as f:
    results = json.load(f)

fc_daily = pd.read_csv(OUT_DIR / "forecast_4w_daily.csv")
fc_daily["date_ist"] = fc_daily["date_ist"].astype(str)

payload = {
    "cube": cube.to_dict(orient="records"),
    "repeat": rep.to_dict(orient="records"),
    "assigned": assigned.to_dict(orient="records"),
    "results": results,
    "forecast_daily": fc_daily.to_dict(orient="records"),
}
payload_json = json.dumps(payload, separators=(",", ":"))

html = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Zippto Night Owl — Live Analytics Dashboard</title>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
<style>
  :root {
    --bg: #0b1120;
    --panel: #111827;
    --panel2: #1e293b;
    --border: #263248;
    --text: #e2e8f0;
    --muted: #94a3b8;
    --accent: #6366f1;
    --teal: #14b8a6;
    --rose: #f43f5e;
    --amber: #f59e0b;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, Roboto, Arial, sans-serif;
    background: var(--bg); color: var(--text); font-size: 14px;
  }
  header {
    background: linear-gradient(135deg, #0f172a 0%, #1e1b4b 100%);
    border-bottom: 1px solid var(--border); padding: 18px 24px;
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px;
  }
  header h1 { margin: 0; font-size: 21px; letter-spacing: -0.02em; }
  header p { margin: 4px 0 0; color: var(--muted); font-size: 12.5px; }
  .badge {
    background: rgba(99,102,241,0.18); border: 1px solid rgba(99,102,241,0.45);
    color: #c7d2fe; padding: 5px 11px; border-radius: 999px; font-size: 12px; font-weight: 600;
  }
  .container { max-width: 1440px; margin: 0 auto; padding: 18px 22px 42px; }
  .filters {
    display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 12px;
    background: var(--panel); border: 1px solid var(--border); border-radius: 12px;
    padding: 14px; margin-bottom: 16px;
  }
  .filters label { display: block; font-size: 11px; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); margin-bottom: 5px; font-weight: 700; }
  .filters select, .filters button {
    width: 100%; background: var(--panel2); color: var(--text); border: 1px solid var(--border);
    border-radius: 8px; padding: 8px 10px; font-size: 13px; outline: none;
  }
  .filters button { cursor: pointer; background: var(--accent); border-color: var(--accent); font-weight: 700; margin-top: 18px; }
  .filters button:hover { filter: brightness(1.08); }
  .tabs { display: flex; gap: 8px; margin-bottom: 16px; flex-wrap: wrap; }
  .tab-btn {
    background: var(--panel); color: var(--muted); border: 1px solid var(--border);
    padding: 8px 15px; border-radius: 9px; cursor: pointer; font-weight: 600; font-size: 13px;
  }
  .tab-btn.active { background: var(--accent); color: #fff; border-color: var(--accent); }
  .tab-panel { display: none; }
  .tab-panel.active { display: block; }
  .kpis {
    display: grid; grid-template-columns: repeat(auto-fit, minmax(175px, 1fr)); gap: 12px; margin-bottom: 16px;
  }
  .kpi {
    background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 14px 16px;
  }
  .kpi .lbl { font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; font-weight: 700; }
  .kpi .val { font-size: 23px; font-weight: 800; margin-top: 5px; font-variant-numeric: tabular-nums; }
  .kpi .sub { font-size: 11.5px; color: var(--muted); margin-top: 4px; }
  .neg { color: var(--rose); }
  .pos { color: var(--teal); }
  .grid2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(430px, 1fr)); gap: 14px; margin-bottom: 14px; }
  .card {
    background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 14px 16px; margin-bottom: 14px;
  }
  .card h3 { margin: 0 0 10px; font-size: 14.5px; color: #f8fafc; }
  .table-wrap { overflow-x: auto; max-height: 400px; overflow-y: auto; }
  table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
  th, td { border-bottom: 1px solid var(--border); padding: 8px 10px; text-align: left; }
  th { position: sticky; top: 0; background: var(--panel2); color: #f1f5f9; font-size: 11.5px; text-transform: uppercase; }
  td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; }
  .chat-box {
    display: flex; flex-direction: column; gap: 10px; max-height: 360px; overflow-y: auto;
    background: #090e1a; border: 1px solid var(--border); border-radius: 10px; padding: 14px; margin-bottom: 10px;
  }
  .msg { padding: 9px 12px; border-radius: 10px; max-width: 85%; line-height: 1.45; }
  .msg.bot { background: var(--panel2); align-self: flex-start; border: 1px solid var(--border); }
  .msg.user { background: var(--accent); color: #fff; align-self: flex-end; }
  .chat-input { display: flex; gap: 8px; }
  .chat-input input {
    flex: 1; background: var(--panel2); border: 1px solid var(--border); color: var(--text);
    border-radius: 8px; padding: 10px 12px; font-size: 13.5px;
  }
  .chat-input button {
    background: var(--teal); color: #052e2b; border: none; border-radius: 8px;
    padding: 0 18px; font-weight: 800; cursor: pointer;
  }
  .chips { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }
  .chip {
    background: var(--panel2); border: 1px solid var(--border); color: #cbd5e1;
    border-radius: 999px; padding: 4px 10px; font-size: 11.5px; cursor: pointer;
  }
  .chip:hover { border-color: var(--accent); color: #fff; }
  .callout {
    background: rgba(244,63,94,0.1); border: 1px solid rgba(244,63,94,0.35);
    border-radius: 10px; padding: 11px 14px; font-size: 13px; margin-bottom: 14px;
  }
  .callout.info {
    background: rgba(99,102,241,0.12); border-color: rgba(99,102,241,0.4);
  }
</style>
</head>
<body>
<header>
  <div>
    <h1>Zippto Night Owl — Executive Analytics Dashboard</h1>
    <p>Are midnight-to-4 AM orders making or losing money? Cleaned data · 28 Sep – 22 Nov 2026 IST (Weeks 9–16)</p>
  </div>
  <div class="badge">Live Interactive · No Login Required</div>
</header>

<div class="container">
  <div class="callout info">
    <strong>Bottom Line for the CFO:</strong> Keep Night Owl, <strong>end the ₹25 free-delivery waiver immediately</strong> (lift collapsed from <strong>+36.6% in W9 to −0.03% in W16</strong> while burning ₹24.73/order), and <strong>consolidate Hyderabad &amp; Gurugram</strong> from 4 to 2 night hub stores each.
  </div>

  <!-- Filters -->
  <div class="filters">
    <div>
      <label for="fCity">City</label>
      <select id="fCity">
        <option value="ALL">All Cities (4)</option>
        <option value="Bengaluru">Bengaluru</option>
        <option value="Mumbai">Mumbai</option>
        <option value="Gurugram">Gurugram</option>
        <option value="Hyderabad">Hyderabad</option>
      </select>
    </div>
    <div>
      <label for="fBand">Hour Band (IST)</label>
      <select id="fBand">
        <option value="ALL">All Hour Bands</option>
        <option value="00-04 Night">00-04 Night (Midnight–4 AM)</option>
        <option value="06-12 Morning">06-12 Morning</option>
        <option value="12-17 Afternoon">12-17 Afternoon</option>
        <option value="17-22 Evening">17-22 Evening</option>
        <option value="22-24 Late Evening">22-24 Late Evening</option>
      </select>
    </div>
    <div>
      <label for="fWeek">Week (Post-Launch)</label>
      <select id="fWeek">
        <option value="ALL">All Weeks (W9–W16)</option>
        <option value="9">Week 9 (Launch +1)</option>
        <option value="10">Week 10 (Launch +2)</option>
        <option value="11">Week 11 (Launch +3)</option>
        <option value="12">Week 12 (Launch +4)</option>
        <option value="13">Week 13 (Launch +5)</option>
        <option value="14">Week 14 (Launch +6)</option>
        <option value="15">Week 15 (Launch +7)</option>
        <option value="16">Week 16 (Launch +8)</option>
      </select>
    </div>
    <div>
      <label for="fGroup">Experiment Group</label>
      <select id="fGroup">
        <option value="ALL">Both Groups</option>
        <option value="free_delivery">free_delivery</option>
        <option value="control">control</option>
      </select>
    </div>
    <div>
      <button id="btnReset" type="button">Reset Filters</button>
    </div>
  </div>

  <!-- Tabs -->
  <div class="tabs">
    <button class="tab-btn active" data-tab="overview">Overview &amp; Unit Economics</button>
    <button class="tab-btn" data-tab="experiment">Experiment &amp; Novelty</button>
    <button class="tab-btn" data-tab="questions">12 Questions &amp; Quality</button>
    <button class="tab-btn" data-tab="bonus">Forecast &amp; Ask the Data</button>
  </div>

  <!-- TAB 1: OVERVIEW -->
  <div class="tab-panel active" id="tab-overview">
    <div class="kpis" id="kpiCards"></div>
    <div class="grid2">
      <div class="card"><h3>Contribution Margin / Order by Hour Band (₹)</h3><div id="chartHourBand" style="height:320px;"></div></div>
      <div class="card"><h3>Contribution Margin / Order by City: Night vs Day (₹)</h3><div id="chartCity" style="height:320px;"></div></div>
    </div>
    <div class="grid2">
      <div class="card"><h3>Weekly Orders Trend (Night vs Day)</h3><div id="chartWeeklyOrders" style="height:300px;"></div></div>
      <div class="card"><h3>Weekly Contribution Margin / Order (₹)</h3><div id="chartWeeklyCM" style="height:300px;"></div></div>
    </div>
    <div class="card">
      <h3>Drill-Down Table (City × Hour Band)</h3>
      <div class="table-wrap"><table id="drillTable"></table></div>
    </div>
  </div>

  <!-- TAB 2: EXPERIMENT -->
  <div class="tab-panel" id="tab-experiment">
    <div class="kpis" id="expKpis"></div>
    <div class="card"><h3>Novelty Effect Decay: Weekly Lift in Night Orders / User (%)</h3><div id="chartNovelty" style="height:340px;"></div></div>
    <div class="card">
      <h3>Full Experiment Metrics (Free Delivery vs Control)</h3>
      <div class="table-wrap"><table id="expTable"></table></div>
    </div>
  </div>

  <!-- TAB 3: 12 QUESTIONS -->
  <div class="tab-panel" id="tab-questions">
    <div class="card">
      <h3>M3 · All 12 Business Questions (Cleaned Data)</h3>
      <div class="table-wrap"><table id="qTable"></table></div>
    </div>
    <div class="card">
      <h3>M1 · Data Quality Audit Summary</h3>
      <div class="table-wrap"><table id="auditTable"></table></div>
    </div>
  </div>

  <!-- TAB 4: BONUS -->
  <div class="tab-panel" id="tab-bonus">
    <div class="grid2">
      <div class="card">
        <h3>Bonus · 4-Week Night Demand Forecast (W17–W20)</h3>
        <div id="chartForecast" style="height:320px;"></div>
      </div>
      <div class="card">
        <h3>Bonus · "Ask the Data" Chat</h3>
        <div class="chips" id="chatChips"></div>
        <div class="chat-box" id="chatBox"></div>
        <div class="chat-input">
          <input id="chatInput" type="text" placeholder="Ask about margin, city, experiment, novelty, duplicates, forecast..." />
          <button id="chatSend" type="button">Ask</button>
        </div>
      </div>
    </div>
  </div>
</div>

<script>
const DATA = __PAYLOAD__;

const CUBE = DATA.cube;
const REP = DATA.repeat;
const RES = DATA.results;
const Q = RES.questions;
const EXP = RES.experiment;
const AUDIT = RES.audit;
const FC = RES.bonus_forecast;
const HALO = RES.bonus_day_halo;

const BAND_ORDER = ['00-04 Night', '06-12 Morning', '12-17 Afternoon', '17-22 Evening', '22-24 Late Evening'];
const LAYOUT_BASE = {
  paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)',
  font: { color: '#cbd5e1', size: 11.5 },
  margin: { t: 18, r: 18, b: 48, l: 55 },
  xaxis: { gridcolor: '#1e293b', zerolinecolor: '#334155' },
  yaxis: { gridcolor: '#1e293b', zerolinecolor: '#475569' },
  legend: { orientation: 'h', y: 1.12 }
};

function fmtINR(v, dec=2) {
  const s = v < 0 ? '-' : '';
  return s + '₹' + Math.abs(v).toLocaleString('en-IN', { minimumFractionDigits: dec, maximumFractionDigits: dec });
}
function fmtInt(v) { return Math.round(v).toLocaleString('en-IN'); }

// Tabs
document.querySelectorAll('.tab-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
    btn.classList.add('active');
    document.getElementById('tab-' + btn.dataset.tab).classList.add('active');
    window.dispatchEvent(new Event('resize'));
  });
});

function getFiltered() {
  const city = document.getElementById('fCity').value;
  const band = document.getElementById('fBand').value;
  const week = document.getElementById('fWeek').value;
  const grp = document.getElementById('fGroup').value;
  return CUBE.filter(r =>
    (city === 'ALL' || r.city_clean === city) &&
    (band === 'ALL' || r.hour_band === band) &&
    (week === 'ALL' || String(r.week_num) === week) &&
    (grp === 'ALL' || r.experiment_group === grp)
  );
}

function aggTotals(rows) {
  const t = { orders:0, gmv:0, refund:0, net_rev:0, rider:0, pkg:0, store:0, cm_after:0, on_time:0 };
  for (const r of rows) {
    t.orders += r.orders; t.gmv += r.gmv; t.refund += r.refund_gmv;
    t.net_rev += r.net_revenue; t.rider += r.rider_cost; t.pkg += r.packaging_cost;
    t.store += r.night_store_cost_alloc; t.cm_after += r.cm_after_store; t.on_time += r.on_time_orders;
  }
  return t;
}

function renderOverview() {
  const rows = getFiltered();
  const t = aggTotals(rows);
  const aov = t.orders ? t.gmv / t.orders : 0;
  const cm = t.orders ? t.cm_after / t.orders : 0;
  const ot = t.orders ? 100 * t.on_time / t.orders : 0;
  const ref = t.gmv ? 100 * t.refund / t.gmv : 0;

  // Repeat rate from repeat_summary filtered by city/group
  const city = document.getElementById('fCity').value;
  const grp = document.getElementById('fGroup').value;
  const repRows = REP.filter(r => (city === 'ALL' || r.city_clean === city) && (grp === 'ALL' || r.experiment_group === grp));
  const u1 = repRows.reduce((s, r) => s + r.users_1plus, 0);
  const u2 = repRows.reduce((s, r) => s + r.users_2plus, 0);
  const repPct = u1 ? 100 * u2 / u1 : 0;

  document.getElementById('kpiCards').innerHTML = `
    <div class="kpi"><div class="lbl">Orders</div><div class="val">${fmtInt(t.orders)}</div><div class="sub">Refund rate: ${ref.toFixed(2)}%</div></div>
    <div class="kpi"><div class="lbl">Gross GMV</div><div class="val">${fmtINR(t.gmv, 0)}</div><div class="sub">Net: ${fmtINR(t.gmv - t.refund, 0)}</div></div>
    <div class="kpi"><div class="lbl">AOV</div><div class="val">${fmtINR(aov)}</div><div class="sub">Per delivered order</div></div>
    <div class="kpi"><div class="lbl">CM / Order</div><div class="val ${cm < 0 ? 'neg' : 'pos'}">${fmtINR(cm)}</div><div class="sub">Total CM: ${fmtINR(t.cm_after, 0)}</div></div>
    <div class="kpi"><div class="lbl">Night Repeat %</div><div class="val pos">${repPct.toFixed(2)}%</div><div class="sub">${fmtInt(u2)} / ${fmtInt(u1)} buyers</div></div>
    <div class="kpi"><div class="lbl">On-Time %</div><div class="val">${ot.toFixed(2)}%</div><div class="sub">Within promised SLA</div></div>
  `;

  // Hour band chart
  const bands = BAND_ORDER.filter(b => rows.some(r => r.hour_band === b));
  const bandVals = bands.map(b => {
    const tt = aggTotals(rows.filter(r => r.hour_band === b));
    return tt.orders ? tt.cm_after / tt.orders : 0;
  });
  Plotly.newPlot('chartHourBand', [{
    x: bands, y: bandVals, type: 'bar',
    marker: { color: bandVals.map(v => v < 0 ? '#f43f5e' : '#14b8a6') },
    text: bandVals.map(v => fmtINR(v)), textposition: 'outside'
  }], { ...LAYOUT_BASE, yaxis: { ...LAYOUT_BASE.yaxis, title: 'CM / Order (₹)' } }, { responsive: true });

  // City Night vs Day chart
  const cities = ['Bengaluru', 'Mumbai', 'Gurugram', 'Hyderabad'];
  const nVals = cities.map(c => { const tt = aggTotals(rows.filter(r => r.city_clean === c && r.is_night)); return tt.orders ? tt.cm_after / tt.orders : null; });
  const dVals = cities.map(c => { const tt = aggTotals(rows.filter(r => r.city_clean === c && !r.is_night)); return tt.orders ? tt.cm_after / tt.orders : null; });
  Plotly.newPlot('chartCity', [
    { x: cities, y: nVals, name: 'Night (00–04)', type: 'bar', marker: { color: '#f43f5e' } },
    { x: cities, y: dVals, name: 'Day (04–24)', type: 'bar', marker: { color: '#6366f1' } }
  ], { ...LAYOUT_BASE, barmode: 'group', yaxis: { ...LAYOUT_BASE.yaxis, title: 'CM / Order (₹)' } }, { responsive: true });

  // Weekly charts
  const wks = [9,10,11,12,13,14,15,16].filter(w => rows.some(r => r.week_num === w));
  const wLabels = wks.map(w => 'W' + w);
  const wNightOrd = wks.map(w => aggTotals(rows.filter(r => r.week_num === w && r.is_night)).orders);
  const wDayOrd = wks.map(w => aggTotals(rows.filter(r => r.week_num === w && !r.is_night)).orders);
  Plotly.newPlot('chartWeeklyOrders', [
    { x: wLabels, y: wNightOrd, name: 'Night Orders', type: 'scatter', mode: 'lines+markers', line: { color: '#f43f5e', width: 2.5 } },
    { x: wLabels, y: wDayOrd, name: 'Day Orders', type: 'scatter', mode: 'lines+markers', line: { color: '#6366f1', width: 2.5 } }
  ], { ...LAYOUT_BASE, yaxis: { ...LAYOUT_BASE.yaxis, title: 'Orders' } }, { responsive: true });

  const wNightCM = wks.map(w => { const tt = aggTotals(rows.filter(r => r.week_num === w && r.is_night)); return tt.orders ? tt.cm_after / tt.orders : null; });
  const wDayCM = wks.map(w => { const tt = aggTotals(rows.filter(r => r.week_num === w && !r.is_night)); return tt.orders ? tt.cm_after / tt.orders : null; });
  Plotly.newPlot('chartWeeklyCM', [
    { x: wLabels, y: wNightCM, name: 'Night CM/Ord', type: 'scatter', mode: 'lines+markers', line: { color: '#f43f5e', width: 2.5 } },
    { x: wLabels, y: wDayCM, name: 'Day CM/Ord', type: 'scatter', mode: 'lines+markers', line: { color: '#14b8a6', width: 2.5 } }
  ], { ...LAYOUT_BASE, yaxis: { ...LAYOUT_BASE.yaxis, title: 'CM / Order (₹)' } }, { responsive: true });

  // Drill-down table (City x Hour Band)
  const combos = new Map();
  for (const r of rows) {
    const k = r.city_clean + '|' + r.hour_band;
    if (!combos.has(k)) combos.set(k, { city: r.city_clean, band: r.hour_band, orders:0, gmv:0, net_rev:0, rider:0, pkg:0, store:0, cm:0, on_time:0, refund:0 });
    const o = combos.get(k);
    o.orders += r.orders; o.gmv += r.gmv; o.net_rev += r.net_revenue; o.rider += r.rider_cost;
    o.pkg += r.packaging_cost; o.store += r.night_store_cost_alloc; o.cm += r.cm_after_store;
    o.on_time += r.on_time_orders; o.refund += r.refund_gmv;
  }
  const sorted = [...combos.values()].sort((a,b) => a.city.localeCompare(b.city) || BAND_ORDER.indexOf(a.band) - BAND_ORDER.indexOf(b.band));
  document.getElementById('drillTable').innerHTML = `
    <thead><tr><th>City</th><th>Hour Band</th><th class='num'>Orders</th><th class='num'>AOV</th><th class='num'>Net Rev/Ord</th><th class='num'>CM/Ord</th><th class='num'>Total CM</th><th class='num'>On-Time %</th><th class='num'>Refund %</th></tr></thead>
    <tbody>${sorted.map(o => `<tr>
      <td>${o.city}</td><td>${o.band}</td><td class='num'>${fmtInt(o.orders)}</td>
      <td class='num'>${fmtINR(o.gmv/o.orders)}</td><td class='num'>${fmtINR(o.net_rev/o.orders)}</td>
      <td class='num ${o.cm/o.orders<0?'neg':'pos'}'><strong>${fmtINR(o.cm/o.orders)}</strong></td>
      <td class='num ${o.cm<0?'neg':'pos'}'>${fmtINR(o.cm,0)}</td>
      <td class='num'>${(100*o.on_time/o.orders).toFixed(2)}%</td>
      <td class='num'>${(100*o.refund/o.gmv).toFixed(2)}%</td>
    </tr>`).join('')}</tbody>`;
}

function renderStaticTabs() {
  // Experiment tab
  const M = EXP.metrics;
  document.getElementById('expKpis').innerHTML = `
    <div class="kpi"><div class="lbl">SRM Check p-value</div><div class="val pos">${EXP.srm_p_value.toFixed(4)}</div><div class="sub">${fmtInt(EXP.n_free_delivery)} vs ${fmtInt(EXP.n_control)}</div></div>
    <div class="kpi"><div class="lbl">Cumulative Lift</div><div class="val pos">+${M.night_orders_per_user.rel_lift_pct}%</div><div class="sub">p = ${M.night_orders_per_user.p_value.toExponential(2)}</div></div>
    <div class="kpi"><div class="lbl">Week 16 Lift</div><div class="val neg">−0.03%</div><div class="sub">p = 0.994 (Novelty decayed!)</div></div>
    <div class="kpi"><div class="lbl">CM Impact / Order</div><div class="val neg">${fmtINR(M.night_cm_before_store_per_order.diff)}</div><div class="sub">Fee waived: ₹25.00</div></div>
  `;
  const nov = EXP.novelty_by_week;
  Plotly.newPlot('chartNovelty', [{
    x: nov.map(r => r.week_label), y: nov.map(r => r.lift_pct),
    type: 'scatter', mode: 'lines+markers+text',
    text: nov.map(r => r.lift_pct.toFixed(1) + '%'), textposition: 'top center',
    line: { color: '#6366f1', width: 3 }, marker: { size: 9, color: nov.map(r => r.lift_pct <= 1 ? '#f43f5e' : '#14b8a6') }
  }], { ...LAYOUT_BASE, yaxis: { ...LAYOUT_BASE.yaxis, title: '% Lift (Free Delivery vs Control)' } }, { responsive: true });

  const metricLabels = [
    ['Night conversion rate', 'night_conversion_rate'],
    ['Night orders / assigned user', 'night_orders_per_user'],
    ['Night orders / night buyer', 'night_orders_per_buyer'],
    ['Night GMV / user (₹)', 'night_gmv_per_user'],
    ['Night AOV / order (₹)', 'night_aov_per_order'],
    ['Delivery fee / night order (₹)', 'night_delivery_fee_per_order'],
    ['CM before store cost / order (₹)', 'night_cm_before_store_per_order'],
    ['CM before store cost / user (₹)', 'night_cm_before_store_per_user']
  ];
  document.getElementById('expTable').innerHTML = `
    <thead><tr><th>Metric</th><th class='num'>Free Del.</th><th class='num'>Control</th><th class='num'>Diff</th><th class='num'>95% CI</th><th class='num'>Rel. Lift</th><th class='num'>p-value</th></tr></thead>
    <tbody>${metricLabels.map(([lbl, k]) => {
      const m = M[k];
      return `<tr><td><strong>${lbl}</strong></td><td class='num'>${m.free_mean.toFixed(4)}</td><td class='num'>${m.control_mean.toFixed(4)}</td>
      <td class='num'>${m.diff >= 0 ? '+' : ''}${m.diff.toFixed(4)}</td>
      <td class='num'>[${m.ci_low.toFixed(4)}, ${m.ci_high.toFixed(4)}]</td>
      <td class='num'>${m.rel_lift_pct >= 0 ? '+' : ''}${m.rel_lift_pct.toFixed(2)}%</td>
      <td class='num'>${m.p_value < 1e-4 ? m.p_value.toExponential(2) : m.p_value.toFixed(4)}</td></tr>`;
    }).join('')}</tbody>`;

  // 12 Questions
  const qRows = [
    [1, 'Delivered orders after cleaning (all 16 weeks)', fmtInt(Q.q1_delivered_orders_all_16w)],
    [2, 'Net GMV by city since launch (ranked)', Q.q2_net_gmv_by_city_since_launch.map(r => `#${r.rank} ${r.city_clean} (${fmtINR(r.net_gmv, 0)})`).join('; ')],
    [3, 'Share of orders since launch that are night (%)', `${Q.q3_night_order_share_pct}% (${fmtInt(Q.q3_night_orders)} / ${fmtInt(Q.q3_total_orders_since_launch)})`],
    [4, 'AOV (GMV) of night and day orders since launch', `Night: ${fmtINR(Q.q4_night_aov)} | Day: ${fmtINR(Q.q4_day_aov)}`],
    [5, 'On-time % (night vs day since launch)', `Night: ${Q.q5_night_on_time_pct}% | Day: ${Q.q5_day_on_time_pct}%`],
    [6, 'Contribution margin / order (incl. store-nights)', `Night: ${fmtINR(Q.q6_night_cm_per_order)} | Day: ${fmtINR(Q.q6_day_cm_per_order)}`],
    [7, 'City with most negative CM per night order', `${Q.q7_most_negative_city} (−₹52.14/order)`],
    [8, 'Night repeat rate (≥2 night orders)', `${Q.q8_night_repeat_rate_pct}% (${fmtInt(Q.q8_night_customers_2plus)} / ${fmtInt(Q.q8_night_customers_1plus)})`],
    [9, 'Refund rate (refunded GMV % of GMV)', `Night: ${Q.q9_night_refund_rate_pct}% | Day: ${Q.q9_day_refund_rate_pct}%`],
    [10, 'Duplicate order rows removed', `${fmtInt(Q.q10_duplicate_rows_removed)} (1,133 exact + 2,569 cross-system)`],
    [11, 'Raw rows with timestamps in UTC', `${fmtInt(Q.q11_raw_utc_rows)} (${AUDIT.utc_pct_raw}%)`],
    [12, 'Experiment: night orders/user & % lift', `Free: ${Q.q12_free_delivery_per_user} | Control: ${Q.q12_control_per_user} | Lift: +${Q.q12_lift_pct}%`]
  ];
  document.getElementById('qTable').innerHTML = `<thead><tr><th>#</th><th>Question</th><th>Answer</th></tr></thead>
    <tbody>${qRows.map(r => `<tr><td>${r[0]}</td><td>${r[1]}</td><td><strong>${r[2]}</strong></td></tr>`).join('')}</tbody>`;

  const aRows = [
    ['Raw rows in orders.csv', fmtInt(AUDIT.raw_rows), 'Loaded all 16 weeks (3 Aug – 22 Nov 2026 IST)'],
    ['UTC timestamps (legacy_pos)', fmtInt(AUDIT.utc_rows_raw), `${fmtInt(AUDIT.utc_night_reclassified_total)} rows shifted across 00–04 IST window`],
    ['Inconsistent city spellings', fmtInt(AUDIT.dirty_city_rows_raw), 'Mapped BLR/Bangalore/Bombay/Gurgaon/Hyd → 4 canonical cities'],
    ['Duplicate rows removed', fmtInt(AUDIT.normalized_order_id_dups_removed), `Naive drop_duplicates() missed ${fmtInt(AUDIT.cross_system_dups_missed_by_naive)} cross-system dupes`],
    ['Test orders removed', fmtInt(AUDIT.test_rows_after_dedup), `Removed all is_test=True (C_TEST_QA, gmv=₹1.00)`],
    ['Refund rows linked (-R)', fmtInt(AUDIT.refunded_rows_clean), `10,005 / 10,005 matched to DELIVERED orders (${fmtINR(AUDIT.refund_gmv_total_abs, 0)})`],
    ['Final delivered orders', fmtInt(AUDIT.delivered_orders_clean), 'Verified zero unmatched stores/customers']
  ];
  document.getElementById('auditTable').innerHTML = `<thead><tr><th>Issue</th><th class='num'>Count</th><th>Fix / Impact</th></tr></thead>
    <tbody>${aRows.map(r => `<tr><td><strong>${r[0]}</strong></td><td class='num'>${r[1]}</td><td>${r[2]}</td></tr>`).join('')}</tbody>`;

  // Forecast chart
  const fcD = DATA.forecast_daily;
  Plotly.newPlot('chartForecast', [
    { x: fcD.map(d => d.date_ist), y: fcD.map(d => d.ci_high), mode: 'lines', line: { width: 0 }, showlegend: false },
    { x: fcD.map(d => d.date_ist), y: fcD.map(d => d.ci_low), mode: 'lines', fill: 'tonexty', fillcolor: 'rgba(20,184,166,0.2)', line: { width: 0 }, name: '95% PI' },
    { x: fcD.map(d => d.date_ist), y: fcD.map(d => d.forecast), mode: 'lines+markers', line: { color: '#14b8a6', width: 2.5 }, name: 'Forecast (W17–W20)' }
  ], { ...LAYOUT_BASE, yaxis: { ...LAYOUT_BASE.yaxis, title: 'Predicted Night Orders / Day' } }, { responsive: true });
}

// Bonus: Ask the Data Chat
const SUGGESTIONS = [
  'Are night orders profitable?',
  'Which city loses the most?',
  'Did free delivery work?',
  'Is there a daytime halo?',
  'What is the 4-week forecast?',
  'How many duplicates were removed?'
];
function answerQuery(q) {
  const s = q.toLowerCase();
  if (s.includes('profit') || s.includes('margin') || s.includes('money') || s.includes('lose')) {
    return `Night orders currently LOSE <b>${fmtINR(Q.q6_night_cm_per_order)}/order</b> (${fmtINR(Q.q6_night_cm_total,0)} total over 8 weeks). Before fixed store costs, they earn <b>+${fmtINR(Q.q6_night_cm_before_store)}/order</b> — fixed night store cost (₹70.23/order) pushes them negative. Day orders earn <b>+${fmtINR(Q.q6_day_cm_per_order)}/order</b>.`;
  }
  if (s.includes('city') || s.includes('worst') || s.includes('hyderabad') || s.includes('gurugram') || s.includes('bengaluru') || s.includes('mumbai')) {
    return `<b>Hyderabad</b> has the most negative night CM/order at <b>−₹52.14</b>, followed by <b>Gurugram (−₹50.65)</b>, <b>Mumbai (−₹9.41)</b>, and <b>Bengaluru (−₹1.77)</b>. Consolidating Hyd &amp; Gur from 4 to 2 stores saves ₹5.15L per 8 weeks.`;
  }
  if (s.includes('free') || s.includes('experiment') || s.includes('novelty') || s.includes('lift') || s.includes('delivery')) {
    return `Cumulative lift is <b>+${Q.q12_lift_pct}%</b> (0.7467 vs 0.6501 orders/user, p=1.66e-10), <b>but it is a pure novelty effect!</b> Lift fell from <b>+36.6% (W9)</b> to <b>−0.03% (W16, p=0.994)</b>, while waiving the ₹25 fee cut margin by <b>−₹24.73/order</b>. Recommendation: end free delivery immediately.`;
  }
  if (s.includes('halo') || s.includes('day') || s.includes('habit')) {
    return `<b>No statistically significant daytime halo.</b> DiD on day orders (night buyers vs day-only) is <b>${HALO.did_day_orders_per_user} orders/user</b> (p=${HALO.did_day_orders_p_value.toFixed(3)}). Randomized ITT shows ${HALO.itt_free_delivery_day_orders_post} vs ${HALO.itt_control_day_orders_post} day orders/user (p=${HALO.itt_day_orders_p_value.toFixed(3)}).`;
  }
  if (s.includes('forecast') || s.includes('next') || s.includes('predict') || s.includes('demand')) {
    return `OLS trend + day-of-week model (14-day backtest MAPE = <b>${FC.backtest_14d_mape_pct}%</b>) forecasts <b>${fmtInt(FC.total_next_4w_orders)} night orders</b> across W17–W20 (95% PI: ${fmtInt(FC.total_next_4w_ci_low)}–${fmtInt(FC.total_next_4w_ci_high)}).`;
  }
  if (s.includes('dup') || s.includes('clean') || s.includes('utc') || s.includes('quality')) {
    return `We removed <b>${fmtInt(AUDIT.normalized_order_id_dups_removed)} duplicate rows</b> (1,133 exact + 2,569 cross-system app/legacy_pos), converted <b>${fmtInt(AUDIT.utc_rows_raw)} UTC rows</b> to IST (reclassifying ${fmtInt(AUDIT.utc_night_reclassified_total)} across the midnight window), removed 900 test orders, and linked 10,005 refunds.`;
  }
  return `Try asking about: <i>profitability/margin</i>, <i>worst city</i>, <i>free delivery experiment / novelty</i>, <i>daytime halo</i>, <i>4-week forecast</i>, or <i>data quality / duplicates</i>.`;
}

function addMsg(text, who) {
  const box = document.getElementById('chatBox');
  const d = document.createElement('div');
  d.className = 'msg ' + who;
  d.innerHTML = text;
  box.appendChild(d);
  box.scrollTop = box.scrollHeight;
}
const chipsEl = document.getElementById('chatChips');
SUGGESTIONS.forEach(s => {
  const c = document.createElement('span');
  c.className = 'chip'; c.textContent = s;
  c.onclick = () => { addMsg(s, 'user'); addMsg(answerQuery(s), 'bot'); };
  chipsEl.appendChild(c);
});
addMsg('Hi! I am grounded on Zippto Night Owl’s cleaned 316,981 delivered orders. Ask me anything or click a chip above.', 'bot');
document.getElementById('chatSend').onclick = () => {
  const inp = document.getElementById('chatInput');
  const q = inp.value.trim();
  if (!q) return;
  addMsg(q, 'user'); addMsg(answerQuery(q), 'bot'); inp.value = '';
};
document.getElementById('chatInput').addEventListener('keydown', e => { if (e.key === 'Enter') document.getElementById('chatSend').click(); });

['fCity', 'fBand', 'fWeek', 'fGroup'].forEach(id => document.getElementById(id).addEventListener('change', renderOverview));
document.getElementById('btnReset').onclick = () => {
  document.getElementById('fCity').value = 'ALL';
  document.getElementById('fBand').value = 'ALL';
  document.getElementById('fWeek').value = 'ALL';
  document.getElementById('fGroup').value = 'ALL';
  renderOverview();
};

renderOverview();
renderStaticTabs();
</script>
</body>
</html>
"""

final_html = html.replace("__PAYLOAD__", payload_json)
out_path = DOCS_DIR / "index.html"
out_path.write_text(final_html, encoding="utf-8")
print(f"Wrote static dashboard: {out_path} ({out_path.stat().st_size:,} bytes)")
