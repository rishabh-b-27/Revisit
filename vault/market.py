"""One fixed, public feed. No deal inputs or account metadata leave the host."""

from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any
import json, os, ssl, threading, time, urllib.request
import certifi
from django.conf import settings

URL = "https://markets.newyorkfed.org/api/rates/secured/sofr/last/2.json"
_lock = threading.Lock()
_next = 0.0
_cache: dict[str, Any] | None = None


def parse(payload: dict, today: date) -> list[dict]:
    points = {}
    for row in payload["refRates"]:
        dt = date.fromisoformat(row["effectiveDate"])
        value = row["percentRate"]
        if (
            row["type"] != "SOFR"
            or type(value) not in (int, float)
            or not -5 <= value <= 50
            or dt > today
        ):
            raise ValueError("Invalid rate")
        points[dt.isoformat()] = value
    if len(points) < 2:
        raise ValueError("Two distinct observations required")
    return [
        {"date": k, "value": v} for k, v in sorted(points.items(), reverse=True)[:2]
    ]


def snapshot() -> dict:
    global _cache, _next
    with _lock:
        today = datetime.now(timezone.utc).date()
        if time.monotonic() >= _next:
            path: Path = settings.DATA / "sofr.json"
            try:
                if os.getenv("REVISIT_OFFLINE") == "1":
                    raise OSError()
                with urllib.request.urlopen(
                    URL,
                    timeout=4,
                    context=ssl.create_default_context(cafile=certifi.where()),
                ) as resp:
                    raw = resp.read(32768)
                points = parse(json.loads(raw), today)
                _cache = {"points": points, "state": "NY Fed"}
                _next = time.monotonic() + 3600
                try:
                    tmp = path.with_suffix(".tmp")
                    tmp.write_bytes(raw)
                    tmp.replace(path)
                except OSError:
                    pass
            except (OSError, ValueError, TypeError, KeyError):
                _next = time.monotonic() + 300
                try:
                    _cache = {
                        "points": parse(json.loads(path.read_bytes()), today),
                        "state": "Cached",
                    }
                except (OSError, ValueError, KeyError, TypeError):
                    _cache = {"points": [], "state": "Unavailable"}
        result = dict(_cache or {})
        if (
            result["points"]
            and (today - date.fromisoformat(result["points"][0]["date"])).days > 7
        ):
            result.update(state="Stale", points=[])
        return result


def market_for(rows: list[dict]) -> dict:
    return (
        snapshot()
        if any(d.get("spread", -1) >= 0 for d in rows)
        else {"points": [], "state": "Manual"}
    )
