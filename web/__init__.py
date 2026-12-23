"""Flask app: reads the database through churn.queries and renders the pages.

The app is read-only. It never writes to the database, so it runs the same on a
local SQLite file, a MySQL server or the read-only snapshot used on Vercel.
"""
from __future__ import annotations

import csv
import hashlib
import io
import logging
import math
from datetime import date

from flask import Flask, Response, abort, jsonify, render_template, request, url_for
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from churn import queries as q
from churn.config import LOG_LEVEL, ROOT
from churn.database import dataset_status, get_engine
from web import formatting, params

PAGE_SIZE = 25
CONTRACTS = ["Month-to-month", "One year", "Two year"]
STATIC_DIR = ROOT / "public" / "static"

OVERVIEW_GROUPS = ["Contract", "TenureGroup", "InternetService", "PaymentMethod", "TechSupport",
                   "OnlineSecurity", "ChargeGroup", "SeniorCitizen", "PaperlessBilling"]
PEER_DIMENSIONS = ["Contract", "TenureGroup", "InternetService", "PaymentMethod",
                   "TechSupport", "OnlineSecurity", "PaperlessBilling", "SeniorCitizen"]
CSV_COLUMNS = q.CUSTOMER_FIELDS + ["seg_rate", "seg_size", "tier"]
CSV_HEADERS = ["Customer ID", "Tenure (months)", "Monthly charge ($)", "Total charges ($)",
               "Contract", "Internet service", "Tech support", "Online security",
               "Payment method", "Paperless billing", "Senior citizen",
               "Segment churn rate (%)", "Segment size", "Risk tier"]

log = logging.getLogger("churn.web")


def _csv_safe(value):
    """Stop spreadsheet apps from treating a cell as a formula (CSV injection)."""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def _csv_response(rows: list[list], filename: str) -> Response:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerows([[_csv_safe(v) for v in row] for row in rows])
    # A byte-order mark lets Excel detect UTF-8 correctly.
    return Response("\ufeff" + out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"',
                             "Cache-Control": "no-store"})


def _asset_versions() -> dict[str, str]:
    versions = {}
    for name in ("style.css", "app.js"):
        try:
            versions[name] = hashlib.sha256((STATIC_DIR / name).read_bytes()).hexdigest()[:10]
        except OSError:
            versions[name] = "1"
    return versions


def create_app(database_url: str | None = None) -> Flask:
    app = Flask(__name__, static_folder=str(STATIC_DIR), static_url_path="/static")
    logging.basicConfig(level=LOG_LEVEL, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    engine = get_engine(database_url)
    read_only = "mode=ro" in str(engine.url)
    formatting.register(app)
    versions = _asset_versions()
    status_cache: dict = {}

    def status() -> dict:
        if not status_cache:
            status_cache.update(dataset_status(engine))
        source = "SQLite snapshot (read-only)" if read_only else {
            "sqlite": "SQLite", "mysql": "MySQL"}.get(engine.dialect.name, engine.dialect.name)
        return {**status_cache, "source": source}

    @app.context_processor
    def globals_():
        def asset(name):
            return url_for("static", filename=name, v=versions.get(name, "1"))
        return {"asset": asset, "status": status(), "dims": q.DIMENSIONS}

    def chosen_filters() -> tuple[dict, dict]:
        options = q.filter_options(engine)
        return options, {k: params.choice(k, options[k], "") for k in q.FILTERS}

    # ------------------------------------------------------------------ pages

    @app.get("/")
    def overview():
        options, chosen = chosen_filters()
        s = q.summary(engine, chosen)
        overall = q.summary(engine)
        groups = {g: q.churn_by(engine, g, chosen) for g in OVERVIEW_GROUPS}
        curve = q.tenure_curve(engine, chosen)
        rates = [b["churn_rate"] or 0 for b in curve]
        return render_template(
            "overview.html", options=options, chosen=chosen, filtered=any(chosen.values()),
            labels=q.FILTER_LABELS, s=s, overall=overall, groups=groups, curve=curve,
            curve_max=max(60, math.ceil(max(rates, default=0) / 20) * 20),
            insights=q.insights(groups, s)[:4] if s["customers"] else [],
        )

    @app.get("/summary")
    def summary():
        overall = q.summary(engine)
        groups = {g: q.churn_by(engine, g) for g in OVERVIEW_GROUPS}
        top = q.segments(engine, "Contract", "InternetService", 100)
        shortlist = q.customer_profile_summary(engine, q.CustomerFilter())
        return render_template(
            "summary.html", s=overall, groups=groups, insights=q.insights(groups, overall),
            tiers=q.tier_breakdown(engine), top=top[0] if top else None, shortlist=shortlist,
            risk_min=q.RISK_MIN_SEGMENT, today=date.today())

    @app.get("/segments")
    def segments():
        options, chosen = chosen_filters()
        first = params.choice("first", q.DIMENSIONS, "Contract")
        second = params.choice("second", q.DIMENSIONS, "InternetService")
        size = params.number("min_size", 100, 1, 5000)
        sort = params.choice("sort", q.SEGMENT_SORTS, "churn")
        base = q.summary(engine, chosen)
        rows, matrix = [], None
        if first != second:
            rows = q.segments(engine, first, second, size, chosen, sort)
            matrix = q.segment_matrix(engine, first, second, chosen)
        top = max(rows, key=lambda r: r["churn_rate"]) if rows else None
        return render_template(
            "segments.html", options=options, chosen=chosen, filtered=any(chosen.values()),
            labels=q.FILTER_LABELS, first=first, second=second, min_size=size, sort=sort,
            rows=rows, top=top, matrix=matrix, base=base, overall=q.summary(engine),
            max_customers=max((r["customers"] for r in rows), default=1))

    def customer_filter() -> tuple[q.CustomerFilter, dict]:
        contract = params.choice("contract", CONTRACTS + ["all"], "Month-to-month")
        min_charge = params.number("min_charge", 70, 0, 120, float)
        crit = q.CustomerFilter(
            contract="" if contract == "all" else contract,
            max_tenure=params.number("max_tenure", 12, 0, 72),
            min_charge=min_charge,
            max_charge=max(min_charge, params.number("max_charge", 120, 0, 120, float)),
            internet=params.choice("internet", ["DSL", "Fiber optic", "No"]),
            payment=params.choice("payment", ["Electronic check", "Mailed check",
                                              "Bank transfer (automatic)", "Credit card (automatic)"]),
            techsupport=params.choice("techsupport", ["Yes", "No", "No internet service"]),
            tier=params.choice("tier", q.TIER_NAMES),
            search=params.search(),
            ids=params.id_list(),
        )
        # The query-string form of the criteria, to keep them in links and exports.
        state = {"contract": contract, "max_tenure": crit.max_tenure,
                 "min_charge": f"{crit.min_charge:g}", "max_charge": f"{crit.max_charge:g}"}
        for key in ("internet", "payment", "techsupport", "tier"):
            if getattr(crit, key):
                state[key] = getattr(crit, key)
        if crit.search:
            state["q"] = crit.search
        return crit, state

    @app.get("/customers")
    def customers():
        crit, state = customer_filter()
        sort = params.choice("sort", q.CUSTOMER_SORTS, "charge")
        info = q.customer_profile_summary(engine, crit)
        pages = max(1, math.ceil(info["active"] / PAGE_SIZE))
        page = params.number("page", 1, 1, pages)
        rows = q.find_customers(engine, crit, sort, limit=PAGE_SIZE, offset=(page - 1) * PAGE_SIZE)
        is_default = state == {"contract": "Month-to-month", "max_tenure": 12,
                               "min_charge": "70", "max_charge": "120"}
        return render_template(
            "customers.html", contracts=CONTRACTS, crit=crit, state=state, sort=sort, info=info,
            rows=rows, page=page, pages=pages, page_size=PAGE_SIZE, overall=q.summary(engine),
            tiers=q.tier_breakdown(engine, crit), is_default=is_default, risk_min=q.RISK_MIN_SEGMENT)

    @app.get("/customers/<customer_id>")
    def customer_detail(customer_id: str):
        if not params.CUSTOMER_ID.match(customer_id):
            abort(404)
        person = q.customer(engine, customer_id)
        if person is None:
            abort(404)
        if person["ChurnFlag"] == 1:
            return render_template(
                "message.html", title="This customer has already left",
                body="Customers who have churned are not on the contact list, so their profile "
                     "is not shown here."), 404
        # Only link back to our own customer list, never to another site.
        back = request.args.get("back", "")
        if not back.startswith("/customers?") or "//" in back or "\\" in back:
            back = url_for("customers")
        return render_template("customer.html", c=person, overall=q.summary(engine),
                               peers=q.peer_rates(engine, person, PEER_DIMENSIONS),
                               risk_min=q.RISK_MIN_SEGMENT, back=back)

    @app.get("/customers.csv")
    def customers_csv():
        crit, _ = customer_filter()
        sort = params.choice("sort", q.CUSTOMER_SORTS, "charge")
        rows = q.find_customers(engine, crit, sort)
        body = [CSV_HEADERS] + [[round(r[c], 1) if c == "seg_rate" else r[c] for c in CSV_COLUMNS]
                                for r in rows]
        suffix = "selected" if crit.ids else "filtered"
        log.info("CSV export: %s customers (%s)", len(rows), suffix)
        resp = _csv_response(body, f"customers_to_contact_{suffix}_{date.today().isoformat()}.csv")
        resp.headers["X-Row-Count"] = str(len(rows))
        return resp

    @app.get("/report.csv")
    def report_csv():
        s = q.summary(engine)
        rows = [["Section", "Group", "Value", "Customers", "Churned", "Churn rate (%)",
                 "Monthly revenue ($)", "Monthly revenue lost ($)", "Share of revenue lost (%)"]]
        rows += [["Headline", "Total customers", s["customers"], "", "", "", "", "", ""],
                 ["Headline", "Churned customers", s["churned"], "", "", "", "", "", ""],
                 ["Headline", "Retained customers", s["retained"], "", "", "", "", "", ""],
                 ["Headline", "Churn rate (%)", round(s["churn_rate"], 2), "", "", "", "", "", ""],
                 ["Headline", "Monthly revenue ($)", round(s["revenue"], 2), "", "", "", "", "", ""],
                 ["Headline", "Monthly revenue lost ($)", round(s["lost_revenue"], 2), "", "", "", "", "", ""],
                 ["Headline", "Revenue lost (%)", round(s["lost_share"], 2), "", "", "", "", "", ""]]
        for g in OVERVIEW_GROUPS:
            for r in q.churn_by(engine, g):
                rows.append([q.DIMENSIONS[g], formatting.display_name(r["label"], g), "",
                             r["customers"], r["churned"], round(r["churn_rate"], 2),
                             round(r["revenue"], 2), round(r["lost_revenue"], 2),
                             round(r["lost_share"], 2)])
        for t in q.tier_breakdown(engine):
            rows.append(["Active customers by risk tier", t["tier"], "", t["customers"], "", "",
                         round(t["revenue"], 2), "", ""])
        return _csv_response(rows, f"churn_executive_report_{date.today().isoformat()}.csv")

    @app.get("/method")
    def method():
        return render_template("method.html", s=q.summary(engine), risk_min=q.RISK_MIN_SEGMENT,
                               tiers=q.RISK_TIERS)

    @app.get("/health")
    def health():
        with engine.connect() as conn:
            count = conn.execute(text("SELECT COUNT(*) FROM customers")).scalar_one()
        return jsonify({"status": "ok", "customers": int(count), **status()})

    # ------------------------------------------------------------------ plumbing

    @app.after_request
    def security_headers(resp: Response) -> Response:
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        resp.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; font-src 'self'; frame-ancestors 'none'; base-uri 'self'; "
            "form-action 'self'")
        return resp

    @app.errorhandler(404)
    def not_found(_):
        return render_template("message.html", title="This page does not exist",
                               body="Use the navigation to go back to the analysis."), 404

    @app.errorhandler(SQLAlchemyError)
    def database_error(error):
        log.error("Database error: %s", error)
        return render_template("message.html", title="The database is not ready",
                               body="Run python run_pipeline.py, then reload this page. If you use MySQL, "
                                    "check that the server is running and DATABASE_URL is correct."), 503

    @app.errorhandler(500)
    def server_error(error):
        log.exception("Unhandled error: %s", error)
        return render_template("message.html", title="Something went wrong",
                               body="The error has been logged. Try again, or go back to the overview."), 500

    return app
