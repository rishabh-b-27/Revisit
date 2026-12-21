"""Parse a staged deal pipeline. No database writes until the user confirms."""

import csv
import io
import secrets
from .finance import clean

COLUMNS = {
    "Deal": "name",
    "Buyer": "buyer",
    "Sector": "sector",
    "Shelved": "date",
    "Updated": "asof",
    "EV_USDm": "ev",
    "Debt_USDm": "debt",
    "Old_EBITDA_USDm": "oldE",
    "EBITDA_USDm": "e",
    "Old_Rate_pct": "oldR",
    "Rate_pct": "r",
    "Growth_pct": "growth",
    "Cash_conversion_pct": "conversion",
    "Exit_multiple": "x",
    "Hurdle_pct": "h",
    "Fee_pct": "fee",
    "Blocker": "block",
    "Original_note": "note",
    "Source": "source",
}
NUMERIC = set("ev debt oldE e oldR r growth conversion x h fee".split())


def identity(d: dict) -> tuple[str, ...]:
    return tuple(" ".join(d[k].casefold().split()) for k in ("name", "buyer", "date"))


def parse_csv(text: str, existing: list[dict]) -> list[dict]:
    if not isinstance(text, str) or len(text.encode()) > 1_000_000:
        raise ValueError("Choose a CSV under 1 MB.")
    reader = csv.reader(io.StringIO(text.lstrip("\ufeff"), newline=""), strict=True)
    header = [v.strip() for v in next(reader, [])]
    if len(header) != len(COLUMNS) or set(header) != set(COLUMNS):
        raise ValueError("Use the column headings from the template exactly once each.")
    seen = {identity(d) for d in existing}
    ids = {d["id"] for d in existing}
    rows = []
    for values in reader:
        if not any(x.strip() for x in values):
            continue
        line = reader.line_num
        if len(values) != len(header):
            raise ValueError(
                f"Line {line} has the wrong number of fields. Quote text containing commas."
            )
        if len(ids) >= 500:
            raise ValueError("The workspace limit is 500 deals.")
        d = {}
        for column, value in zip(header, values):
            field = COLUMNS[column]
            if not value.strip():
                raise ValueError(f"Line {line} is missing {column}.")
            try:
                d[field] = float(value) if field in NUMERIC else value.strip()
            except ValueError:
                raise ValueError(f"Line {line} needs a plain number for {column}.")
        if identity(d) in seen:
            raise ValueError(f"Line {line} duplicates a deal, buyer and shelved date.")
        while True:
            d["id"] = secrets.randbelow(2**52) + 1
            if d["id"] not in ids:
                break
        try:
            rows.append(clean(d))
        except (ValueError, OverflowError):
            raise ValueError(
                f"Line {line} has invalid inputs. Check dates, blocker, field lengths and debt below EV."
            )
        ids.add(d["id"])
        seen.add(identity(d))
    if not rows:
        raise ValueError("Add at least one deal below the header.")
    return rows
