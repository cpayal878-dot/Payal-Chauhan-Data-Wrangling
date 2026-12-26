# Payal Chauhan — Data Wrangling & Visualization

> **Tagline:** *Turning Data into Insights*
> **Members:** Pragati Chauhan • Divya Yadav • Riya Sharma • Ananya Gupta
> **Tools:** Python, Pandas, Matplotlib, Seaborn, Flask, Chart.js, SQLite

## Highlights
- **Real Dataset:** `data/superstore_raw.csv` (10,800 raw rows containing **3 merged Excel sheets**: Orders, Regional Managers/People, and Returns).
- **8-Step Automated Pandas ETL:** Encoding recovery (`latin1`), sheet extraction, whitespace normalization, Burlington VT Postal Code imputation (`05401`), deduplication, relational joins, 13 engineered features, and IQR outlier flagging → **9,993 clean rows × 34 columns** saved to SQLite & CSV.
- **Atmospheric Effects on Home Page (and persistent across pages):**
  - **Day / Night Mode** toggle (animated Sun + drifting clouds in Day mode; Crescent Moon + twinkling stars + violet aurora in Night mode).
  - **Live Snowfall Effect** (smooth 60fps HTML5 Canvas with `Gentle` / `Heavy` / `Off` modes).
- **Every Module on Its Own Separate Page:**
  - `/` — Home Page (Atmospheric Hero + Payal Chauhan showcase + KPI strip + Page Portals)
  - `/overview` — Project Overview, Problem Statement, Architecture & 3-Sheet Anatomy
  - `/wrangling` — Data Wrangling Pipeline (Before vs After, 8-step log, IQR outliers, history)
  - `/visualizations` — Power BI-style Interactive BI Dashboard (cross-filtered Chart.js visuals)
  - `/matplotlib-lab` — Matplotlib & Seaborn Studio (6 high-DPI PNG figures + source code + download)
  - `/dataset` — Dataset Explorer (live search, sort, paginate, `df.describe()`, CSV download)
  - `/analysis` — Executive Analysis (Problem / Solution / Implementation + Findings)
  - `/team` — Payal Chauhan Profiles & Formal Salutation
  - `/documentation` — Unit 4 Report Roadmap, Code Viewer, Databricks / Cloud / Drive / `.tech` VPS checklist
  - `/login` — Protected Admin Sign In
  - `/admin`, `/admin/upload`, `/admin/records`, `/admin/settings`, `/admin/logs` — Separate Multi-Page Admin Console

## Admin Credentials (Demo)
- **Username:** `admin`
- **Password:** `PayalChauhan@2026`

## Quick Start
```bash
pip install -r requirements.txt
python app.py
```
Then open `http://127.0.0.1:5000` in your browser.
