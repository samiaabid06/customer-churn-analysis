"""Jinja filters and display names."""
from __future__ import annotations

from datetime import datetime

# Raw values such as "No" are unclear on their own, so give them a full name.
_NAMES = {
    "Low (<=35)": "Up to $35", "Medium (35-70)": "$35 to $70", "High (>70)": "Over $70",
    **{g: f"{g.replace('-', '–')} months" for g in ("0-12", "13-24", "25-48", "49-72")},
}
_COLUMN_NAMES = {
    ("InternetService", "No"): "No internet",
    ("TechSupport", "No internet service"): "No internet",
    ("OnlineSecurity", "No internet service"): "No internet",
    ("TechSupport", "No"): "No tech support",
    ("TechSupport", "Yes"): "Has tech support",
    ("OnlineSecurity", "No"): "No online security",
    ("OnlineSecurity", "Yes"): "Has online security",
    ("SeniorCitizen", "Yes"): "Senior",
    ("SeniorCitizen", "No"): "Not senior",
    ("PaperlessBilling", "Yes"): "Paperless",
    ("PaperlessBilling", "No"): "Paper bill",
    ("Partner", "Yes"): "Has partner",
    ("Partner", "No"): "No partner",
    ("Dependents", "Yes"): "Has dependents",
    ("Dependents", "No"): "No dependents",
}
_SHORT_FILTER = {"internet": "InternetService", "tenure": "TenureGroup", "senior": "SeniorCitizen",
                 "payment": "PaymentMethod", "contract": "Contract", "techsupport": "TechSupport"}


def display_name(value, column: str = "") -> str:
    column = _SHORT_FILTER.get(column, column)
    return _COLUMN_NAMES.get((column, value)) or _NAMES.get(value, value)


def pct(value, digits: int = 1) -> str:
    return "n/a" if value is None else f"{value:.{digits}f}%"


def money(value) -> str:
    return "n/a" if value is None else f"${value:,.0f}"


def cents(value) -> str:
    return "n/a" if value is None else f"${value:,.2f}"


def num(value) -> str:
    return "n/a" if value is None else f"{value:,.0f}"


def when(value: str | None) -> str:
    if not value:
        return "unknown"
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").strftime("%d %b %Y, %H:%M UTC")
    except ValueError:
        return value


def register(app) -> None:
    f = app.jinja_env.filters
    f["name"], f["pct"], f["money"], f["cents"], f["num"], f["when"] = (
        display_name, pct, money, cents, num, when)
