"""Five-year sponsor screening model. Currency in USD millions, rates in percent."""

from __future__ import annotations

import math
from datetime import date
from typing import Any

Deal = dict[str, Any]
Result = dict[str, Any]
EPS = 1e-9
HOLD = 5
DEFAULTS = {
    "sub": 0,
    "subRate": 11,
    "amort": 0,
    "sweep": 100,
    "tx": 0,
    "maxLev": 10,
    "minCover": 1,
    "spread": -1,
}


def require(ok: object) -> None:
    if not ok:
        raise ValueError("Invalid deal or workspace input")


def project(d: Deal, e: float, r: float) -> Result:
    """Run one case. Retain deficits as visible shortfalls, never as debt draws."""
    d = DEFAULTS | d
    sub = d["sub"]
    initial = senior = d["debt"] - sub
    fees = d["ev"] * d["tx"] / 100
    entry = d["ev"] + fees - d["debt"]
    cash = 0.0
    issues: list[str] = []
    schedule: list[Result] = []
    years: list[list[float]] = []
    ratios: list[float] = []
    if d["debt"] / e > d["maxLev"] + EPS:
        issues.append("Entry leverage exceeds the limit")
    for year in range(1, HOLD + 1):
        earnings = e * (1 + d["growth"] / 100) ** year
        opening = senior
        senior_interest = opening * r / 100
        sub_interest = sub * d["subRate"] / 100
        interest = senior_interest + sub_interest
        flow = earnings * d["conversion"] / 100 - interest
        required = min(opening, initial * d["amort"] / 100)
        sweep = min(opening - required, max(0, flow - required) * d["sweep"] / 100)
        senior = opening - required - sweep
        debt = senior + sub
        cash += flow - required - sweep
        leverage = debt / earnings
        coverage = earnings / interest if interest > 0 else None
        if coverage is not None:
            ratios.append(coverage)
            if coverage < d["minCover"] - EPS:
                issues.append(f"Year {year} interest coverage below minimum")
        if leverage > d["maxLev"] + EPS:
            issues.append(f"Year {year} leverage exceeds the limit")
        if cash < -EPS:
            issues.append(f"Year {year} funding shortfall of ${-cash:.2f}M")
        years.append([year, earnings, interest, flow, debt, cash])
        schedule.append(
            {
                "year": year,
                "ebitda": earnings,
                "opening": opening,
                "senior_interest": senior_interest,
                "sub_interest": sub_interest,
                "interest": interest,
                "flow": flow,
                "required": required,
                "sweep": sweep,
                "senior": senior,
                "sub": sub,
                "debt": debt,
                "cash": cash,
                "leverage": leverage,
                "coverage": coverage,
                "shortfall": max(0, -cash),
            }
        )
    exit_ev = earnings * d["x"]
    exit_equity = max(0, exit_ev - debt + cash)
    multiple = exit_equity / entry
    return {
        "years": years,
        "schedule": schedule,
        "issues": issues,
        "min_coverage": min(ratios, default=None),
        "exit_equity": exit_equity,
        "entry_equity": entry,
        "exit_ev": exit_ev,
        "fees": fees,
        "entry_multiple": d["ev"] / e,
        "entry_leverage": d["debt"] / e,
        "multiple": multiple,
        "irr": 100 * (multiple ** (1 / HOLD) - 1),
    }


def gap_at(value: float, hurdle: float) -> float:
    """Treat floating-point residue at either status boundary as equality."""
    difference = value - hurdle
    for boundary in (0, -2):
        if abs(difference - boundary) < EPS:
            return boundary
    return difference


def passes(d: Deal, bp: float) -> bool:
    m = project(d, d["e"], bp / 100)
    return not m["issues"] and gap_at(m["irr"], d["h"]) >= 0


def rate_limit(d: Deal) -> int | None:
    """Highest feasible whole bp. No floating tranche returns None."""
    if d["debt"] == d.get("sub", 0):
        return None
    if not passes(d, 0):
        return -1
    low, high = 0, 11001
    while high - low > 1:
        mid = (low + high) // 2
        if passes(d, mid):
            low = mid
        else:
            high = mid
    return low


def refined_limit(d: Deal, whole: int | None) -> float | None:
    """Bracket the continuous cutoff within one millionth of a basis point."""
    if whole is None or whole in (-1, 11000):
        return whole
    low, high = float(whole), float(whole + 1)
    for _ in range(20):
        mid = (low + high) / 2
        if passes(d, mid):
            low = mid
        else:
            high = mid
    return low


def screen(
    d: Deal, bps: int, *, full: bool = True, benchmark: float | None = None
) -> Result:
    """Reprice senior debt only. Use the manual quote if no benchmark was supplied."""
    d = DEFAULTS | d
    linked = benchmark is not None and d["spread"] >= 0
    quote = benchmark + d["spread"] / 100 if linked else d["r"]
    rate = max(0, quote + bps / 100)
    original = project(d, d["oldE"], d["oldR"])
    old = original["irr"]
    mid = project(d, d["e"], d["oldR"])["irr"]
    m = project(d, d["e"], rate)
    now = m["irr"]
    gap = gap_at(now, d["h"])
    old_gap = gap_at(old, d["h"])
    ready = (
        gap >= 0 and old_gap < 0 and d["block"] == "Return hurdle" and not m["issues"]
    )
    status = "Revisit" if ready else "Monitor" if gap >= -2 else "Parked"
    # Price changes sponsor equity and EV-based fees, but not debt or credit ratios.
    ceiling = (d["debt"] + m["exit_equity"] / (1 + d["h"] / 100) ** HOLD) / (
        1 + d["tx"] / 100
    )
    whole = rate_limit(d) if full else None
    return {
        "rate_limit": whole,
        "limit_bp": refined_limit(d, whole),
        "original_gap": old_gap,
        "rate": rate,
        "old": old,
        "mid": mid,
        "m": m,
        "now": now,
        "gap": gap,
        "status": status,
        "fees": d["ev"] * d["fee"] / 100,
        "ceiling": ceiling,
        "linked": linked,
        "original_issues": original["issues"],
    }


def sensitivity(d: Deal, rate: float) -> Result:
    """Hold absolute tranche sizes fixed. Null cells fail credit or pricing checks."""
    steps = range(-2, 3)
    entries = [d["ev"] / d["e"] + step * 0.5 for step in steps]
    exits = [d["x"] + step * 0.5 for step in steps]
    rates = [max(0, rate + step) for step in steps]
    earnings = [d["e"] * (1 + step / 10) for step in steps]

    def value(ev: float, x: float, e: float, r: float) -> float | None:
        if ev <= d["debt"] or x <= 0:
            return None
        result = project(dict(d, ev=ev, x=x), e, r)
        return None if result["issues"] else result["irr"]

    return {
        "multiples": {
            "rows": entries,
            "cols": exits,
            "values": [
                [value(entry * d["e"], x, d["e"], rate) for x in exits]
                for entry in entries
            ],
        },
        "funding": {
            "rows": rates,
            "cols": earnings,
            "values": [[value(d["ev"], d["x"], e, r) for e in earnings] for r in rates],
        },
    }


def clean(d: Deal) -> Deal:
    require(isinstance(d, dict))
    d = DEFAULTS | d
    fields = {
        "name": 70,
        "buyer": 70,
        "sector": 70,
        "date": 10,
        "asof": 10,
        "note": 4500,
        "source": 300,
        "block": 40,
    }
    for k, n in fields.items():
        require(isinstance(d[k], str) and d[k].strip() and len(d[k]) <= n)
        require("\x00" not in d[k])
        d[k].encode("utf-8")
    require(d["block"] in ("Return hurdle", "Other unresolved issue"))
    for k in ("date", "asof"):
        require(date.fromisoformat(d[k]).isoformat() == d[k])
    require(d["date"] <= d["asof"])
    limits = {
        "ev": (0.001, 1e7),
        "debt": (0, 1e7),
        "oldE": (0.001, 1e7),
        "e": (0.001, 1e7),
        "oldR": (0, 100),
        "r": (0, 100),
        "growth": (-99, 100),
        "conversion": (0, 100),
        "x": (0.001, 100),
        "h": (0, 100),
        "fee": (0, 100),
        "sub": (0, 1e7),
        "subRate": (0, 100),
        "amort": (0, 100),
        "sweep": (0, 100),
        "tx": (0, 100),
        "maxLev": (0, 100),
        "minCover": (0, 100),
        "spread": (-1, 10000),
    }
    for k, (low, high) in limits.items():
        v = d[k]
        require(type(v) in (float, int) and low <= v <= high and math.isfinite(v))
    require(type(d["spread"]) is int and d["sub"] <= d["debt"])
    require(
        d["ev"] - d["debt"] >= 0.000001 and type(d["id"]) is int and 0 < d["id"] < 2**53
    )
    require(type(d.get("saved", False)) is bool)
    out = {k: d[k] for k in (*fields, *limits)}
    out.update(id=d["id"], saved=d.get("saved", False))
    a = d.get("ai")
    if a:
        require(isinstance(a, dict))
        keys = ["reason", "question", "evidence"]
        keys.extend(k for k in ("blocker", "price_gap", "reopen", "method") if k in a)
        require(all(isinstance(a[k], str) and len(a[k]) <= 4500 for k in keys))
        require(a["evidence"] in d["note"])
        out["ai"] = {k: a[k] for k in keys}
    return out


def validate(space: Result) -> Result:
    require(
        isinstance(space, dict)
        and type(space["bps"]) is int
        and abs(space["bps"]) <= 1000
    )
    require(isinstance(space["rows"], list) and len(space["rows"]) <= 500)
    rows = list(map(clean, space["rows"]))
    require(len({r["id"] for r in rows}) == len(rows))
    return {"rows": rows, "bps": space["bps"]}


def scenario(space: Result, shift: int, benchmark: float | None = None) -> Result:
    require(type(shift) is int and abs(shift) <= 1000)
    before, after, moves = [], [], []
    for d in space["rows"]:
        a = screen(d, space["bps"], full=False, benchmark=benchmark)
        b = screen(d, shift, full=False, benchmark=benchmark)
        if a["status"] == "Revisit":
            before.append(a["fees"])
        if b["status"] == "Revisit":
            after.append(b["fees"])
        if a["status"] != b["status"]:
            moves.append(
                {
                    "name": d["name"],
                    "buyer": d["buyer"],
                    "original": a["status"],
                    "updated": b["status"],
                    "previous": a["now"],
                    "current": b["now"],
                }
            )
    return {
        "before": len(before),
        "after": len(after),
        "fees": sum(after),
        "difference": sum(after) - sum(before),
        "moves": moves,
    }
