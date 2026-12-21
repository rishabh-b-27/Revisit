# Revisit

Built by [Rishabh Bhardwaj](https://github.com/rishabh-b-27).

A sponsor walked away because debt was too expensive. Months later, who checks whether the deal clears the hurdle again? Revisit screens shelved opportunities, shows what changed and gives the analyst a workbook to challenge the result.

[Open Project Meridian without signing in](https://revisit-deal-radar.comfymochi4.chatgpt.site/) · [Download the formula workbook](demo/Meridian-2.xlsx) · [Extraction results](evaluation/README.md)

[![Revisit checks](https://github.com/rishabh-b-27/Revisit/actions/workflows/checks.yml/badge.svg)](https://github.com/rishabh-b-27/Revisit/actions/workflows/checks.yml)

**Prototype for fictional data only.** The public site includes a fixed case with three scenarios and [personal watchlists](https://revisit-deal-radar.comfymochi4.chatgpt.site/workspace) with SOFR monitoring. See [hosted](hosted/README.md) for the Sites implementation. The standalone Django app below has its own accounts and separate data. Keep confidential information out of both.

## Ask the archive

Try **Which deal needed a leadership handover?** The search can find a note that says “succession plan” and show the sentence behind the answer. Open a citation to read the whole note. The browser uses direct quotes. The local assistant adds a small language model to select evidence.

[How the search works, how to run the MCP tools and what CI measures](lab/README.md)

## What would you tell the deal team?

At $480M EV on $59M EBITDA, Meridian enters at 8.14×. Reducing senior pricing from 15.17% to 7.17% moves five-year sponsor IRR from 17.72% to 20.08%. The middle case at 11.17% returns 19.00%. These are hypothetical financing scenarios around a fixed [NY Fed SOFR observation](https://markets.newyorkfed.org/api/rates/secured/sofr/last/2.json) plus 300 bp. The feed rolls forward. The demo holds its reference at 4.17%.

**Ask the sponsor to defend the 10.0× exit.** Only about eight basis points of IRR separate the base case from the 20% hurdle. Selling at the entry multiple instead cuts IRR to 14.81%, even with the cheaper debt. Revisit is a prompt to reopen diligence.

## Model mechanics

| Sources | $M | Uses | $M |
| --- | ---: | --- | ---: |
| Senior term loan | 170.0 | Purchase EV | 480.0 |
| Subordinated loan | 40.0 | Transaction costs at 2% | 9.6 |
| Sponsor equity | 279.6 | | |
| Total | 489.6 | Total | 489.6 |

1. Grow EBITDA 5% annually. Convert 65% into cash before interest. This proxy combines taxes, capex and working capital. The screen assumes a cash-free, debt-free acquisition and omits separate financial statements.
2. Charge interest on opening senior and subordinated balances. Hold the scenario rate flat and pay 11% on the junior bullet. Amortise 3% of original senior principal per year, capped by outstanding debt. Sweep 75% of positive remaining annual cash toward senior principal and retain the rest.
3. Flag negative cumulative cash without borrowing to cover it. Test gross debt / EBITDA against 5× at entry and each year end. Test annual EBITDA / interest against 1.8× when interest is positive. A breach blocks Revisit.
4. Multiply fifth-year EBITDA by the exit multiple, subtract debt, add cash and floor equity at zero. With no interim distributions, IRR is the fifth root of exit equity divided by initial equity, less one. Advisory fees are displayed separately from the transaction cost assumption.
5. Revisit requires an original IRR below the hurdle, a current IRR at or above it, a confirmed return blocker and passing credit tests. Other cases within two percentage points of the hurdle or higher show Monitor. The remainder are Parked. The EV ceiling solves for the price that clears the return hurdle with debt held fixed. Check credit separately.
6. The two 5×5 IRR tables vary entry versus exit multiples and senior rate versus EBITDA. Debt amounts stay fixed. Invalid or credit-failing cases have no displayed IRR. Download Excel to trace the formulas or change assumptions.

## Architecture

```mermaid
flowchart LR
  Browser[Browser modules] --> API[Django on Waitress]
  API --> DB[(SQLite workspaces)]
  API --> Notes[Sentence selection and rules]
  Notes --> Mac[Optional local Apple model]
  API --> Screen[Python LBO screen]
  Fed[NY Fed SOFR] --> Cache[Rate cache] --> Screen
  Screen --> Excel[Formula workbook]
  Fiction[Fictional case] --> Build[build_demo.py]
  Build --> Screen
  Build --> Static[Public case study]
```

Set a nonnegative senior spread in basis points to enable SOFR. A spread of −1 keeps manual pricing. The account app compares the two latest observations, flags new crossings and checks for updates while open. The server caches successful requests for an hour. Missing or stale observations over seven days old trigger manual pricing. EBITDA requires analyst input. There is no background notification service.

The optional local model proposes a blocker and selects sentence numbers. The server retrieves exact source text, checks conditions and extracts explicit price gaps. Hosted accounts use rules. On 30 fictional notes the hybrid matched 27 blockers versus 21 for rules alone. Both matched all four fields on 21 notes. Only five notes had a price gap. In Meridian, the model quoted the right sentence but labelled it Commercial. The analyst confirmed Return hurdle. [Inspect the fixtures, methods and failures](evaluation/README.md).

## Run the account app

Open **Open Revisit.command** on this Mac, then visit http://127.0.0.1:8731/ in the same browser. Keep the server running. If an older Revisit virtual environment is incompatible, the launcher moves it to a sibling venv.previous.* directory and builds a fresh one. Existing deals and database keys remain in the private data folder. If using the launcher, Control-C in its Terminal stops it.

## First run

1. Choose **Create account**. Use a distinct username and a unique password of 15–128 characters. Store the single-use recovery code in a password manager. There is no email reset. Changing or resetting a password replaces that code.
2. Open a sample deal, select Evidence and run the optional AI review. Check any proposed reason against the note. Select Return model to inspect the five-year cash flows.
3. Choose Demo workspace → Switch to my workspace. Add a deal, paste or import a short text note, confirm the blocker, then supply the original and updated assumptions. The screen uses those assumptions and your confirmed blocker. Enter EBITDA manually and optionally link senior pricing to SOFR.
4. Use the avatar to see activity, change your password or sign out. Sessions last 30 minutes. Close other tabs when using a shared computer.

Each account has separate demo and private records. The server saves a whole workspace with a revision check. If two tabs edit concurrently, select Compare saved changes. The editor imports changes to untouched fields. For a field edited differently in both tabs, select Keep my edit or Use saved value. Save and delete stay disabled until you resolve every conflict. Review the merged form before saving. The browser warns two minutes before session expiry. Sign in to the same account to resume an open form. Drafts are in memory only and vanish on reload, tab closure or discard. A workspace supports up to 500 records, subject to the request size limit of approximately 2.5 MB. Demo changes from the earlier browser-only version are separate. Legacy browser storage is neither imported nor erased.

## Running from source

Use Python 3.13 and a dedicated virtual environment in a writable directory. Install requirements.txt, then run the following commands with the environment active.

    python -m pip install -r requirements.txt
    python server.py test
    python server.py

The server runs migrations at startup. Waitress listens only on 127.0.0.1 port 8731. For local AI, compile Extract.swift on Apple silicon with Apple Intelligence enabled and a macOS 26 or newer SDK. The included launcher handles compilation on this Mac. The model receives the note only when the review button is pressed. Text notes are limited to 4,500 characters. Treat summaries as unverified.

## Data and recovery

By default the private directory is ../../work/private relative to this folder. Set REVISIT_DATA to a dedicated absolute path before first launch to use a different location. Keep this directory outside the web root and outside version control. Back up vault.sqlite3 while stopped. Protect and back up data.key and django.secret separately. Losing the encryption key makes deal data unrecoverable. Test restoration in an isolated directory before relying on backups.

Fernet encrypts workspace contents with a server key. Usernames, timestamps, activity labels and session metadata are outside the encrypted payload. The local database and keys share an OS account. Anyone with access to both can decrypt records. Use fictional records only. Login limits are shared across the instance and per username. Review the limits before onboarding multiple teams.

## Optional hosted configuration

The default server is local HTTP. Do not expose its port or forward it publicly. Hosted mode needs a dedicated single-tenant host, DNS and a same-host TLS reverse proxy. Run as an unprivileged service account. Set REVISIT_HOST to the bare lowercase domain and REVISIT_INVITE to a random secret of at least 32 characters via a secret manager. Set REVISIT_DATA to a persistent restricted directory. Do not use the Mac launcher for hosting.

Terminate HTTPS at the proxy, reject unknown hosts, preserve the public Host header, overwrite X-Forwarded-Proto with https, redirect HTTP to HTTPS and rate-limit requests. Keep the upstream on loopback. Hosted signup uses a shared invitation secret. Rotate it when access changes. Hosted note extraction uses rules. Run python server.py check --deploy with the environment configured. HSTS subdomain coverage and preload remain off pending domain review.

## Railway container option

Use this folder as the source root. Deploy one replica in an isolated project behind Railway HTTPS. The container runs railway_start.py instead of the local launcher. It needs a generated Railway domain, a persistent volume mounted at /data, and a random REVISIT_INVITE secret of at least 32 characters. Configure them before starting or redeploy once configured. Railway supplies PORT. Do not enable raw TCP ingress. Only the health endpoint bypasses Django and returns a constant response. The startup process creates a private directory and drops root privileges before loading Django. A public domain is needed for the login page. Registration requires the invitation. Keep secrets out of source control, prompts, build logs and review files.

After deployment, check /healthz, verify registration requires an invitation, use a fictional account to test the watchlist, restart the service and verify the watchlist persists. Local Mac AI is unavailable on this server. The service does not migrate existing local data.


## Screening an archive

Use Import CSV and replace the template row with your data. UTF-8 CSV files up to 1 MB are accepted. A deal name, buyer and shelved date identify duplicates. The preview validates every row. Only confirming Import deals writes the records. Rate scenario previews operate on the full workspace including deals outside active filters. Changes take effect only after Apply scenario.

Legacy CSV records start with manual pricing, a single senior loan and no transaction fees. Review financing assumptions in Edit deal after importing.

## Review history

- Round one addressed delayed note reviews, recovery-code acknowledgement, interrupted sessions, CSV previews and duplicate handling. Regression checks cover saved revisions and deal classification.
- Round two found that an existing virtual environment could retain old Python, comparing two edits could restore stale fields and fractional rates could contradict the threshold label. The launcher preserves and rebuilds incompatible environments. Untouched fields merge automatically and overlapping edits require a choice. The rate comparison now uses the unrounded boundary.

## Verification

Use Python 3.13 and Node 22. Install Chrome on macOS. On Linux use Playwright Chromium. Run these commands in the project virtual environment.

    python -m pip install playwright
    python -m playwright install chromium
    python server.py test
    python test_hosted.py
    node test_frontend.cjs
    python build_demo.py
    python checks.py

[GitHub Actions](.github/workflows/checks.yml) runs these checks plus the hosted build, MCP protocol tests, Docker log check and model evaluation. Each run records model scores as an artifact. Playwright uses an isolated database.
