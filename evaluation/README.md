# Archived note extraction

The hybrid pipeline identified the blocker on 27 of 30 fictional notes. The rules baseline identified 21. Both got all four fields right on 21 notes. This result supports using extraction to propose a blocker for review. A banker still needs to verify the conditions before treating the deal as actionable.

## Measured exact matches

| Pipeline | Notes | Blocker | Evidence | Price gap | Reopening | All fields |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Hybrid, development | 18 | 17 | 15 | 18 | 16 | 14 |
| Rules, development | 18 | 18 | 18 | 18 | 18 | 18 |
| Hybrid, challenge | 12 | 10 | 10 | 12 | 9 | 7 |
| Rules, challenge | 12 | 3 | 3 | 12 | 10 | 3 |
| Hybrid, pooled | 30 | 27 | 25 | 30 | 25 | 21 |
| Rules, pooled | 30 | 21 | 21 | 30 | 28 | 21 |

The first 18 notes share vocabulary with the rules. The 12 challenge notes were written after the first run to test different wording, with the extraction logic frozen. Both sets are small, hand-labelled synthetic examples from the same author. The results describe these fixtures only. They cannot estimate production accuracy.

## Method

Each fixture row contains an ID, note, primary blocker, evidence sentence number, explicit quoted USD price gap and reopening sentence number. Sentence numbering starts at one. Zero or an empty amount means absent. The scorer compares each field literally, counting correct absences. A complete match requires all four.

Apple Foundation Models chose a category and two sentence IDs using greedy sampling on an Apple silicon Mac running macOS 27.2. The app only displays verbatim source sentences selected by validated indices. A cue check filters proposed reopening conditions. A regular expression looks for an explicit price difference. It does not calculate an implied gap from two prices. Review questions are templates and are excluded from scoring.

The hybrid pipeline accepted 24 model results and used rules alone on 6 rows. Unsupported responses, unavailable models and invalid indices trigger fallback. These are pipeline scores. No claim is made about the standalone model. Quotes establish provenance, but they can still support the wrong interpretation. For example, A17 was assigned a blocker despite giving only a model update. B05's request to call again was missed. Of 15 explicit reopening conditions, the hybrid pipeline matched 10 and returned no false positives on the other 15 notes. Only 5 notes had an explicit price gap.

## Reproduce

Compile the local helper using the Mac launcher or the command below. For the rules baseline, Python alone suffices. Run from the application directory. Use a fresh output location to keep previous results for comparison. Inspect the methods and per-note errors in each JSON report. OS and model changes can alter the results.

    swiftc -parse-as-library -target arm64-apple-macos26.0 Extract.swift -o extract
    python evaluate_notes.py /tmp/revisit-dev.json
    python evaluate_notes.py /tmp/revisit-dev-rules.json --rules-only
    python evaluate_notes.py /tmp/revisit-challenge.json --dataset evaluation/challenge.json
    python evaluate_notes.py /tmp/revisit-challenge-rules.json --dataset evaluation/challenge.json --rules-only

The original challenge run stopped before scoring the final row because B12 had an out-of-range sentence index. Its two sentence labels were corrected to 1 and 2, and both pipelines were rerun. The checked-in results contain the complete runs.
