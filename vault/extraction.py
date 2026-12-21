"""Ground extraction in exact note spans. Model output can only select labels and indices."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

BINARY = Path(__file__).resolve().parent.parent / "extract"
MODEL = "Apple Foundation Models + rules"
RULES = "Rules only"
CUES = {
    "Return hurdle": r"\bIRR\b|hurdle|equity return|returns? (?:were too low|missed|below)",
    "Valuation": r"price gap|valuation gap|apart\b|purchase price|asking price",
    "Regulatory": r"regulator|antitrust|competition authority|operating permit",
    "Management": r"succession|successor|CEO refused|founder refused|retention issue",
    "Commercial": r"customer|revenue decline|decline in .*revenue|cancelled .*contract|distribution agreement",
    "Financing": r"withdrew .*debt|lender|borrowing costs|financing gap|financing fell through",
}
REOPEN = re.compile(
    r"\b(revisit|reopen|restart|resume|reconsider|until|will return|come back|re-engage)\b",
    re.I,
)
AMOUNT = r"\$[\d,]+(?:\.\d+)?(?:\s?(?:million|billion|MM|M|B|K))?\b"
GAP = re.compile(
    rf"(?:price|valuation) gap(?: of| was| is|:)?\s*({AMOUNT})"
    rf"|({AMOUNT})\s+(?:price gap|valuation gap|apart\b)",
    re.I,
)
QUESTIONS = {
    "Return hurdle": "Does the revised model clear the sponsor’s stated hurdle?",
    "Financing": "Has a lender confirmed revised financing terms?",
    "Valuation": "What terms would both sides accept today?",
    "Regulatory": "Has the required approval been obtained?",
    "Management": "Has the buyer confirmed a workable management transition?",
    "Commercial": "What operating evidence addresses the original concern?",
    "Unknown": "Why did the deal stall, and what could bring the parties back?",
}


def _rules(sentences: list[str]) -> tuple[str, int, int]:
    reopen = next((i for i, s in enumerate(sentences, 1) if REOPEN.search(s)), 0)
    for i, sentence in enumerate(sentences, 1):
        for category, cue in CUES.items():
            if re.search(cue, sentence, re.I):
                return category, i, reopen
    return "Unknown", 0, reopen


def _model(sentences: list[str]) -> tuple[str, int, int] | None:
    if not BINARY.is_file():
        return None
    source = "\n".join(f"{n}. {s}" for n, s in enumerate(sentences, 1))
    try:
        response = subprocess.run(
            [str(BINARY)],
            input=source,
            capture_output=True,
            timeout=80,
            check=True,
            text=True,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return None
    return parse_choice(response, len(sentences))


def parse_choice(response: str, count: int) -> tuple[str, int, int] | None:
    match = re.fullmatch(
        r"([A-Za-z ]+?)\s*\|\s*([0-9]{1,4})\s*\|\s*([0-9]{1,4})", response
    )
    if not match:
        return None
    label, reason, condition = match.groups()
    label = "Return hurdle" if label == "Return" else label
    if label not in QUESTIONS or max(int(reason), int(condition)) > count:
        return None
    if label != "Unknown" and not int(reason):
        return None
    return label, 0 if label == "Unknown" else int(reason), int(condition)


def extract_note(note: str, *, use_model: bool = True) -> dict[str, str]:
    if not note.strip() or len(note) > 4500:
        raise ValueError("Expected a note of 1 to 4,500 characters.")
    sentences = re.split(r"(?<=[.!?])\s+|[\r\n]+", note.strip())
    selected = _model(sentences) if use_model else None
    label, reason, condition = selected or _rules(sentences)
    evidence = sentences[reason - 1] if reason else ""
    reopen = sentences[condition - 1] if condition else ""
    # Do not create a trigger from a statement of the problem alone.
    if reopen and not REOPEN.search(reopen):
        reopen = ""
    prices = {m.group(1) or m.group(2) for m in GAP.finditer(note)}
    return {
        "reason": evidence or "No supported blocker identified.",
        "evidence": evidence,
        "question": QUESTIONS[label],
        "blocker": label,
        "price_gap": prices.pop() if len(prices) == 1 else "",
        "reopen": reopen,
        "method": MODEL if selected else RULES,
    }
