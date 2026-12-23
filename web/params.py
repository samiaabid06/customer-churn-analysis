"""Reading and validating query-string input. Anything invalid falls back to a safe default."""
from __future__ import annotations

import math
import re

from flask import request

CUSTOMER_ID = re.compile(r"^[A-Za-z0-9-]{1,20}$")
_SEARCH_CHARS = re.compile(r"[^A-Za-z0-9-]")
MAX_IDS = 500


def number(name: str, default: float, low: float, high: float, kind=int):
    """Read a number from the query string and keep it inside its range."""
    raw = request.args.get(name, "")
    if raw == "":
        return kind(default)
    try:
        value = float(raw)
    except ValueError:
        return kind(default)
    return kind(min(max(value, low), high)) if math.isfinite(value) else kind(default)


def choice(name: str, allowed, default: str = "") -> str:
    value = request.args.get(name, default)
    return value if value in allowed else default


def search(name: str = "q") -> str:
    """Customer IDs only contain letters, digits and hyphens; drop everything else."""
    return _SEARCH_CHARS.sub("", request.args.get(name, ""))[:20]


def id_list(name: str = "ids") -> list[str]:
    raw = request.args.get(name, "")
    ids = [i.strip() for i in raw.split(",") if i.strip()]
    return list(dict.fromkeys(i for i in ids if CUSTOMER_ID.match(i)))[:MAX_IDS]
