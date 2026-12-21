"""Score the real extraction prompt and archive answers on fictional fixtures."""

import hashlib
import json
import math
import os
import re
import textwrap
from pathlib import Path

from lab.archive import ask
from lab.local import CONFIG, LAB, ROOT, generate
from vault.extraction import extract_note, parse_choice


def extraction():
    # Read the actual Swift instructions. Fail loudly if its format changes.
    swift = (ROOT / "Extract.swift").read_text()
    prompt = textwrap.dedent(
        swift.split('instructions: """', 1)[1].split('"""', 1)[0]
    ).strip()
    for dataset in ("notes", "challenge"):
        for key, note, label, reason, _, condition in json.loads(
            (ROOT / "evaluation" / f"{dataset}.json").read_text()
        ):
            parts = re.split(r"(?<=[.!?])\s+|[\r\n]+", note)
            source = "\n".join(f"{i}. {s}" for i, s in enumerate(parts, 1))
            labels = [
                "Return",
                "Valuation",
                "Management",
                "Regulatory",
                "Financing",
                "Commercial",
            ]
            answers = [
                f"{label}|{i}|{j}"
                for label in labels
                for i in range(1, len(parts) + 1)
                for j in range(len(parts) + 1)
            ]
            answers.append("Unknown|0|0")
            baseline = extract_note(note, use_model=False)["blocker"]
            hint = "Return" if baseline == "Return hurdle" else baseline
            request = (
                (LAB / "review.txt").read_text()
                + source
                + f"\nProposed category: {hint}\nFinal answer:"
            )
            run = generate(prompt, request, 20, answers)
            choice = parse_choice(run["text"], len(parts))
            yield dict(
                case=key,
                task="extract",
                correct=bool(choice and choice[0] == label),
                exact=choice == (label, reason, condition),
                expected=label,
                rules_correct=baseline == label,
                proposed=baseline,
                **run,
            )


def retrieval():
    for key, question, expected in json.loads((LAB / "questions.json").read_text()):
        result = ask(question)
        citations = result["sources"]
        actual = citations[0]["id"] if citations else None
        yield dict(
            case=key,
            task="archive",
            correct=actual == expected,
            expected=expected,
            actual=actual,
            answer=result["answer"],
            generated=result["generated"],
            **result["usage"],
        )


def summary(rows):
    times = sorted(r["seconds"] for r in rows)
    return dict(
        correct=sum(r["correct"] for r in rows),
        total=len(rows),
        p95=times[math.ceil(0.95 * len(times)) - 1],
        inputs=sum(r["prompt_tokens"] for r in rows),
        outputs=sum(r["completion_tokens"] for r in rows),
    )


def main():
    rows = list(extraction()) + list(retrieval())
    groups = {
        name: summary([r for r in rows if r["task"] == name])
        for name in ("extract", "archive")
    }
    fingerprints = {
        f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest()
        for f in [
            "Extract.swift",
            "lab/answer.txt",
            "lab/review.txt",
            "lab/model.json",
            "lab/local.py",
            "lab/archive.py",
            "vault/extraction.py",
            "hosted/assets/archive.js",
        ]
    }
    report = dict(
        model=CONFIG, inputs=fingerprints, summary=groups, rows=rows, api_cost_usd=0
    )
    Path("scores.json").write_text(json.dumps(report, indent=2) + "\n")
    lines = [
        "## Revisit model checks",
        CONFIG["file"],
        "",
        "| Task | Correct | p95 inference (s) | Input tokens | Output tokens |",
        "|---|---:|---:|---:|---:|",
    ]
    for name, s in groups.items():
        lines.append(
            f"| {name} | {s['correct']}/{s['total']} | {s['p95']:.3f} | {s['inputs']} | {s['outputs']} |"
        )
    lines += [
        "",
        "Extraction tests Qwen with a rules suggestion. Archive scores the top cited source, including abstentions.",
        f"Rules alone: {sum(r.get('rules_correct', False) for r in rows)}/30. Exact extraction triples: {sum(r.get('exact', False) for r in rows)}/30.",
        f"Validated model quotes: {sum(r.get('generated', False) for r in rows)}. Other supported answers use the top retrieved sentence.",
        "Local CPU inference incurs $0 in API fees. Runner time and power are excluded.",
        "Prompt checks use Qwen. Apple Foundation Models requires a separate Mac run.",
    ]
    print("\n".join(lines))
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            print("\n".join(lines), file=f)
    if any(r["total_tokens"] > CONFIG["tokens_per_case"] for r in rows) or any(
        g["p95"] > CONFIG["p95_seconds"] for g in groups.values()
    ):
        raise SystemExit("Inference budget exceeded")
    if groups["extract"]["correct"] < 15 or groups["archive"]["correct"] < 7:
        raise SystemExit("Accuracy below minimum. Inspect scores.json")


if __name__ == "__main__":
    main()
