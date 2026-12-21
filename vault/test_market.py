from datetime import date
from unittest import TestCase
from unittest.mock import patch
from .market import parse
from .finance import screen
from pathlib import Path
import json


class BenchmarkTests(TestCase):
    def test_overnight_crossing(self) -> None:
        deal = json.loads(
            (Path(__file__).parents[1] / "showcase/deal.json").read_text()
        )
        self.assertEqual(screen(deal, 0, benchmark=4.50)["status"], "Monitor")
        self.assertEqual(screen(deal, 0, benchmark=4.49)["status"], "Revisit")
        self.assertFalse(screen(deal, 0)["linked"])

    def test_feed(self) -> None:
        data = {
            "refRates": [
                dict(effectiveDate=f"2026-12-{n}", type="SOFR", percentRate=4.17)
                for n in [16, 17]
            ]
        }
        self.assertEqual(parse(data, date(2026, 12, 18))[0]["date"], "2026-12-17")
        with self.assertRaises(ValueError):
            parse(data, date(2026, 12, 15))
        data["refRates"][0]["percentRate"] = float("nan")
        with self.assertRaises(ValueError):
            parse(data, date(2026, 12, 18))
