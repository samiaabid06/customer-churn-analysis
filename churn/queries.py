"""Every SQL query the web app runs.

Column names can only come from the whitelists below (DIMENSIONS, FILTERS,
CUSTOMER_SORTS). Values always go in as bound parameters, so user input never
becomes part of the SQL text. Every query runs unchanged on SQLite and MySQL 8.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from sqlalchemy import Engine, text

DIMENSIONS = {
    "Contract": "Contract",
    "TenureGroup": "Time with the company",
    "ChargeGroup": "Monthly charge",
    "InternetService": "Internet service",
    "PaymentMethod": "Payment method",
    "TechSupport": "Tech support",
    "OnlineSecurity": "Online security",
    "PaperlessBilling": "Paperless billing",
    "SeniorCitizen": "Senior citizen",
    "Partner": "Has a partner",
    "Dependents": "Has dependents",
    "gender": "Gender",
}

# Dashboard filters: query-string key -> column.
FILTERS = {
    "contract": "Contract",
    "internet": "InternetService",
    "payment": "PaymentMethod",
    "tenure": "TenureGroup",
    "senior": "SeniorCitizen",
}
FILTER_LABELS = {
    "contract": ("Contract", "All contracts"),
    "internet": ("Internet service", "All services"),
    "payment": ("Payment method", "All methods"),
    "tenure": ("Time with the company", "Any tenure"),
    "senior": ("Senior citizen", "Everyone"),
}

# Ranges read best in their natural order, everything else from highest churn down.
_ORDER = {"TenureGroup": "MIN(tenure)", "ChargeGroup": "MIN(MonthlyCharges)"}

# A historical segment is rated only when it holds at least this many customers.
RISK_MIN_SEGMENT = 50
# Tier thresholds on the historical churn rate of a customer's segment.
RISK_TIERS = [("High", 40.0), ("Moderate", 20.0), ("Low", 0.0)]
TIER_NAMES = ["High", "Moderate", "Low", "Unrated"]

# Segment used for the transparent risk profile: contract x internet x tenure band.
_SEGMENT_KEYS = ("Contract", "InternetService", "TenureGroup")


def _rows(engine: Engine, sql: str, params: dict | None = None) -> list[dict]:
    with engine.connect() as conn:
        return [dict(r) for r in conn.execute(text(sql), params or {}).mappings()]


def _where(filters: dict | None, prefix: str = "WHERE") -> tuple[str, dict]:
    active = {k: v for k, v in (filters or {}).items() if k in FILTERS and v}
    if not active:
        return "", {}
    return f"{prefix} " + " AND ".join(f"{FILTERS[k]} = :f_{k}" for k in active), \
        {f"f_{k}": v for k, v in active.items()}


def _check(dimension: str) -> str:
    if dimension not in DIMENSIONS:
        raise ValueError(f"Unknown dimension: {dimension}")
    return dimension


def wilson_interval(churned: int, total: int, z: float = 1.96) -> tuple[float, float] | None:
    """95% Wilson score interval for a churn rate, in percent. Honest about small groups."""
    if not total:
        return None
    p = churned / total
    denom = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denom
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denom
    return 100 * max(0.0, centre - half), 100 * min(1.0, centre + half)


def reliability(total: int, interval: tuple[float, float] | None) -> str:
    """Plain-language label for how much weight a group's rate can bear."""
    if interval is None or total < 30:
        return "Too small"
    width = interval[1] - interval[0]
    if total < 100 or width > 15:
        return "Indicative"
    return "Reliable"


def risk_tier(rate: float | None, size: int) -> str:
    if rate is None or size < RISK_MIN_SEGMENT:
        return "Unrated"
    return next(name for name, floor in RISK_TIERS if rate >= floor)


# --------------------------------------------------------------------------- overview

def filter_options(engine: Engine) -> dict[str, list[str]]:
    out = {}
    for key, col in FILTERS.items():
        order = _ORDER.get(col, col)
        out[key] = [r["v"] for r in _rows(
            engine, f"SELECT {col} AS v FROM customers GROUP BY {col} ORDER BY {order}")]
    return out


def summary(engine: Engine, filters: dict | None = None) -> dict:
    where, params = _where(filters)
    row = _rows(engine, f"""
        SELECT COUNT(*) AS customers,
               COALESCE(SUM(ChurnFlag), 0) AS churned,
               COALESCE(SUM(MonthlyCharges), 0) AS revenue,
               COALESCE(SUM(CASE WHEN ChurnFlag = 1 THEN MonthlyCharges ELSE 0 END), 0) AS lost_revenue,
               AVG(CASE WHEN ChurnFlag = 1 THEN tenure END) AS tenure_left,
               AVG(CASE WHEN ChurnFlag = 0 THEN tenure END) AS tenure_stayed,
               AVG(CASE WHEN ChurnFlag = 1 THEN MonthlyCharges END) AS charge_left,
               AVG(CASE WHEN ChurnFlag = 0 THEN MonthlyCharges END) AS charge_stayed
        FROM customers {where}""", params)[0]
    out = {k: float(v) if v is not None else None for k, v in row.items()}
    out["customers"], out["churned"] = int(out["customers"]), int(out["churned"])
    total = out["customers"]
    out["retained"] = total - out["churned"]
    out["churn_rate"] = 100 * out["churned"] / total if total else None
    out["retention_rate"] = 100 - out["churn_rate"] if total else None
    out["retained_revenue"] = out["revenue"] - out["lost_revenue"]
    out["lost_share"] = 100 * out["lost_revenue"] / out["revenue"] if out["revenue"] else None
    return out


def churn_by(engine: Engine, dimension: str, filters: dict | None = None) -> list[dict]:
    """Churn, volume and revenue for each value of one dimension."""
    column = _check(dimension)
    where, params = _where(filters)
    rows = _rows(engine, f"""
        SELECT {column} AS label,
               COUNT(*) AS customers,
               SUM(ChurnFlag) AS churned,
               100.0 * SUM(ChurnFlag) / COUNT(*) AS churn_rate,
               SUM(MonthlyCharges) AS revenue,
               SUM(CASE WHEN ChurnFlag = 1 THEN MonthlyCharges ELSE 0 END) AS lost_revenue
        FROM customers {where}
        GROUP BY {column}
        ORDER BY {_ORDER.get(column, 'churn_rate DESC')}""", params)
    total = sum(int(r["customers"]) for r in rows) or 1
    lost_total = sum(float(r["lost_revenue"] or 0) for r in rows) or 1
    out = []
    for r in rows:
        r = _typed(r)
        r["share"] = 100 * r["customers"] / total
        r["lost_share"] = 100 * r["lost_revenue"] / lost_total
        out.append(r)
    return out


def tenure_curve(engine: Engine, filters: dict | None = None, width: int = 3,
                 min_size: int = 10) -> list[dict]:
    """Churn rate per block of `width` months. Small blocks get no rate."""
    where, params = _where(filters)
    rows = _rows(engine, f"""
        SELECT tenure, COUNT(*) AS customers, SUM(ChurnFlag) AS churned
        FROM customers {where} GROUP BY tenure""", params)
    blocks = [{"start": s, "end": s + width - 1, "customers": 0, "churned": 0}
              for s in range(1, 73, width)]
    for r in rows:
        if r["tenure"] >= 1:
            block = blocks[(r["tenure"] - 1) // width]
            block["customers"] += int(r["customers"])
            block["churned"] += int(r["churned"])
    for b in blocks:
        b["churn_rate"] = 100 * b["churned"] / b["customers"] if b["customers"] >= min_size else None
    return blocks


def insights(groups: dict[str, list[dict]], overall: dict, min_size: int = 100) -> list[dict]:
    """Rule-based observations computed from the grouped results, largest gap first.

    Only groups with at least `min_size` customers are compared, so a handful of
    customers never produces a headline."""
    out = []
    for dimension, rows in groups.items():
        big = [r for r in rows if r["customers"] >= min_size]
        if len(big) < 2:
            continue
        hi = max(big, key=lambda r: r["churn_rate"])
        lo = min(big, key=lambda r: r["churn_rate"])
        if hi["churn_rate"] - lo["churn_rate"] < 5:
            continue
        out.append({
            "dimension": dimension, "high": hi, "low": lo,
            "gap": hi["churn_rate"] - lo["churn_rate"],
            "ratio": hi["churn_rate"] / lo["churn_rate"] if lo["churn_rate"] else None,
            "lost_share": hi["lost_share"],
        })
    return sorted(out, key=lambda i: i["gap"], reverse=True)


# --------------------------------------------------------------------------- segments

SEGMENT_SORTS = {
    "churn": "churn_rate DESC, customers DESC",
    "customers": "customers DESC",
    "lost": "lost_revenue DESC",
}


def segments(engine: Engine, first: str, second: str, min_size: int = 100,
             filters: dict | None = None, sort: str = "churn") -> list[dict]:
    """Churn for every combination of two dimensions, with a rank by churn rate."""
    a, b = _check(first), _check(second)
    if a == b:
        raise ValueError("Choose two different dimensions")
    order = SEGMENT_SORTS.get(sort, SEGMENT_SORTS["churn"])
    where, params = _where(filters)
    rows = _rows(engine, f"""
        WITH grouped AS (
            SELECT {a} AS first_value_, {b} AS second_value_,
                   COUNT(*) AS customers,
                   SUM(ChurnFlag) AS churned,
                   100.0 * SUM(ChurnFlag) / COUNT(*) AS churn_rate,
                   SUM(MonthlyCharges) AS revenue,
                   SUM(CASE WHEN ChurnFlag = 1 THEN MonthlyCharges ELSE 0 END) AS lost_revenue
            FROM customers {where}
            GROUP BY {a}, {b}
            HAVING COUNT(*) >= :min_size
        )
        SELECT first_value_ AS first, second_value_ AS second, customers, churned, churn_rate,
               revenue, lost_revenue,
               RANK() OVER (ORDER BY churn_rate DESC) AS position
        FROM grouped
        ORDER BY {order}, position""", {"min_size": min_size, **params})
    out = []
    for r in rows:
        r = _typed(r)
        r["position"] = int(r["position"])
        r["interval"] = wilson_interval(r["churned"], r["customers"])
        r["reliability"] = reliability(r["customers"], r["interval"])
        out.append(r)
    return out


def segment_matrix(engine: Engine, first: str, second: str, filters: dict | None = None) -> dict:
    """Every combination (no size floor) as a grid, for the heatmap view."""
    a, b = _check(first), _check(second)
    if a == b:
        raise ValueError("Choose two different dimensions")
    where, params = _where(filters)
    rows = _rows(engine, f"""
        SELECT {a} AS r, {b} AS c, COUNT(*) AS customers, SUM(ChurnFlag) AS churned
        FROM customers {where} GROUP BY {a}, {b}""", params)
    order_a = [r["label"] for r in churn_by(engine, a, filters)]
    order_b = [r["label"] for r in churn_by(engine, b, filters)]
    cells = {(r["r"], r["c"]): {"customers": int(r["customers"]), "churned": int(r["churned"]),
                                "churn_rate": 100 * int(r["churned"]) / int(r["customers"])}
             for r in rows}
    return {"rows": order_a, "cols": order_b, "cells": cells}


# --------------------------------------------------------------------------- customers

CUSTOMER_SORTS = {
    "charge": "MonthlyCharges DESC, customerID",
    "risk": "seg_rate DESC, MonthlyCharges DESC, customerID",
    "tenure": "tenure ASC, MonthlyCharges DESC, customerID",
    "id": "customerID",
}
CUSTOMER_FIELDS = ["customerID", "tenure", "MonthlyCharges", "TotalCharges", "Contract",
                   "InternetService", "TechSupport", "OnlineSecurity", "PaymentMethod",
                   "PaperlessBilling", "SeniorCitizen"]
_EXTRA_CUSTOMER_FILTERS = {"internet": "InternetService", "payment": "PaymentMethod",
                           "techsupport": "TechSupport"}


@dataclass
class CustomerFilter:
    """Criteria for the customers-to-contact list. Defaults are the campaign shortlist."""
    contract: str = "Month-to-month"          # "" means any contract
    max_tenure: int = 12
    min_charge: float = 70.0
    max_charge: float = 120.0
    internet: str = ""
    payment: str = ""
    techsupport: str = ""
    tier: str = ""
    search: str = ""
    ids: list[str] = field(default_factory=list)

    def sql(self) -> tuple[str, dict]:
        """WHERE clause over the joined customer/segment rows (aliases c and seg)."""
        parts = ["c.tenure <= :max_tenure", "c.MonthlyCharges >= :min_charge",
                 "c.MonthlyCharges <= :max_charge"]
        params: dict = {"max_tenure": self.max_tenure, "min_charge": self.min_charge,
                        "max_charge": self.max_charge}
        if self.contract:
            parts.append("c.Contract = :contract")
            params["contract"] = self.contract
        for key, col in _EXTRA_CUSTOMER_FILTERS.items():
            if getattr(self, key):
                parts.append(f"c.{col} = :{key}")
                params[key] = getattr(self, key)
        if self.search:
            # "!" as the LIKE escape character works the same on SQLite and MySQL.
            escaped = self.search.replace("!", "!!").replace("%", "!%").replace("_", "!_")
            parts.append("UPPER(c.customerID) LIKE :search ESCAPE '!'")
            params["search"] = f"%{escaped.upper()}%"
        if self.tier:
            parts.append(f"({_TIER_SQL}) = :tier")
            params["tier"] = self.tier
        if self.ids:
            names = [f"id_{i}" for i in range(len(self.ids))]
            parts.append(f"c.customerID IN ({', '.join(':' + n for n in names)})")
            params |= dict(zip(names, self.ids))
        return " AND ".join(parts), params


_TIER_SQL = (f"CASE WHEN seg.seg_size < {RISK_MIN_SEGMENT} THEN 'Unrated' "
             + " ".join(f"WHEN seg.seg_rate >= {floor} THEN '{name}'" for name, floor in RISK_TIERS[:-1])
             + f" ELSE '{RISK_TIERS[-1][0]}' END")

_SEGMENT_CTE = f"""
    WITH seg AS (
        SELECT {', '.join(f'{k} AS s_{k}' for k in _SEGMENT_KEYS)},
               COUNT(*) AS seg_size,
               100.0 * SUM(ChurnFlag) / COUNT(*) AS seg_rate
        FROM customers GROUP BY {', '.join(_SEGMENT_KEYS)}
    )"""
_SEGMENT_JOIN = "JOIN seg ON " + " AND ".join(f"c.{k} = seg.s_{k}" for k in _SEGMENT_KEYS)


def customer_profile_summary(engine: Engine, crit: CustomerFilter) -> dict:
    """How everyone matching the criteria has behaved, and what current customers pay."""
    where, params = crit.sql()
    r = _rows(engine, f"""{_SEGMENT_CTE}
        SELECT COUNT(*) AS ever,
               COALESCE(SUM(c.ChurnFlag), 0) AS churned,
               COALESCE(SUM(CASE WHEN c.ChurnFlag = 0 THEN c.MonthlyCharges ELSE 0 END), 0) AS revenue,
               AVG(CASE WHEN c.ChurnFlag = 0 THEN c.tenure END) AS avg_tenure
        FROM customers c {_SEGMENT_JOIN} WHERE {where}""", params)[0]
    ever, churned = int(r["ever"]), int(r["churned"])
    return {"active": ever - churned, "churned": churned, "revenue": float(r["revenue"]),
            "avg_tenure": float(r["avg_tenure"]) if r["avg_tenure"] is not None else None,
            "churn_rate": 100 * churned / ever if ever else None}


def find_customers(engine: Engine, crit: CustomerFilter, sort: str = "charge",
                   limit: int | None = None, offset: int = 0) -> list[dict]:
    """Active customers matching the criteria, with their segment's historical churn rate."""
    where, params = crit.sql()
    page = ""
    if limit is not None:
        page = "LIMIT :limit OFFSET :offset"
        params |= {"limit": limit, "offset": offset}
    order = CUSTOMER_SORTS.get(sort, CUSTOMER_SORTS["charge"])
    rows = _rows(engine, f"""{_SEGMENT_CTE}
        SELECT {', '.join('c.' + f for f in CUSTOMER_FIELDS)},
               seg.seg_rate, seg.seg_size, {_TIER_SQL} AS tier
        FROM customers c {_SEGMENT_JOIN}
        WHERE c.ChurnFlag = 0 AND {where}
        ORDER BY {order} {page}""", params)
    for r in rows:
        r["seg_rate"], r["seg_size"] = float(r["seg_rate"]), int(r["seg_size"])
    return rows


def tier_breakdown(engine: Engine, crit: CustomerFilter | None = None) -> list[dict]:
    """Active customers and their monthly revenue in each risk tier."""
    crit = crit or CustomerFilter(contract="", max_tenure=72, min_charge=0)
    where, params = crit.sql()
    rows = _rows(engine, f"""{_SEGMENT_CTE}
        SELECT tier, COUNT(*) AS customers, SUM(MonthlyCharges) AS revenue,
               SUM(seg_rate * MonthlyCharges) / SUM(MonthlyCharges) AS weighted_rate
        FROM (SELECT c.MonthlyCharges, seg.seg_rate, {_TIER_SQL} AS tier
              FROM customers c {_SEGMENT_JOIN}
              WHERE c.ChurnFlag = 0 AND {where}) t
        GROUP BY tier""", params)
    found = {r["tier"]: r for r in rows}
    return [{"tier": t, "customers": int(found[t]["customers"]) if t in found else 0,
             "revenue": float(found[t]["revenue"]) if t in found else 0.0}
            for t in TIER_NAMES]


def customer(engine: Engine, customer_id: str) -> dict | None:
    rows = _rows(engine, f"""{_SEGMENT_CTE}
        SELECT c.*, seg.seg_rate, seg.seg_size, {_TIER_SQL} AS tier
        FROM customers c {_SEGMENT_JOIN} WHERE c.customerID = :id""", {"id": customer_id})
    if not rows:
        return None
    r = rows[0]
    r["seg_rate"], r["seg_size"] = float(r["seg_rate"]), int(r["seg_size"])
    return r


def peer_rates(engine: Engine, person: dict, dimensions: list[str]) -> list[dict]:
    """Historical churn of customers who share each attribute with this person."""
    out = []
    for dim in dimensions:
        column = _check(dim)
        r = _rows(engine, f"""
            SELECT COUNT(*) AS customers, SUM(ChurnFlag) AS churned
            FROM customers WHERE {column} = :v""", {"v": person[column]})[0]
        n, k = int(r["customers"]), int(r["churned"] or 0)
        out.append({"dimension": dim, "value": person[column], "customers": n,
                    "churn_rate": 100 * k / n if n else None})
    return out


# Kept for compatibility with earlier code and the SQL file.
def profile_summary(engine: Engine, contract: str, max_tenure: int, min_charge: float) -> dict:
    return customer_profile_summary(engine, CustomerFilter(contract, max_tenure, min_charge))


def active_customers(engine: Engine, contract: str, max_tenure: int, min_charge: float,
                     limit: int | None = None, offset: int = 0) -> list[dict]:
    return find_customers(engine, CustomerFilter(contract, max_tenure, min_charge),
                          limit=limit, offset=offset)


def _typed(row: dict) -> dict:
    out = {**row, "customers": int(row["customers"]), "churned": int(row["churned"]),
           "churn_rate": float(row["churn_rate"])}
    for key in ("revenue", "lost_revenue"):
        if key in row:
            out[key] = float(row[key] or 0)
    return out
