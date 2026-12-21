"""Run from the Revisit directory. Supply an output path to avoid replacing prior evidence."""

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import re

from vault.extraction import extract_note

FIELDS = ("blocker", "evidence", "price_gap", "reopen")


def evaluate(rules_only: bool, dataset: Path) -> dict:
    rows = []
    for ident, note, label, reason, price, condition in json.loads(dataset.read_text()):
        sentences = [""] + re.split(r"(?<=[.!?])\s+|[\r\n]+", note.strip())
        expected = dict(
            zip(FIELDS, (label, sentences[reason], price, sentences[condition]))
        )
        result = extract_note(note, use_model=not rules_only)
        actual = {k: result[k] for k in FIELDS}
        errors = [k for k in FIELDS if actual[k] != expected[k]]
        rows.append(
            dict(
                id=ident,
                method=result["method"],
                expected=expected,
                actual=actual,
                errors=errors,
            )
        )
        print(ident, result["method"], errors, flush=True)
    metrics = {}
    for name in FIELDS:
        present = [r for r in rows if r["expected"][name]]
        absent = [r for r in rows if not r["expected"][name]]
        metrics[name] = dict(
            correct=sum(name not in r["errors"] for r in rows),
            positive_correct=sum(name not in r["errors"] for r in present),
            positive_total=len(present),
            false_positives=sum(name in r["errors"] for r in absent),
        )
    return dict(
        utc=datetime.now(timezone.utc).isoformat(),
        platform=platform.platform(),
        total=len(rows),
        all_fields_correct=sum(not r["errors"] for r in rows),
        methods=dict(Counter(r["method"] for r in rows)),
        metrics=metrics,
        rows=rows,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--dataset", type=Path, default=Path("evaluation/notes.json"))
    parser.add_argument("--rules-only", action="store_true")
    args = parser.parse_args()
    report = evaluate(args.rules_only, args.dataset)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(report["metrics"])
