import json
import secrets

from django.contrib.auth.models import User
from django.http import HttpResponse
from django.test import Client, TestCase

from .finance import screen
from .models import Vault
from .views import base, origin


class Accounts(TestCase):
    def setUp(self) -> None:
        self.c = Client(
            enforce_csrf_checks=True, HTTP_HOST="127.0.0.1:8731", HTTP_ORIGIN=origin
        )
        self.p = secrets.token_urlsafe(25)
        self.data = {"username": "demo.user", "password": self.p}
        self.a = self.call("register", self.data).json()
        self.mode = {"mode": "private"}

    def call(self, action: str, data: dict, c: Client | None = None) -> HttpResponse:
        c = c or self.c
        token = c.get("/api/session").json()["csrf"]
        return c.post(
            "/api/" + action,
            data,
            content_type="application/json",
            HTTP_X_CSRFTOKEN=token,
        )

    def test_boundaries(self) -> None:
        self.assertEqual(
            self.c.post("/api/load", {}, content_type="application/json").status_code,
            403,
        )
        self.assertEqual(self.c.get("/", HTTP_HOST="example.com").status_code, 400)
        self.assertEqual(
            self.c.post("/api/save", {}, HTTP_ORIGIN="https://example.org").status_code,
            403,
        )
        self.assertEqual(self.c.get("/vault.sqlite3").status_code, 404)
        self.call("logout", {})
        for op in ("load", "save", "review", "events", "password"):
            self.assertEqual(self.call(op, {}).status_code, 401)
        self.assertTrue(User.objects.get().password.startswith("argon2$"))

    def test_accounts(self) -> None:
        sample = json.loads((base / "sample.json").read_text())[0]
        sample["name"] = "confidential_demo"
        payload = {
            "mode": "private",
            "space": {"rows": [sample], "bps": 0},
            "revision": self.call("load", self.mode).json()["revision"],
        }
        self.assertEqual(self.call("save", payload).status_code, 200)
        self.assertNotIn(b"confidential_demo", bytes(Vault.objects.get().payload))
        self.assertEqual(self.call("save", payload).status_code, 409)
        payload["revision"] = self.call("load", self.mode).json()["revision"]
        sample["ev"] = 1
        self.assertEqual(self.call("save", payload).status_code, 400)
        self.call("logout", {})
        self.call("register", dict(self.data, username="second"))
        self.assertEqual(
            self.call("load", dict(self.mode, owner=1)).json()["space"]["rows"], []
        )
        self.call("logout", {})
        self.call("login", self.data)
        self.assertEqual(
            self.call("load", self.mode).json()["space"]["rows"][0]["name"],
            "confidential_demo",
        )

    def test_credentials(self) -> None:
        code = self.a["code"]
        other = Client(
            enforce_csrf_checks=True, HTTP_HOST="127.0.0.1:8731", HTTP_ORIGIN=origin
        )
        info = dict(self.data, token=code, password=secrets.token_urlsafe(24))
        self.assertEqual(self.call("recover", info, other).status_code, 200)
        self.assertEqual(self.call("load", self.mode).status_code, 401)
        self.assertEqual(self.call("recover", info).status_code, 401)
        self.assertEqual(self.call("login", self.data).status_code, 401)
        self.assertEqual(
            self.call(
                "password", {"current": info["password"], "password": self.p}, other
            ).status_code,
            200,
        )
        self.assertEqual(self.call("login", self.data).status_code, 200)
        session = self.c.session
        session.set_expiry(-10)
        session.save()
        self.assertEqual(self.call("load", self.mode).status_code, 401)

    def test_limit(self) -> None:
        self.call("logout", {})
        for _ in range(11):
            response = self.call("login", dict(self.data, password="wrong"))
        self.assertEqual(response.status_code, 429)

    def test_screen(self) -> None:
        d = json.loads((base / "sample.json").read_text())[0]
        case = screen(d, 0)
        self.assertAlmostEqual(case["now"], 22.566875, places=5)
        self.assertAlmostEqual(screen(dict(d, ev=case["ceiling"]), 0)["now"], 20)
        self.assertEqual(
            screen(dict(d, block="Other unresolved issue"), 0)["status"], "Monitor"
        )

    def test_exact_hurdle_and_rate_boundaries(self) -> None:
        for d in json.loads((base / "sample.json").read_text()):
            case = screen(d, 0)
            price = case["ceiling"]
            at = screen(dict(d, ev=price), 0)
            self.assertEqual(at["gap"], 0)
            if d["block"] == "Return hurdle":
                self.assertEqual(at["status"], "Revisit")
                self.assertEqual(
                    screen(dict(d, ev=price + 0.01), 0)["status"], "Monitor"
                )
            bp = case["rate_limit"]
            if 0 <= bp < 11000:
                self.assertGreaterEqual(screen(dict(d, r=bp / 100), 0)["gap"], 0)
                self.assertLess(screen(dict(d, r=(bp + 1) / 100), 0)["gap"], 0)

    def test_no_debt_and_distressed(self) -> None:
        d = json.loads((base / "sample.json").read_text())[0]
        no_debt = dict(d, debt=0)
        case = screen(no_debt, 0)
        self.assertEqual(case["now"], screen(no_debt, 500)["now"])
        self.assertIsNone(case["rate_limit"])
        self.assertGreater(case["m"]["years"][-1][-1], 0)
        distressed = screen(dict(d, e=0.1), 0)
        self.assertEqual(distressed["now"], -100)
        self.assertEqual(distressed["rate_limit"], -1)

    def test_preview_no_write(self) -> None:
        d = self.call("load", {"mode": "demo"}).json()
        args = {"mode": "demo", "bps": 600, "revision": d["revision"]}
        preview = self.call("preview", args).json()
        self.assertEqual((preview["before"], preview["after"]), (4, 2))
        self.assertAlmostEqual(preview["fees"], 10)
        self.assertEqual(self.call("load", {"mode": "demo"}).json(), d)
        for x in [1001, -1001, True, 1.5, "10"]:
            self.assertEqual(self.call("preview", dict(args, bps=x)).status_code, 400)

    def test_independent_workspaces(self) -> None:
        first = self.call("load", self.mode).json()
        second = self.call("load", {"mode": "demo"}).json()
        self.assertNotEqual(first["revision"], second["revision"])
        for mode, workspace in [("private", first), ("demo", second)]:
            self.assertEqual(
                self.call("save", dict(mode=mode, **workspace)).status_code, 200
            )
            self.assertEqual(
                self.call("save", dict(mode=mode, **workspace)).status_code, 409
            )

    def test_csv_preview_and_duplicates(self) -> None:
        from .imports import COLUMNS

        header = ",".join(COLUMNS) + "\r\n"
        row = 'Olive,Harbor,Services,2023-08-17,2026-09-12,480,210,48,61,10,7,5,65,10,20,1.25,Return hurdle,"Rate too high, declined",Example\r\n'
        w = self.call("load", self.mode).json()
        args = dict(self.mode, revision=w["revision"], text="\ufeff" + header + row)
        result = self.call("import", args).json()
        self.assertEqual(result["ready"], 1)
        self.assertEqual(result["rows"][0]["note"], "Rate too high, declined")
        self.assertEqual(self.call("load", self.mode).json(), w)
        for invalid in [
            header,
            header + row + row,
            row,
            header + row.replace("210", "500"),
            header + row.replace("2023-08-17", "20230817"),
            header + row.replace("210", "NaN"),
        ]:
            self.assertEqual(
                self.call("import", dict(args, text=invalid)).status_code, 400
            )
        saved = self.call(
            "save",
            dict(
                self.mode,
                revision=w["revision"],
                space={"rows": result["rows"], "bps": 0},
            ),
        ).json()
        self.assertEqual(
            self.call("import", dict(args, revision=saved["revision"])).status_code, 400
        )

    def test_deadline(self) -> None:
        session = self.c.session
        session["deadline"] = 1
        session.save()
        self.assertEqual(self.call("load", self.mode).status_code, 401)

    def test_remaining_time_and_whitespace(self) -> None:
        import time

        session = self.c.session
        session["deadline"] = time.time() + 420
        session.save()
        left = self.c.get("/api/session").json()["remaining"]
        self.assertTrue(415 <= left <= 420)
        w = self.call("load", self.mode).json()
        d = json.loads((base / "sample.json").read_text())[0]
        for k in ("note", "source", "buyer"):
            w["space"]["rows"] = [dict(d, **{k: "    "})]
            self.assertEqual(self.call("save", dict(self.mode, **w)).status_code, 400)
        self.assertLessEqual(self.c.get("/api/session").json()["remaining"], 420)
        for shift in (-1000, 1000):
            self.assertEqual(
                self.call(
                    "preview", dict(self.mode, bps=shift, revision=w["revision"])
                ).status_code,
                200,
            )

    def test_bare_account_and_oversized_workspace(self) -> None:
        w = self.call("load", self.mode).json()
        d = json.loads((base / "sample.json").read_text())[0]
        w["space"]["rows"] = [dict(d, id=i + 1, note="a" * 4400) for i in range(490)]
        self.assertEqual(self.call("save", dict(self.mode, **w)).status_code, 413)
        Vault.objects.all().delete()
        self.assertEqual(self.call("load", self.mode).status_code, 409)

    def test_near_miss(self) -> None:
        d = json.loads((base / "sample.json").read_text())[0]
        ev = screen(d, 0)["ceiling"] + 0.05
        c = screen(dict(d, ev=ev), 0)
        self.assertLess(c["gap"], 0)
        self.assertGreater(c["gap"], -0.01)
        self.assertEqual(c["status"], "Monitor")

    def test_fractional_rate_boundary(self) -> None:
        d = json.loads((base / "sample.json").read_text())[0]
        passing = screen(dict(d, r=14.215), 0)
        failing = screen(dict(d, r=14.219), 0)
        self.assertEqual(passing["rate_limit"], 1421)
        self.assertEqual(passing["status"], "Revisit")
        self.assertEqual(failing["status"], "Monitor")
        self.assertLess(1421.5, passing["limit_bp"])
        self.assertLess(passing["limit_bp"], 1421.9)
        self.assertEqual(passing["limit_bp"], failing["limit_bp"])
        for example in json.loads((base / "sample.json").read_text()):
            c = screen(example, 0)
            bp = c["limit_bp"]
            if bp in (-1, None, 11000):
                continue
            self.assertEqual(int(bp), c["rate_limit"])
            self.assertGreaterEqual(screen(dict(example, r=bp / 100), 0)["gap"], 0)
            self.assertLess(screen(dict(example, r=(bp + 0.000002) / 100), 0)["gap"], 0)


class FinancingTests(TestCase):
    """Known-answer examples independent of the changing demo portfolio."""

    def setUp(self) -> None:
        self.deal = {
            "name": "Fictional",
            "buyer": "Example",
            "sector": "Software",
            "date": "2023-01-01",
            "asof": "2025-01-01",
            "note": "Paused",
            "source": "Test",
            "id": 1,
            "block": "Return hurdle",
            "ev": 500,
            "debt": 240,
            "sub": 40,
            "subRate": 10,
            "oldE": 45,
            "e": 60,
            "oldR": 8,
            "r": 5,
            "growth": 0,
            "conversion": 70,
            "amort": 5,
            "sweep": 50,
            "x": 10,
            "h": 12,
            "fee": 1,
            "tx": 2,
            "minCover": 2,
            "maxLev": 5,
            "spread": 200,
        }

    def test_tranche_waterfall(self) -> None:
        deal = self.deal
        case = screen(deal, 0)
        m = case["m"]
        self.assertEqual(m["fees"], 10)
        self.assertEqual(m["entry_equity"], 270)
        self.assertEqual(m["exit_ev"], 600)
        self.assertEqual(m["issues"], [])
        self.assertAlmostEqual(m["min_coverage"], 60 / 14)
        first = m["schedule"][0]
        for k, v in {
            "opening": 200,
            "senior_interest": 10,
            "sub_interest": 4,
            "flow": 28,
            "required": 10,
            "sweep": 9,
            "senior": 181,
            "debt": 221,
            "cash": 9,
        }.items():
            self.assertEqual(first[k], v)
        prior_cash = 0
        prior_debt = deal["debt"]
        for period in m["schedule"]:
            self.assertAlmostEqual(
                period["cash"] - prior_cash + prior_debt - period["debt"],
                period["flow"],
            )
            self.assertEqual(period["sub"], 40)
            prior_cash, prior_debt = period["cash"], period["debt"]
        self.assertAlmostEqual(m["exit_equity"], 600 - prior_debt + prior_cash)
        self.assertAlmostEqual((1 + m["irr"] / 100) ** 5 * 270, m["exit_equity"])
        self.assertAlmostEqual(screen(dict(deal, ev=case["ceiling"]), 0)["now"], 12)

    def test_sweep_stops_at_senior(self) -> None:
        for sweep in (0, 100):
            m = screen(dict(self.deal, sweep=sweep, amort=0, conversion=100), 0)["m"]
            self.assertEqual(m["schedule"][-1]["debt"], 40 if sweep else 240)
            self.assertGreater(m["schedule"][-1]["cash"], 0)
        m = screen(dict(self.deal, sub=240), 0)
        self.assertIsNone(m["rate_limit"])
        self.assertEqual(m["now"], screen(dict(self.deal, sub=240), 400)["now"])

    def test_credit_blocks_even_with_hurdle_crossing(self) -> None:
        self.assertEqual(screen(self.deal, 0)["status"], "Revisit")
        for changes in ({"maxLev": 3.99}, {"minCover": 4.3}, {"amort": 20}):
            result = screen(dict(self.deal, **changes), 0)
            self.assertGreaterEqual(result["gap"], 0)
            self.assertLess(result["original_gap"], 0)
            self.assertTrue(result["m"]["issues"])
            self.assertNotEqual(result["status"], "Revisit")
        m = screen(dict(self.deal, amort=20), 0)["m"]
        self.assertEqual(m["schedule"][0]["shortfall"], 12)
        self.assertEqual(m["schedule"][0]["debt"], 200)

    def test_gross_leverage_after_close(self) -> None:
        result = screen(dict(self.deal, growth=-25, sweep=0, amort=0), 0)
        self.assertTrue(
            any("Year 1 leverage" in issue for issue in result["m"]["issues"])
        )

    def test_benchmark_and_sensitivities(self) -> None:
        from .finance import sensitivity

        case = screen(self.deal, -25, benchmark=3.25)
        self.assertEqual(case["rate"], 5)
        self.assertTrue(case["linked"])
        self.assertEqual(
            screen(dict(self.deal, spread=-1), -25, benchmark=3.25)["rate"], 4.75
        )
        self.assertEqual(screen(self.deal, -1000, benchmark=3.25)["rate"], 0)
        for key, grid in sensitivity(self.deal, case["rate"]).items():
            self.assertEqual(len(grid["values"]), 5)
            self.assertAlmostEqual(grid["values"][2][2], case["now"])
            for ri, row in enumerate(grid["values"]):
                self.assertEqual(len(row), 5)
                for ci, value in enumerate(row):
                    i, j = ri - 2, ci - 2
                    if key == "multiples":
                        d = dict(self.deal, ev=500 + 30 * i, x=10 + 0.5 * j)
                    else:
                        d = dict(self.deal, r=5 + i, e=60 + 6 * j)
                    expected = screen(d, 0, full=False)
                    if expected["m"]["issues"]:
                        self.assertIsNone(value)
                    else:
                        self.assertAlmostEqual(value, expected["now"])
        self.assertIsNone(
            sensitivity(dict(self.deal, maxLev=1), 5)["funding"]["values"][2][2]
        )

    def test_structured_ai_and_tranche_validation(self) -> None:
        from .finance import clean

        ai = {
            "reason": "Paused",
            "question": "Why?",
            "evidence": "Paused",
            "blocker": "rate",
            "method": "test",
            "price_gap": "",
            "reopen": "",
        }
        self.assertEqual(clean(dict(self.deal, ai=ai))["ai"], ai)
        for changes in (
            {"spread": 0.5},
            {"spread": -2},
            {"sub": 241},
            {"amort": 110},
            {"sweep": -1},
            {"subRate": float("nan")},
            {"ai": dict(ai, method=1)},
        ):
            with self.assertRaises(ValueError):
                clean(dict(self.deal, **changes))
