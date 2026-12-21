# Revisit review request

Please review this source for functional bugs and incorrect financial calculations. Work only with a fresh local test database and the fictional sample data. Do not contact any live service, use real client records, or deploy changes.

Report each confirmed issue with severity, file and line, expected and observed behavior, minimal reproduction, suggested fix and regression test. Separate confirmed bugs from design limitations and unverified hypotheses. Summarize what you could and could not run. Start with issues that could lose work or change which deal is recommended.

1. Trace the note, blocker confirmation, account workspace, edit, save, watchlist, rate scenario and call brief flows end to end. Check stale edits, switching tabs and delayed review results.
2. Independently check the five-year debt sweep, annual cash, IRR bridge, hurdle classification, maximum EV and fee calculations. Check rounding, zero debt, large rate moves, nonfinancial blockers and negative cash generation.
3. Verify intended sign-up, sign-in, password change, recovery, logout and expiry behavior against the tests. Review error handling and privacy of displayed records.
4. Check accessibility, narrow screens, text imports, copy and download flows, and differences between local Mac AI and hosted mode.
5. Review launch configuration, dependencies, migrations, storage and restart behavior. Identify missing tests and give a prioritized repair plan.

## Follow-up checks

Recheck the edited flows for concurrent review results, session interruption, stale forms and recovery-code acknowledgment. Check the rate threshold at one basis point above and below the limit, and verify CSV preview and duplicate handling. Exercise the optional launcher without Swift and on a fresh Python environment.

## Run locally

Use an isolated disposable directory with Python 3.13, Node, Playwright and Chrome or Chromium installed. Clear any existing REVISIT_HOST, REVISIT_INVITE and REVISIT_DATA environment overrides first. From the extracted Revisit directory run

    python3 -m venv .venv
    . .venv/bin/activate
    python -m pip install -r requirements.txt
    export REVISIT_DATA="$(mktemp -d)"
    export REVISIT_OFFLINE=1
    python server.py test
    python test_hosted.py
    node test_frontend.cjs
    python checks.py
    python server.py

The browser app runs at http://127.0.0.1:8731/ with local registration. Create disposable credentials. For financial tests see vault/finance.py and sample.json. Account endpoints are in vault/views.py. Check the browser modules, vault/market.py, vault/excel.py and evaluation reports. Recalculate the workbook with changed inputs and compare both grids against Python. See README.md for operating assumptions. The hosted test uses the Django test client, not a live TLS proxy. Extract.swift is source only. No production records, installed dependencies, keys or compiled executables are included.
