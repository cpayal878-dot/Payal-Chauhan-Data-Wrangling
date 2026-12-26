"""
Payal Chauhan - Data Wrangling & Visualization Multi-Page Flask Application
Members: Pragati Chauhan, Divya Yadav, Riya Sharma, Ananya Gupta
Tagline: Turning Data into Insights
"""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime
from functools import wraps
from pathlib import Path
from typing import Any

import pandas as pd
from flask import (
    Flask,
    Response,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from werkzeug.security import check_password_hash
from werkzeug.utils import secure_filename

from pipeline.charts import generate_all_charts
from pipeline.etl import (
    CLEANED_CSV_PATH,
    DATA_DIR,
    DB_PATH,
    RAW_CSV_PATH,
    SUMMARY_JSON_PATH,
    log_audit,
    run_etl_pipeline,
    seed_defaults,
)

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = DATA_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
ALLOWED_EXTENSIONS = {"csv"}

app = Flask(__name__)
app.secret_key = os.environ.get("TEAM7_SECRET_KEY", "team7-royal-purple-secret-key-2026-insights")
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024  # 25 MB max CSV upload

# Cache chart metadata in memory; refreshed whenever charts regenerate
CHART_METADATA: list[dict[str, str]] = []


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def ensure_initialized() -> None:
    global CHART_METADATA
    if not DB_PATH.exists() or not SUMMARY_JSON_PATH.exists() or not CLEANED_CSV_PATH.exists():
        run_etl_pipeline(RAW_CSV_PATH, run_by="Auto Bootstrap")
    else:
        conn = get_db()
        try:
            seed_defaults(conn)
        finally:
            conn.close()
    charts_exist = (BASE_DIR / "static" / "charts" / "01_correlation_heatmap.png").exists()
    if not CHART_METADATA or not charts_exist:
        CHART_METADATA = generate_all_charts(CLEANED_CSV_PATH)


def load_summary() -> dict[str, Any]:
    if SUMMARY_JSON_PATH.exists():
        with open(SUMMARY_JSON_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def get_settings() -> dict[str, str]:
    conn = get_db()
    try:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
        return {r["key"]: r["value"] for r in rows}
    finally:
        conn.close()


def get_team_members() -> list[dict[str, Any]]:
    conn = get_db()
    try:
        rows = conn.execute("SELECT * FROM team_members ORDER BY sort_order ASC, id ASC").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_live_kpis() -> dict[str, Any]:
    conn = get_db()
    try:
        row = conn.execute(
            """
            SELECT
                COUNT(*) AS total_rows,
                COUNT(DISTINCT order_id) AS total_orders,
                COUNT(DISTINCT customer_id) AS total_customers,
                COUNT(DISTINCT product_id) AS total_products,
                COUNT(DISTINCT state) AS states_covered,
                ROUND(COALESCE(SUM(sales), 0), 2) AS total_sales,
                ROUND(COALESCE(SUM(profit), 0), 2) AS total_profit,
                ROUND(COALESCE(AVG(shipping_days), 0), 2) AS avg_shipping_days,
                ROUND(SUM(CASE WHEN is_returned = 'Yes' THEN 1.0 ELSE 0.0 END) * 100.0 / NULLIF(COUNT(*), 0), 2) AS return_rate,
                SUM(CASE WHEN profit < 0 THEN 1 ELSE 0 END) AS loss_orders,
                MIN(order_date) AS date_min,
                MAX(order_date) AS date_max
            FROM orders
            """
        ).fetchone()
        data = dict(row)
        data["avg_margin"] = round((data["total_profit"] / data["total_sales"] * 100.0) if data["total_sales"] else 0.0, 2)
        return data
    finally:
        conn.close()


def get_filter_options() -> dict[str, list[Any]]:
    conn = get_db()
    try:
        regions = [r[0] for r in conn.execute("SELECT DISTINCT region FROM orders ORDER BY region").fetchall() if r[0]]
        categories = [r[0] for r in conn.execute("SELECT DISTINCT category FROM orders ORDER BY category").fetchall() if r[0]]
        segments = [r[0] for r in conn.execute("SELECT DISTINCT segment FROM orders ORDER BY segment").fetchall() if r[0]]
        years = [int(r[0]) for r in conn.execute("SELECT DISTINCT order_year FROM orders WHERE order_year > 0 ORDER BY order_year").fetchall()]
        ship_modes = [r[0] for r in conn.execute("SELECT DISTINCT ship_mode FROM orders ORDER BY ship_mode").fetchall() if r[0]]
        return {
            "regions": regions,
            "categories": categories,
            "segments": segments,
            "years": years,
            "ship_modes": ship_modes,
        }
    finally:
        conn.close()


@app.context_processor
def inject_globals() -> dict[str, Any]:
    return {
        "site": get_settings(),
        "current_user": session.get("admin_user"),
        "is_admin": bool(session.get("admin_logged_in")),
        "now_year": datetime.now().year,
    }


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("admin_logged_in"):
            flash("Please sign in to access the Payal Chauhan Admin Console.", "warning")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def _build_where_clause(args: Any) -> tuple[str, list[Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    region = args.get("region", "").strip()
    category = args.get("category", "").strip()
    segment = args.get("segment", "").strip()
    year = args.get("year", "").strip()
    returned = args.get("returned", "").strip()

    if region and region != "All":
        clauses.append("region = ?")
        params.append(region)
    if category and category != "All":
        clauses.append("category = ?")
        params.append(category)
    if segment and segment != "All":
        clauses.append("segment = ?")
        params.append(segment)
    if year and year != "All" and year.isdigit():
        clauses.append("order_year = ?")
        params.append(int(year))
    if returned in ("Yes", "No"):
        clauses.append("is_returned = ?")
        params.append(returned)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return where_sql, params


# ==============================================================================
# PUBLIC MULTI-PAGE ROUTES (Every section has its own dedicated page!)
# ==============================================================================

@app.route("/")
def home():
    summary = load_summary()
    kpis = get_live_kpis()
    team = get_team_members()
    return render_template("home.html", active_page="home", kpis=kpis, summary=summary, team=team)


@app.route("/overview")
def overview():
    summary = load_summary()
    kpis = get_live_kpis()
    return render_template("overview.html", active_page="overview", kpis=kpis, summary=summary)


@app.route("/wrangling")
def wrangling():
    summary = load_summary()
    kpis = get_live_kpis()
    conn = get_db()
    try:
        runs = [dict(r) for r in conn.execute("SELECT * FROM pipeline_runs ORDER BY id DESC LIMIT 10").fetchall()]
    finally:
        conn.close()
    return render_template("wrangling.html", active_page="wrangling", summary=summary, kpis=kpis, runs=runs)


@app.route("/visualizations")
def visualizations():
    filters = get_filter_options()
    kpis = get_live_kpis()
    return render_template("visualizations.html", active_page="visualizations", filters=filters, kpis=kpis)


@app.route("/matplotlib-lab")
def matplotlib_lab():
    ensure_initialized()
    chart_ver = int(datetime.now().timestamp())
    return render_template("matplotlib_lab.html", active_page="matplotlib_lab", charts=CHART_METADATA, chart_ver=chart_ver)


@app.route("/dataset")
def dataset():
    summary = load_summary()
    filters = get_filter_options()
    kpis = get_live_kpis()
    return render_template("dataset.html", active_page="dataset", summary=summary, filters=filters, kpis=kpis)


@app.route("/analysis")
def analysis():
    kpis = get_live_kpis()
    summary = load_summary()
    conn = get_db()
    try:
        top_subcats = [
            dict(r)
            for r in conn.execute(
                """
                SELECT sub_category, ROUND(SUM(sales),2) AS sales, ROUND(SUM(profit),2) AS profit,
                       ROUND(AVG(discount)*100,1) AS avg_discount
                FROM orders GROUP BY sub_category ORDER BY profit DESC LIMIT 5
                """
            ).fetchall()
        ]
        loss_subcats = [
            dict(r)
            for r in conn.execute(
                """
                SELECT sub_category, ROUND(SUM(sales),2) AS sales, ROUND(SUM(profit),2) AS profit,
                       ROUND(AVG(discount)*100,1) AS avg_discount
                FROM orders GROUP BY sub_category ORDER BY profit ASC LIMIT 4
                """
            ).fetchall()
        ]
        reg_perf = [
            dict(r)
            for r in conn.execute(
                """
                SELECT region, regional_manager, COUNT(*) AS rows_cnt,
                       ROUND(SUM(sales),2) AS sales, ROUND(SUM(profit),2) AS profit,
                       ROUND(SUM(CASE WHEN is_returned='Yes' THEN 1.0 ELSE 0.0 END)*100.0/COUNT(*),2) AS return_rate
                FROM orders GROUP BY region, regional_manager ORDER BY sales DESC
                """
            ).fetchall()
        ]
        high_disc = conn.execute(
            """
            SELECT COUNT(*) AS cnt,
                   ROUND(SUM(CASE WHEN profit < 0 THEN 1.0 ELSE 0.0 END)*100.0/NULLIF(COUNT(*),0),1) AS loss_pct,
                   ROUND(SUM(profit),2) AS net_profit
            FROM orders WHERE discount > 0.20
            """
        ).fetchone()
    finally:
        conn.close()
    return render_template(
        "analysis.html",
        active_page="analysis",
        kpis=kpis,
        summary=summary,
        top_subcats=top_subcats,
        loss_subcats=loss_subcats,
        reg_perf=reg_perf,
        high_disc=dict(high_disc),
    )


@app.route("/team")
def team():
    team_members = get_team_members()
    kpis = get_live_kpis()
    return render_template("team.html", active_page="team", team=team_members, kpis=kpis)


@app.route("/documentation")
def documentation():
    summary = load_summary()
    code_files = [
        ("pipeline/etl.py", "Data Wrangling & SQLite Pipeline (Pandas)"),
        ("pipeline/charts.py", "Matplotlib & Seaborn Studio Generator"),
        ("app.py", "Flask Multi-Page Web App & Admin Console"),
    ]
    modules = []
    for rel, label in code_files:
        p = BASE_DIR / rel
        if p.exists():
            content = p.read_text(encoding="utf-8")
            modules.append({"path": rel, "label": label, "lines": len(content.splitlines()), "code": content})
    return render_template("documentation.html", active_page="documentation", modules=modules, summary=summary)


# ==============================================================================
# PUBLIC REST APIs (Power BI-style live filtering & Dataset Explorer)
# ==============================================================================

@app.route("/api/analytics")
def api_analytics():
    where_sql, params = _build_where_clause(request.args)
    conn = get_db()
    try:
        kpi_row = conn.execute(
            f"""
            SELECT COUNT(*) AS rows_cnt,
                   COUNT(DISTINCT order_id) AS orders_cnt,
                   ROUND(COALESCE(SUM(sales),0),2) AS sales,
                   ROUND(COALESCE(SUM(profit),0),2) AS profit,
                   COALESCE(SUM(quantity),0) AS quantity,
                   ROUND(COALESCE(AVG(discount)*100,0),1) AS avg_discount,
                   ROUND(COALESCE(AVG(shipping_days),0),2) AS avg_ship,
                   ROUND(SUM(CASE WHEN is_returned='Yes' THEN 1.0 ELSE 0.0 END)*100.0/NULLIF(COUNT(*),0),2) AS return_rate
            FROM orders {where_sql}
            """,
            params,
        ).fetchone()
        kpis = dict(kpi_row)
        kpis["margin"] = round((kpis["profit"] / kpis["sales"] * 100.0) if kpis["sales"] else 0.0, 2)

        monthly = [
            dict(r)
            for r in conn.execute(
                f"""
                SELECT SUBSTR(order_date, 1, 7) AS ym,
                       ROUND(SUM(sales),2) AS sales,
                       ROUND(SUM(profit),2) AS profit
                FROM orders {where_sql}
                GROUP BY ym ORDER BY ym ASC
                """,
                params,
            ).fetchall()
        ]

        by_category = [
            dict(r)
            for r in conn.execute(
                f"""
                SELECT category, ROUND(SUM(sales),2) AS sales, ROUND(SUM(profit),2) AS profit
                FROM orders {where_sql}
                GROUP BY category ORDER BY sales DESC
                """,
                params,
            ).fetchall()
        ]

        by_subcategory = [
            dict(r)
            for r in conn.execute(
                f"""
                SELECT sub_category, ROUND(SUM(sales),2) AS sales, ROUND(SUM(profit),2) AS profit
                FROM orders {where_sql}
                GROUP BY sub_category ORDER BY profit DESC
                """,
                params,
            ).fetchall()
        ]

        by_region = [
            dict(r)
            for r in conn.execute(
                f"""
                SELECT region, regional_manager, ROUND(SUM(sales),2) AS sales, ROUND(SUM(profit),2) AS profit,
                       COUNT(*) AS orders_cnt
                FROM orders {where_sql}
                GROUP BY region, regional_manager ORDER BY sales DESC
                """,
                params,
            ).fetchall()
        ]

        by_segment = [
            dict(r)
            for r in conn.execute(
                f"""
                SELECT segment, ROUND(SUM(sales),2) AS sales, ROUND(SUM(profit),2) AS profit
                FROM orders {where_sql}
                GROUP BY segment ORDER BY sales DESC
                """,
                params,
            ).fetchall()
        ]

        by_shipmode = [
            dict(r)
            for r in conn.execute(
                f"""
                SELECT ship_mode, COUNT(*) AS orders_cnt, ROUND(AVG(shipping_days),2) AS avg_days
                FROM orders {where_sql}
                GROUP BY ship_mode ORDER BY orders_cnt DESC
                """,
                params,
            ).fetchall()
        ]

        by_discount_tier = [
            dict(r)
            for r in conn.execute(
                f"""
                SELECT discount_tier, COUNT(*) AS orders_cnt,
                       ROUND(AVG(profit),2) AS avg_profit,
                       ROUND(SUM(profit),2) AS total_profit
                FROM orders {where_sql}
                GROUP BY discount_tier
                """,
                params,
            ).fetchall()
        ]

        top_customers = [
            dict(r)
            for r in conn.execute(
                f"""
                SELECT customer_name, segment, region,
                       ROUND(SUM(sales),2) AS sales, ROUND(SUM(profit),2) AS profit,
                       COUNT(DISTINCT order_id) AS orders_cnt
                FROM orders {where_sql}
                GROUP BY customer_id, customer_name, segment, region
                ORDER BY sales DESC LIMIT 8
                """,
                params,
            ).fetchall()
        ]

        top_states = [
            dict(r)
            for r in conn.execute(
                f"""
                SELECT state, ROUND(SUM(sales),2) AS sales, ROUND(SUM(profit),2) AS profit
                FROM orders {where_sql}
                GROUP BY state ORDER BY sales DESC LIMIT 10
                """,
                params,
            ).fetchall()
        ]

        scatter_rows = [
            dict(r)
            for r in conn.execute(
                f"""
                SELECT sales, profit, discount, category, sub_category, customer_name
                FROM orders {where_sql}
                ORDER BY row_id LIMIT 600
                """,
                params,
            ).fetchall()
        ]

        return jsonify(
            {
                "kpis": kpis,
                "monthly": monthly,
                "by_category": by_category,
                "by_subcategory": by_subcategory,
                "by_region": by_region,
                "by_segment": by_segment,
                "by_shipmode": by_shipmode,
                "by_discount_tier": by_discount_tier,
                "top_customers": top_customers,
                "top_states": top_states,
                "scatter": scatter_rows,
            }
        )
    finally:
        conn.close()


@app.route("/api/dataset")
def api_dataset():
    where_sql, params = _build_where_clause(request.args)
    search = request.args.get("search", "").strip()
    sort_col = request.args.get("sort", "row_id")
    sort_dir = "ASC" if request.args.get("dir", "asc").lower() == "asc" else "DESC"
    page = max(int(request.args.get("page", 1)), 1)
    per_page = min(max(int(request.args.get("per_page", 20)), 5), 100)

    allowed_sort = {
        "row_id", "order_id", "order_date", "customer_name", "region",
        "state", "category", "sub_category", "sales", "quantity",
        "discount", "profit", "profit_margin", "is_returned", "shipping_days",
    }
    if sort_col not in allowed_sort:
        sort_col = "row_id"

    if search:
        like = f"%{search}%"
        search_clause = "(order_id LIKE ? OR customer_name LIKE ? OR product_name LIKE ? OR city LIKE ? OR state LIKE ? OR sub_category LIKE ?)"
        where_sql = f"{where_sql} AND {search_clause}" if where_sql else f"WHERE {search_clause}"
        params.extend([like, like, like, like, like, like])

    conn = get_db()
    try:
        total = conn.execute(f"SELECT COUNT(*) FROM orders {where_sql}", params).fetchone()[0]
        offset = (page - 1) * per_page
        rows = [
            dict(r)
            for r in conn.execute(
                f"""
                SELECT row_id, order_id, order_date, ship_mode, customer_name, segment,
                       city, state, postal_code, region, regional_manager, category,
                       sub_category, product_name, sales, quantity, discount, profit,
                       profit_margin, shipping_days, is_returned, sales_outlier
                FROM orders {where_sql}
                ORDER BY {sort_col} {sort_dir}
                LIMIT ? OFFSET ?
                """,
                params + [per_page, offset],
            ).fetchall()
        ]
        return jsonify(
            {
                "rows": rows,
                "total": total,
                "page": page,
                "per_page": per_page,
                "pages": max((total + per_page - 1) // per_page, 1),
            }
        )
    finally:
        conn.close()


@app.route("/download/<kind>")
def download_file(kind: str):
    if kind == "cleaned":
        if CLEANED_CSV_PATH.exists():
            return send_file(CLEANED_CSV_PATH, as_attachment=True, download_name="team7_superstore_cleaned.csv")
    elif kind == "raw":
        if RAW_CSV_PATH.exists():
            return send_file(RAW_CSV_PATH, as_attachment=True, download_name="team7_superstore_raw.csv")
    elif kind == "summary":
        if SUMMARY_JSON_PATH.exists():
            return send_file(SUMMARY_JSON_PATH, as_attachment=True, download_name="team7_wrangling_summary.json")
    flash("Requested file is not available.", "danger")
    return redirect(url_for("dataset"))


# ==============================================================================
# AUTHENTICATION & PROTECTED MULTI-PAGE ADMIN CONSOLE
# ==============================================================================

@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("admin_logged_in"):
        return redirect(url_for("admin_dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        conn = get_db()
        try:
            user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
            if user and check_password_hash(user["password_hash"], password):
                session["admin_logged_in"] = True
                session["admin_user"] = user["username"]
                session["admin_name"] = user["full_name"]
                log_audit(conn, "Admin Login", username, f"Signed into Payal Chauhan Admin Console from {request.remote_addr or 'local'}.")
                flash(f"Welcome back, {user['full_name']}!", "success")
                next_url = request.args.get("next") or url_for("admin_dashboard")
                return redirect(next_url)
            log_audit(conn, "Failed Login", username or "unknown", "Invalid credentials submitted.")
            flash("Invalid username or password. Please try again.", "danger")
        finally:
            conn.close()
    return render_template("login.html", active_page="login")


@app.route("/logout")
def logout():
    user = session.get("admin_user", "admin")
    if session.get("admin_logged_in"):
        conn = get_db()
        try:
            log_audit(conn, "Admin Logout", user, "Signed out of Admin Console.")
        finally:
            conn.close()
    session.clear()
    flash("You have been safely signed out.", "info")
    return redirect(url_for("home"))


@app.route("/admin")
@admin_required
def admin_dashboard():
    kpis = get_live_kpis()
    summary = load_summary()
    conn = get_db()
    try:
        logs = [dict(r) for r in conn.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT 8").fetchall()]
        runs = [dict(r) for r in conn.execute("SELECT * FROM pipeline_runs ORDER BY id DESC LIMIT 5").fetchall()]
        db_size_mb = round(DB_PATH.stat().st_size / (1024 * 1024), 2) if DB_PATH.exists() else 0.0
    finally:
        conn.close()
    return render_template(
        "admin/dashboard.html",
        active_page="admin",
        admin_tab="overview",
        kpis=kpis,
        summary=summary,
        logs=logs,
        runs=runs,
        db_size_mb=db_size_mb,
    )


@app.route("/admin/upload", methods=["GET", "POST"])
@admin_required
def admin_upload():
    global CHART_METADATA
    if request.method == "POST":
        file = request.files.get("dataset_file")
        if not file or file.filename == "":
            flash("Please select a CSV file to upload.", "warning")
            return redirect(url_for("admin_upload"))
        ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
        if ext not in ALLOWED_EXTENSIONS:
            flash("Only .csv files are supported.", "danger")
            return redirect(url_for("admin_upload"))

        filename = secure_filename(file.filename)
        save_path = UPLOAD_DIR / f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{filename}"
        file.save(save_path)
        try:
            summary = run_etl_pipeline(save_path, run_by=session.get("admin_user", "admin"))
            CHART_METADATA = generate_all_charts(CLEANED_CSV_PATH)
            flash(
                f"Upload complete! Cleaned {summary['raw_shape'][0]:,} -> {summary['clean_shape'][0]:,} rows and regenerated all 6 Matplotlib/Seaborn charts.",
                "success",
            )
        except Exception as exc:
            flash(f"ETL failed for uploaded file: {exc}", "danger")
        return redirect(url_for("admin_upload"))

    conn = get_db()
    try:
        runs = [dict(r) for r in conn.execute("SELECT * FROM pipeline_runs ORDER BY id DESC LIMIT 12").fetchall()]
    finally:
        conn.close()
    summary = load_summary()
    return render_template(
        "admin/upload.html",
        active_page="admin",
        admin_tab="upload",
        runs=runs,
        summary=summary,
    )


@app.route("/admin/rerun-pipeline", methods=["POST"])
@admin_required
def admin_rerun_pipeline():
    global CHART_METADATA
    try:
        summary = run_etl_pipeline(RAW_CSV_PATH, run_by=session.get("admin_user", "admin"))
        CHART_METADATA = generate_all_charts(CLEANED_CSV_PATH)
        flash(
            f"Pipeline re-run successful! {summary['clean_shape'][0]:,} clean orders saved & 6 charts refreshed.",
            "success",
        )
    except Exception as exc:
        flash(f"Pipeline error: {exc}", "danger")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/records", methods=["GET"])
@admin_required
def admin_records():
    search = request.args.get("search", "").strip()
    page = max(int(request.args.get("page", 1)), 1)
    per_page = 15
    conn = get_db()
    try:
        params: list[Any] = []
        where_sql = ""
        if search:
            like = f"%{search}%"
            where_sql = "WHERE order_id LIKE ? OR customer_name LIKE ? OR product_name LIKE ? OR state LIKE ?"
            params = [like, like, like, like]
        total = conn.execute(f"SELECT COUNT(*) FROM orders {where_sql}", params).fetchone()[0]
        rows = [
            dict(r)
            for r in conn.execute(
                f"SELECT * FROM orders {where_sql} ORDER BY row_id DESC LIMIT ? OFFSET ?",
                params + [per_page, (page - 1) * per_page],
            ).fetchall()
        ]
    finally:
        conn.close()
    pages = max((total + per_page - 1) // per_page, 1)
    return render_template(
        "admin/records.html",
        active_page="admin",
        admin_tab="records",
        rows=rows,
        total=total,
        page=page,
        pages=pages,
        search=search,
    )


@app.route("/admin/records/add", methods=["POST"])
@admin_required
def admin_record_add():
    conn = get_db()
    try:
        next_id = (conn.execute("SELECT COALESCE(MAX(row_id), 0) FROM orders").fetchone()[0] or 0) + 1
        order_date = request.form.get("order_date") or datetime.now().strftime("%Y-%m-%d")
        dt = pd.to_datetime(order_date, errors="coerce")
        if pd.isna(dt):
            dt = pd.Timestamp.now()
        sales = round(float(request.form.get("sales", 0) or 0), 2)
        profit = round(float(request.form.get("profit", 0) or 0), 2)
        discount = round(float(request.form.get("discount", 0) or 0), 2)
        quantity = int(request.form.get("quantity", 1) or 1)
        margin = round((profit / sales * 100.0) if sales > 0 else 0.0, 2)
        region = request.form.get("region", "West").strip()
        managers = {"West": "Anna Andreadi", "East": "Chuck Magee", "Central": "Kelly Williams", "South": "Cassandra Brandow"}

        order_id = request.form.get("order_id", "").strip() or f"CA-{dt.year}-{900000 + next_id}"
        customer_name = request.form.get("customer_name", "New Customer").strip()
        category = request.form.get("category", "Technology").strip()
        sub_category = request.form.get("sub_category", "Phones").strip()
        product_name = request.form.get("product_name", "Custom Added Item").strip()
        state = request.form.get("state", "California").strip()
        city = request.form.get("city", "Los Angeles").strip()
        segment = request.form.get("segment", "Consumer").strip()
        ship_mode = request.form.get("ship_mode", "Standard Class").strip()
        is_returned = request.form.get("is_returned", "No")

        conn.execute(
            """
            INSERT INTO orders (
                row_id, order_id, order_date, ship_date, ship_mode, customer_id, customer_name,
                segment, country, city, state, postal_code, region, product_id, category, sub_category,
                product_name, sales, quantity, discount, profit, order_year, order_month, order_month_name,
                order_quarter, shipping_days, profit_margin, is_profitable, discount_tier, order_size,
                regional_manager, is_returned, sales_outlier, profit_outlier
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                next_id, order_id, dt.strftime("%Y-%m-%d"), dt.strftime("%Y-%m-%d"), ship_mode,
                f"CU-{next_id}", customer_name, segment, "United States", city, state, "90001",
                region, f"PR-{next_id}", category, sub_category, product_name, sales, quantity,
                discount, profit, dt.year, dt.month, dt.strftime("%b"), f"Q{dt.quarter}", 3,
                margin, "Profitable" if profit > 0 else "Loss",
                "No Discount (0%)" if discount == 0 else ("Low (1-20%)" if discount <= 0.2 else "High (>40%)"),
                "Large ($200-$500)" if sales >= 200 else "Medium ($50-$200)",
                managers.get(region, "Unassigned"), is_returned, "Normal", "Normal",
            ),
        )
        log_audit(conn, "Add Record", session.get("admin_user", "admin"), f"Added order {order_id} ({customer_name}, ${sales:.2f}).")
        conn.commit()
        flash(f"Record {order_id} added to SQLite database!", "success")
    except Exception as exc:
        flash(f"Failed to add record: {exc}", "danger")
    finally:
        conn.close()
    return redirect(url_for("admin_records"))


@app.route("/admin/records/edit/<int:row_id>", methods=["POST"])
@admin_required
def admin_record_edit(row_id: int):
    conn = get_db()
    try:
        sales = round(float(request.form.get("sales", 0) or 0), 2)
        profit = round(float(request.form.get("profit", 0) or 0), 2)
        discount = round(float(request.form.get("discount", 0) or 0), 2)
        quantity = int(request.form.get("quantity", 1) or 1)
        is_returned = request.form.get("is_returned", "No")
        region = request.form.get("region", "West").strip()
        margin = round((profit / sales * 100.0) if sales > 0 else 0.0, 2)
        is_prof = "Profitable" if profit > 0 else "Loss"

        conn.execute(
            """
            UPDATE orders
            SET sales=?, profit=?, discount=?, quantity=?, is_returned=?, region=?,
                profit_margin=?, is_profitable=?
            WHERE row_id=?
            """,
            (sales, profit, discount, quantity, is_returned, region, margin, is_prof, row_id),
        )
        log_audit(conn, "Edit Record", session.get("admin_user", "admin"), f"Updated Row ID #{row_id} (Sales=${sales:.2f}, Profit=${profit:.2f}).")
        conn.commit()
        flash(f"Row #{row_id} updated successfully.", "success")
    except Exception as exc:
        flash(f"Update failed: {exc}", "danger")
    finally:
        conn.close()
    return redirect(url_for("admin_records"))


@app.route("/admin/records/delete/<int:row_id>", methods=["POST"])
@admin_required
def admin_record_delete(row_id: int):
    conn = get_db()
    try:
        row = conn.execute("SELECT order_id FROM orders WHERE row_id = ?", (row_id,)).fetchone()
        conn.execute("DELETE FROM orders WHERE row_id = ?", (row_id,))
        log_audit(
            conn,
            "Delete Record",
            session.get("admin_user", "admin"),
            f"Deleted Row ID #{row_id} ({row['order_id'] if row else 'unknown'}).",
        )
        conn.commit()
        flash(f"Row #{row_id} permanently deleted from SQLite.", "info")
    finally:
        conn.close()
    return redirect(url_for("admin_records"))


@app.route("/admin/settings", methods=["GET", "POST"])
@admin_required
def admin_settings():
    conn = get_db()
    try:
        if request.method == "POST":
            form_type = request.form.get("form_type", "settings")
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            if form_type == "settings":
                keys = [
                    "project_title", "tagline", "dataset_name", "github_repo", "live_link",
                    "databricks_workspace", "cloud_storage", "domain_vps", "database_engine",
                    "theme_default", "snow_default",
                ]
                for k in keys:
                    if k in request.form:
                        conn.execute(
                            "INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at",
                            (k, request.form[k].strip(), now),
                        )
                log_audit(conn, "Update Settings", session.get("admin_user", "admin"), "Updated connectivity links & project metadata.")
                conn.commit()
                flash("Project settings & connectivity configuration saved!", "success")
            elif form_type == "team":
                member_id = int(request.form.get("member_id", 0))
                role = request.form.get("role", "").strip()
                focus = request.form.get("focus", "").strip()
                badge = request.form.get("badge", "").strip()
                conn.execute(
                    "UPDATE team_members SET role=?, focus=?, badge=? WHERE id=?",
                    (role, focus, badge, member_id),
                )
                log_audit(conn, "Update Team", session.get("admin_user", "admin"), f"Updated role for Team Member ID #{member_id}.")
                conn.commit()
                flash("Team member details updated!", "success")
            return redirect(url_for("admin_settings"))

        settings = {r["key"]: r["value"] for r in conn.execute("SELECT key, value FROM settings").fetchall()}
        team = [dict(r) for r in conn.execute("SELECT * FROM team_members ORDER BY sort_order ASC").fetchall()]
    finally:
        conn.close()
    return render_template(
        "admin/settings.html",
        active_page="admin",
        admin_tab="settings",
        settings=settings,
        team=team,
    )


@app.route("/admin/logs")
@admin_required
def admin_logs():
    conn = get_db()
    try:
        logs = [dict(r) for r in conn.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT 150").fetchall()]
    finally:
        conn.close()
    return render_template("admin/logs.html", active_page="admin", admin_tab="logs", logs=logs)


ensure_initialized()

if __name__ == "__main__":
    app.run(debug=False, host="127.0.0.1", port=5000)
