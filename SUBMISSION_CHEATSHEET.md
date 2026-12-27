# Submission Cheatsheet (Ready to Paste Before 11:59 PM IST!)

## 1. "What you built, in 3 lines" (Copy & Paste — 497 / 600 chars)
```text
Built an end-to-end Zippto Night Owl analytics pipeline in Python and SQL cleaning 340,249 raw rows (fixing 102,224 UTC timestamps, 3,702 exact+cross-system duplicates, 102,359 city variants, 900 test orders, and 10,005 refunds), plus unit economics, A/B novelty analysis, a 4-week demand forecast (MAPE 4.61%), and a zero-login interactive dashboard with an "Ask the Data" chat. Found night orders lose ₹21.52/order due to fixed store costs and a free-delivery waiver whose lift decayed from +36.6% (W9) to -0.03% (W16). Next: end free delivery, consolidate Hyd/Gur to 2 hub stores each, and test a ₹499 free-delivery threshold.
```

## 2. Fast Publish Steps (Takes ~2 Minutes!)

1. **Create a new PUBLIC GitHub repo** (e.g. `zippto-night-owl-analysis`) — make sure it is **Public** and empty (no README/gitignore).
2. **Push this folder to GitHub** (run in PowerShell inside `c:\Users\thila\Desktop\india ai`):
   ```powershell
   git remote add origin https://github.com/<YOUR_USERNAME>/<YOUR_REPO>.git
   git branch -M main
   git push -u origin main
   ```
3. **Turn on GitHub Pages for the Live Dashboard (Zero Login!)**:
   - In your GitHub repo → **Settings** → **Pages**
   - Under **Source**, choose `Deploy from a branch` → Branch: `main` → Folder: `/docs` → **Save**.
   - Within ~30 seconds, your live dashboard opens at:
     `https://<YOUR_USERNAME>.github.io/<YOUR_REPO>/`
4. **Paste these 3 URLs into the submission form**:
   - **Repository with your SQL or notebook:** `https://github.com/<YOUR_USERNAME>/<YOUR_REPO>`
   - **Live dashboard link:** `https://<YOUR_USERNAME>.github.io/<YOUR_REPO>/`
   - **Report link (public PDF in repo):** `https://github.com/<YOUR_USERNAME>/<YOUR_REPO>/blob/main/report/Zippto_Night_Owl_Report.pdf`
5. **Check the confirmation box** and hit **Submit project →**!

## 3. Walkthrough Prep (In Case You Get Asked!)
- **A cleaning decision:** Why we normalized UTC→IST and city spellings *before* deduplicating on `order_id` — catching **3,702** duplicates instead of only 1,133 exact row duplicates (`2,569` cross-system duplicates across `app` and `legacy_pos`).
- **How we computed margin:** `Net Revenue = 22% × (GMV − Discount) + Delivery Fee`; then subtracted rider cost (`₹58` night / `₹42` shoulder / `₹34` day), packaging (`₹7`), and **fixed night store cost** (`16 × 56 × ₹2,300 = ₹20,60,800`, spread across all 29,343 night orders = `₹70.23/order`). Variable night CM is `+₹48.71/order`, flipping to `−₹21.52/order` after fixed store cost.
- **Could the experiment result be wrong?** Yes — looking only at the cumulative `+14.85%` lift (`p = 1.66e-10`) is misleading because of a **strong novelty effect**: lift decayed steadily from `+36.6%` in W9 to `+7.5%` in W15 (`p = 0.062`) and **`-0.03%` in W16 (`p = 0.994`)**.
