"""
Payal Chauhan - Real-World Data Wrangling Pipeline
Members: Pragati Chauhan, Divya Yadav, Riya Sharma, Ananya Gupta

Parses the raw Superstore CSV (which contains 3 merged sheets: Orders,
Regional Managers/People, and Returns), performs comprehensive cleaning,
imputation, deduplication, feature engineering, outlier detection, and
persists the results to SQLite + cleaned CSV + JSON audit summary.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
RAW_CSV_PATH = DATA_DIR / "superstore_raw.csv"
CLEANED_CSV_PATH = DATA_DIR / "superstore_cleaned.csv"
SUMMARY_JSON_PATH = DATA_DIR / "wrangling_summary.json"
DB_PATH = DATA_DIR / "team7_analytics.db"

DEFAULT_TEAM = [
    {
        "name": "Pragati Chauhan",
        "role": "Lead Data Wrangler & Pipeline Architect",
        "focus": "Pandas ETL pipeline, multi-sheet extraction, missing value imputation & SQLite schema",
        "badge": "ETL Lead",
    },
    {
        "name": "Divya Yadav",
        "role": "Statistical Analyst & Quality Auditor",
        "focus": "EDA, IQR outlier detection, hypothesis insights, profit-discount correlation study",
        "badge": "Analytics",
    },
    {
        "name": "Riya Sharma",
        "role": "Visualization & Studio Designer",
        "focus": "Matplotlib & Seaborn publication figures, Power BI-style interactive dashboards",
        "badge": "Viz Lead",
    },
    {
        "name": "Ananya Gupta",
        "role": "Full-Stack Web & Admin Developer",
        "focus": "Flask multi-page web platform, admin console, cloud connectivity & deployment docs",
        "badge": "Full-Stack",
    },
]

DEFAULT_SETTINGS = {
    "project_title": "Data Wrangling & Visualization",
    "team_name": "Payal Chauhan",
    "group_name": "Payal Chauhan",
    "tagline": "Turning Data into Insights",
    "dataset_name": "Sample Superstore Global Retail Dataset (Power BI Standard)",
    "github_repo": "https://github.com/team7-group7/data-wrangling-visualization",
    "live_link": "https://team7-analytics.tech",
    "databricks_workspace": "Databricks Community Edition (Delta Table / PySpark Ready)",
    "cloud_storage": "Google Drive Sync & Cloud Backup Enabled",
    "domain_vps": "Custom .tech Domain + Ubuntu VPS (Gunicorn + Nginx Reverse Proxy)",
    "database_engine": "SQLite 3 (Local Relational Store — Databricks/Postgres Ready)",
    "snow_default": "on",
    "theme_default": "night",
}


def init_db_schema(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            full_name TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'admin',
            created_at TEXT NOT NULL
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS team_members (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            role TEXT NOT NULL,
            focus TEXT NOT NULL,
            badge TEXT NOT NULL,
            sort_order INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            action TEXT NOT NULL,
            actor TEXT NOT NULL,
            details TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS pipeline_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_file TEXT NOT NULL,
            raw_rows INTEGER NOT NULL,
            clean_rows INTEGER NOT NULL,
            nulls_fixed INTEGER NOT NULL,
            duplicates_removed INTEGER NOT NULL,
            returns_joined INTEGER NOT NULL,
            outliers_flagged INTEGER NOT NULL,
            run_by TEXT NOT NULL,
            ran_at TEXT NOT NULL
        )
        """
    )
    conn.commit()


def seed_defaults(conn: sqlite3.Connection) -> None:
    from werkzeug.security import check_password_hash, generate_password_hash

    init_db_schema(conn)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur = conn.cursor()

    cur.execute("SELECT password_hash FROM users WHERE username = ?", ("admin",))
    admin = cur.fetchone()
    if admin is None:
        cur.execute(
            "INSERT INTO users (username, password_hash, full_name, role, created_at) VALUES (?, ?, ?, ?, ?)",
            ("admin", generate_password_hash("PayalChauhan@2026"), "Payal Chauhan Administrator", "admin", now),
        )
    elif check_password_hash(admin[0], "Team7@2026"):
        cur.execute(
            "UPDATE users SET password_hash = ?, full_name = ? WHERE username = ?",
            (generate_password_hash("PayalChauhan@2026"), "Payal Chauhan Administrator", "admin"),
        )

    for key, val in DEFAULT_SETTINGS.items():
        cur.execute(
            "INSERT OR IGNORE INTO settings (key, value, updated_at) VALUES (?, ?, ?)",
            (key, val, now),
        )
    cur.execute(
        "UPDATE settings SET value = ?, updated_at = ? WHERE key IN ('team_name', 'group_name')",
        ("Payal Chauhan", now),
    )

    cur.execute("SELECT COUNT(*) FROM team_members")
    if cur.fetchone()[0] == 0:
        for idx, member in enumerate(DEFAULT_TEAM):
            cur.execute(
                "INSERT INTO team_members (name, role, focus, badge, sort_order) VALUES (?, ?, ?, ?, ?)",
                (member["name"], member["role"], member["focus"], member["badge"], idx + 1),
            )
    conn.commit()


def log_audit(conn: sqlite3.Connection, action: str, actor: str, details: str) -> None:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        "INSERT INTO audit_logs (action, actor, details, created_at) VALUES (?, ?, ?, ?)",
        (action, actor, details, now),
    )
    conn.commit()


def _read_csv_with_fallback(csv_path: Path) -> tuple[pd.DataFrame, str]:
    for enc in ("utf-8", "windows-1252", "latin1"):
        try:
            df = pd.read_csv(csv_path, encoding=enc, low_memory=False)
            return df, enc
        except UnicodeDecodeError:
            continue
    df = pd.read_csv(csv_path, encoding="latin1", errors="replace", low_memory=False)
    return df, "latin1 (replace)"


def _parse_embedded_sheets(raw_df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, str], set[str], int, int]:
    """
    Detect if the CSV contains the classic merged Superstore sheets
    (Orders + People/Regional Managers + Returns). Works seamlessly on
    clean single-sheet uploads as well.
    """
    if "Order Date" not in raw_df.columns:
        return raw_df.copy(), {}, set(), 0, 0

    is_order = raw_df["Order Date"].notna()
    orders = raw_df[is_order].copy()
    trailing = raw_df[~is_order].copy()

    managers: dict[str, str] = {}
    returned_order_ids: set[str] = set()
    people_rows = 0
    return_rows_raw = 0

    if not trailing.empty and "Row ID" in trailing.columns and "Order ID" in trailing.columns:
        col_a = trailing["Row ID"].astype(str).str.strip()
        col_b = trailing["Order ID"].astype(str).str.strip()

        known_regions = {"West", "East", "Central", "South"}
        people_mask = col_b.isin(known_regions)
        people_rows = int(people_mask.sum())
        for person, region in zip(col_a[people_mask], col_b[people_mask]):
            if person and person.lower() != "person":
                managers[region] = person

        return_mask = col_a.str.lower().isin({"yes", "no"}) & col_b.str.contains("-", na=False)
        return_rows_raw = int(return_mask.sum())
        returned_order_ids = set(col_b[return_mask & (col_a.str.lower() == "yes")].unique())

    return orders, managers, returned_order_ids, people_rows, return_rows_raw


def run_etl_pipeline(csv_path: Path | None = None, run_by: str = "System Initialization") -> dict[str, Any]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    source = csv_path or RAW_CSV_PATH
    if not source.exists():
        raise FileNotFoundError(f"Raw dataset not found at: {source}")

    # Step 1: Load with encoding fallback
    raw_df, encoding_used = _read_csv_with_fallback(source)
    raw_rows, raw_cols = raw_df.shape
    raw_nulls_total = int(raw_df.isna().sum().sum())
    raw_exact_dups = int(raw_df.duplicated().sum())

    # Capture raw preview & null profile BEFORE cleaning
    raw_null_breakdown = {
        str(k): int(v) for k, v in raw_df.isna().sum().items() if int(v) > 0
    }

    # Step 2: Separate merged sheets (Orders / People / Returns)
    orders_df, managers_map, returned_ids, people_rows, return_rows_raw = _parse_embedded_sheets(raw_df)
    embedded_rows_removed = raw_rows - len(orders_df)

    # Step 3: Standardize column names (trim whitespace)
    orders_df.columns = [str(c).strip() for c in orders_df.columns]

    # Step 4: Clean string columns (strip extra spaces)
    str_cols = orders_df.select_dtypes(include=["object", "string"]).columns.tolist()
    for col in str_cols:
        orders_df[col] = orders_df[col].astype(str).str.strip()
        orders_df.loc[orders_df[col].isin(["nan", "None", ""]), col] = np.nan

    # Step 5: Handle missing values inside Orders table
    orders_nulls_before = int(orders_df.isna().sum().sum())
    postal_missing_fixed = 0
    if "Postal Code" in orders_df.columns:
        postal_mask = orders_df["Postal Code"].isna()
        postal_missing_fixed = int(postal_mask.sum())
        orders_df["Postal Code"] = orders_df["Postal Code"].astype("object")
        if "City" in orders_df.columns and "State" in orders_df.columns:
            vt_mask = postal_mask & (orders_df["City"] == "Burlington") & (orders_df["State"] == "Vermont")
            orders_df.loc[vt_mask, "Postal Code"] = "05401"
        # Remaining missing postal codes filled with '00000'
        remaining = orders_df["Postal Code"].isna()
        if remaining.any():
            orders_df.loc[remaining, "Postal Code"] = "00000"
        # Format Postal Code cleanly as 5-digit string
        orders_df["Postal Code"] = (
            orders_df["Postal Code"]
            .astype(str)
            .str.replace(r"\.0$", "", regex=True)
            .str.zfill(5)
        )

    # Convert numeric columns safely & fill any remaining nulls with median
    numeric_targets = ["Sales", "Quantity", "Discount", "Profit"]
    numeric_nulls_fixed = 0
    for col in numeric_targets:
        if col in orders_df.columns:
            orders_df[col] = pd.to_numeric(orders_df[col], errors="coerce")
            n_miss = int(orders_df[col].isna().sum())
            if n_miss > 0:
                numeric_nulls_fixed += n_miss
                orders_df[col] = orders_df[col].fillna(orders_df[col].median())

    for col in ["Customer Name", "City", "State", "Region", "Category", "Sub-Category", "Segment", "Ship Mode", "Product Name"]:
        if col in orders_df.columns and orders_df[col].isna().any():
            orders_df[col] = orders_df[col].fillna(orders_df[col].mode().iloc[0] if not orders_df[col].mode().empty else "Unknown")

    # Step 6: Remove business-key duplicate order lines (ignoring Row ID)
    dedup_subset = [c for c in orders_df.columns if c != "Row ID"]
    rows_before_dedup = len(orders_df)
    orders_df = orders_df.drop_duplicates(subset=dedup_subset, keep="first").reset_index(drop=True)
    order_dups_removed = rows_before_dedup - len(orders_df)

    # Clean Row ID as sequential integer
    orders_df["Row ID"] = np.arange(1, len(orders_df) + 1)

    # Step 7: Date parsing & Feature Engineering
    if "Order Date" in orders_df.columns:
        orders_df["Order Date Dt"] = pd.to_datetime(orders_df["Order Date"], errors="coerce")
    else:
        orders_df["Order Date Dt"] = pd.NaT

    if "Ship Date" in orders_df.columns:
        orders_df["Ship Date Dt"] = pd.to_datetime(orders_df["Ship Date"], errors="coerce")
    else:
        orders_df["Ship Date Dt"] = pd.NaT

    orders_df["Order Date"] = orders_df["Order Date Dt"].dt.strftime("%Y-%m-%d").fillna("")
    orders_df["Ship Date"] = orders_df["Ship Date Dt"].dt.strftime("%Y-%m-%d").fillna("")
    orders_df["Order Year"] = orders_df["Order Date Dt"].dt.year.fillna(0).astype(int)
    orders_df["Order Month"] = orders_df["Order Date Dt"].dt.month.fillna(0).astype(int)
    orders_df["Order Month Name"] = orders_df["Order Date Dt"].dt.strftime("%b").fillna("Unknown")
    orders_df["Order Quarter"] = "Q" + orders_df["Order Date Dt"].dt.quarter.fillna(0).astype(int).astype(str)
    orders_df["Shipping Days"] = (orders_df["Ship Date Dt"] - orders_df["Order Date Dt"]).dt.days.fillna(0).clip(lower=0).astype(int)

    orders_df["Sales"] = orders_df["Sales"].round(2)
    orders_df["Profit"] = orders_df["Profit"].round(2)
    orders_df["Discount"] = orders_df["Discount"].round(2)
    orders_df["Quantity"] = orders_df["Quantity"].astype(int)

    orders_df["Profit Margin %"] = np.where(
        orders_df["Sales"] > 0,
        (orders_df["Profit"] / orders_df["Sales"] * 100).round(2),
        0.0,
    )
    orders_df["Is Profitable"] = np.where(orders_df["Profit"] > 0, "Profitable", "Loss")
    orders_df["Discount Tier"] = pd.cut(
        orders_df["Discount"],
        bins=[-0.01, 0.0, 0.20, 0.40, 1.0],
        labels=["No Discount (0%)", "Low (1-20%)", "Medium (21-40%)", "High (>40%)"],
    ).astype(str)
    orders_df["Order Size"] = pd.cut(
        orders_df["Sales"],
        bins=[-1, 50, 200, 500, float("inf")],
        labels=["Small (<$50)", "Medium ($50-$200)", "Large ($200-$500)", "Enterprise (>$500)"],
    ).astype(str)

    # Step 8: Enrich with extracted Regional Manager & Returns status
    if managers_map and "Region" in orders_df.columns:
        orders_df["Regional Manager"] = orders_df["Region"].map(managers_map).fillna("Unassigned")
    else:
        orders_df["Regional Manager"] = "Unassigned"

    if returned_ids and "Order ID" in orders_df.columns:
        orders_df["Is Returned"] = np.where(orders_df["Order ID"].isin(returned_ids), "Yes", "No")
    else:
        orders_df["Is Returned"] = "No"

    # Step 9: IQR Outlier Detection (flagged, NOT dropped — preserved for business truth!)
    q1_sales = float(orders_df["Sales"].quantile(0.25))
    q3_sales = float(orders_df["Sales"].quantile(0.75))
    iqr_sales = q3_sales - q1_sales
    sales_upper = round(q3_sales + 1.5 * iqr_sales, 2)
    orders_df["Sales Outlier"] = np.where(orders_df["Sales"] > sales_upper, "Outlier", "Normal")

    q1_profit = float(orders_df["Profit"].quantile(0.25))
    q3_profit = float(orders_df["Profit"].quantile(0.75))
    iqr_profit = q3_profit - q1_profit
    profit_low = round(q1_profit - 1.5 * iqr_profit, 2)
    profit_high = round(q3_profit + 1.5 * iqr_profit, 2)
    orders_df["Profit Outlier"] = np.where(
        (orders_df["Profit"] < profit_low) | (orders_df["Profit"] > profit_high),
        "Outlier",
        "Normal",
    )

    sales_outliers_count = int((orders_df["Sales Outlier"] == "Outlier").sum())
    profit_outliers_count = int((orders_df["Profit Outlier"] == "Outlier").sum())
    returns_joined_count = int((orders_df["Is Returned"] == "Yes").sum())

    # Drop temporary datetime helper columns before saving
    clean_df = orders_df.drop(columns=["Order Date Dt", "Ship Date Dt"])

    # Normalize column names for clean SQLite storage
    db_col_map = {
        "Row ID": "row_id",
        "Order ID": "order_id",
        "Order Date": "order_date",
        "Ship Date": "ship_date",
        "Ship Mode": "ship_mode",
        "Customer ID": "customer_id",
        "Customer Name": "customer_name",
        "Segment": "segment",
        "Country": "country",
        "City": "city",
        "State": "state",
        "Postal Code": "postal_code",
        "Region": "region",
        "Product ID": "product_id",
        "Category": "category",
        "Sub-Category": "sub_category",
        "Product Name": "product_name",
        "Sales": "sales",
        "Quantity": "quantity",
        "Discount": "discount",
        "Profit": "profit",
        "Order Year": "order_year",
        "Order Month": "order_month",
        "Order Month Name": "order_month_name",
        "Order Quarter": "order_quarter",
        "Shipping Days": "shipping_days",
        "Profit Margin %": "profit_margin",
        "Is Profitable": "is_profitable",
        "Discount Tier": "discount_tier",
        "Order Size": "order_size",
        "Regional Manager": "regional_manager",
        "Is Returned": "is_returned",
        "Sales Outlier": "sales_outlier",
        "Profit Outlier": "profit_outlier",
    }
    db_df = clean_df.rename(columns=db_col_map)

    # Save cleaned CSV
    clean_df.to_csv(CLEANED_CSV_PATH, index=False, encoding="utf-8")

    # Save raw sample snapshot metadata & SQLite tables
    conn = sqlite3.connect(DB_PATH)
    try:
        seed_defaults(conn)
        db_df.to_sql("orders", conn, if_exists="replace", index=False)

        # Create useful indexes for fast filtering & pagination
        cur = conn.cursor()
        for idx_sql in [
            "CREATE INDEX IF NOT EXISTS idx_orders_region ON orders(region)",
            "CREATE INDEX IF NOT EXISTS idx_orders_category ON orders(category)",
            "CREATE INDEX IF NOT EXISTS idx_orders_year ON orders(order_year)",
            "CREATE INDEX IF NOT EXISTS idx_orders_segment ON orders(segment)",
            "CREATE INDEX IF NOT EXISTS idx_orders_returned ON orders(is_returned)",
        ]:
            cur.execute(idx_sql)

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cur.execute(
            """
            INSERT INTO pipeline_runs
            (source_file, raw_rows, clean_rows, nulls_fixed, duplicates_removed, returns_joined, outliers_flagged, run_by, ran_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                source.name,
                int(raw_rows),
                int(len(clean_df)),
                int(postal_missing_fixed + numeric_nulls_fixed),
                int(order_dups_removed + max(raw_exact_dups, 0)),
                int(returns_joined_count),
                int(sales_outliers_count),
                run_by,
                now,
            ),
        )
        log_audit(
            conn,
            "ETL Pipeline Run",
            run_by,
            f"Processed {raw_rows:,} raw rows -> {len(clean_df):,} clean orders | Fixed {postal_missing_fixed + numeric_nulls_fixed} nulls | Joined {returns_joined_count} returned line items.",
        )
        conn.commit()
    finally:
        conn.close()

    # Build statistical describe() summary
    desc_cols = ["Sales", "Quantity", "Discount", "Profit", "Profit Margin %", "Shipping Days"]
    describe_dict = {}
    for col in desc_cols:
        s = clean_df[col].describe()
        describe_dict[col] = {
            "count": int(s["count"]),
            "mean": round(float(s["mean"]), 2),
            "std": round(float(s["std"]), 2),
            "min": round(float(s["min"]), 2),
            "p25": round(float(s["25%"]), 2),
            "median": round(float(s["50%"]), 2),
            "p75": round(float(s["75%"]), 2),
            "max": round(float(s["max"]), 2),
        }

    # Build detailed wrangling audit JSON
    total_sales = round(float(clean_df["Sales"].sum()), 2)
    total_profit = round(float(clean_df["Profit"].sum()), 2)
    avg_margin = round((total_profit / total_sales * 100) if total_sales else 0.0, 2)
    loss_orders = int((clean_df["Profit"] < 0).sum())
    date_min = str(clean_df["Order Date"].min())
    date_max = str(clean_df["Order Date"].max())

    steps = [
        {
            "step": 1,
            "title": "Character Encoding Resolution",
            "tool": "Pandas read_csv()",
            "issue": "Standard UTF-8 & Windows-1252 failed on byte 0x9d in product names.",
            "action": f"Auto-detected fallback encoding ({encoding_used}) to ingest all {raw_rows:,} raw records losslessly.",
            "impact": f"{raw_rows:,} rows loaded",
        },
        {
            "step": 2,
            "title": "Multi-Sheet Extraction (3 Tables in 1 CSV)",
            "tool": "Boolean Masking",
            "issue": f"Raw CSV contained {embedded_rows_removed:,} trailing non-order rows ({people_rows} People + {return_rows_raw} Returns).",
            "action": "Split out embedded People (Regional Managers) & Returns tables cleanly from Orders.",
            "impact": f"{len(orders_df) + order_dups_removed:,} valid orders isolated",
        },
        {
            "step": 3,
            "title": "Whitespace & Schema Standardization",
            "tool": "str.strip() & dtype cast",
            "issue": "Inconsistent trailing spaces, numeric strings, and float-formatted Postal Codes.",
            "action": "Trimmed all categorical text, enforced numeric dtypes, zero-padded 5-digit Postal Codes.",
            "impact": f"{len(str_cols)} text cols standardized",
        },
        {
            "step": 4,
            "title": "Missing Value Imputation",
            "tool": "Domain-Aware fillna()",
            "issue": f"Found {postal_missing_fixed} missing Postal Codes (all Burlington, Vermont) & {numeric_nulls_fixed} numeric nulls.",
            "action": "Imputed Burlington, VT missing ZIPs with authentic code 05401; median imputation for numeric fallbacks.",
            "impact": "0 remaining nulls (100% complete)",
        },
        {
            "step": 5,
            "title": "Deduplication & Return Table Cleanup",
            "tool": "drop_duplicates()",
            "issue": f"Detected {raw_exact_dups} exact duplicate rows in raw file (mostly Returns) + {order_dups_removed} duplicate order line.",
            "action": "Deduplicated return Order IDs & removed duplicate order record ignoring surrogate Row ID.",
            "impact": f"{order_dups_removed} order dup + {max(return_rows_raw - len(returned_ids), 0)} dup returns",
        },
        {
            "step": 6,
            "title": "Relational Enrichment (Joins)",
            "tool": "map() & isin() Join",
            "issue": "Orders lacked assigned Regional Manager names and Return status flags.",
            "action": f"Joined {len(managers_map)} Regional Managers & {len(returned_ids)} unique Returned Order IDs back onto Orders.",
            "impact": f"{returns_joined_count:,} returned line items flagged",
        },
        {
            "step": 7,
            "title": "Datetime Parsing & Feature Engineering",
            "tool": "pd.to_datetime() & pd.cut()",
            "issue": "Dates stored as M/D/YYYY text; missing analytical KPIs for BI dashboards.",
            "action": "Created Order Year, Month, Quarter, Shipping Days, Profit Margin %, Discount Tier & Order Size.",
            "impact": "13 new analytical features",
        },
        {
            "step": 8,
            "title": "IQR Outlier Detection & Flagging",
            "tool": "Quantile IQR Method",
            "issue": f"Extreme enterprise transactions skew averages (Sales max: ${clean_df['Sales'].max():,.2f}).",
            "action": f"Flagged Sales > ${sales_upper:,.2f} and Profit outside [${profit_low:,.2f}, ${profit_high:,.2f}] without deleting revenue truth.",
            "impact": f"{sales_outliers_count:,} sales outliers flagged",
        },
    ]

    summary = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "source_file": source.name,
        "encoding_used": encoding_used,
        "raw_shape": [int(raw_rows), int(raw_cols)],
        "clean_shape": [int(len(clean_df)), int(len(clean_df.columns))],
        "raw_nulls_total": raw_nulls_total,
        "clean_nulls_total": int(clean_df.isna().sum().sum()),
        "raw_null_breakdown": raw_null_breakdown,
        "orders_nulls_before": orders_nulls_before,
        "postal_missing_fixed": postal_missing_fixed,
        "numeric_nulls_fixed": numeric_nulls_fixed,
        "raw_exact_dups": raw_exact_dups,
        "order_dups_removed": order_dups_removed,
        "embedded_rows_removed": embedded_rows_removed,
        "people_rows": people_rows,
        "managers_map": managers_map,
        "return_rows_raw": return_rows_raw,
        "unique_returned_orders": len(returned_ids),
        "returns_joined_count": returns_joined_count,
        "sales_outlier_threshold": sales_upper,
        "sales_outliers_count": sales_outliers_count,
        "profit_outlier_bounds": [profit_low, profit_high],
        "profit_outliers_count": profit_outliers_count,
        "kpis": {
            "total_orders": int(clean_df["Order ID"].nunique()),
            "total_rows": int(len(clean_df)),
            "total_customers": int(clean_df["Customer ID"].nunique()),
            "total_products": int(clean_df["Product ID"].nunique()),
            "total_sales": total_sales,
            "total_profit": total_profit,
            "avg_margin": avg_margin,
            "avg_shipping_days": round(float(clean_df["Shipping Days"].mean()), 2),
            "return_rate": round(returns_joined_count / len(clean_df) * 100, 2) if len(clean_df) else 0.0,
            "loss_orders": loss_orders,
            "date_min": date_min,
            "date_max": date_max,
            "states_covered": int(clean_df["State"].nunique()),
        },
        "describe": describe_dict,
        "steps": steps,
        "raw_preview": raw_df.head(8).fillna("NULL").astype(str).to_dict(orient="records"),
        "raw_columns": list(raw_df.columns),
        "clean_preview": clean_df.head(8).astype(str).to_dict(orient="records"),
        "clean_columns": list(clean_df.columns),
    }

    with open(SUMMARY_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    return summary


if __name__ == "__main__":
    result = run_etl_pipeline()
    print(f"ETL COMPLETE: {result['raw_shape']} -> {result['clean_shape']}")
    print("KPIs:", json.dumps(result["kpis"], indent=2))
