"""Verify the portable download without requiring Excel on CI."""

import json
from io import BytesIO
from pathlib import Path
from unittest import TestCase
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from .excel import export_model
from .finance import screen, sensitivity

SAMPLE = json.loads(
    (Path(__file__).resolve().parent.parent / "sample.json").read_text()
)[0]


class ExcelTests(TestCase):
    def test_auditable_workbook(self) -> None:
        deal = dict(
            SAMPLE,
            tx=2,
            amort=4,
            sweep=65,
            sub=35,
            subRate=10,
            name="=1+1",
            source="https://example.org",
        )
        score = screen(deal, -50)
        grids = sensitivity(deal, score["rate"])
        with ZipFile(BytesIO(export_model(deal, score))) as archive:
            self.assertIsNone(archive.testzip())
            self.assertFalse(any("externalLink" in name for name in archive.namelist()))
            sheets = []
            for n in range(1, 6):
                sheet = ET.fromstring(archive.read(f"xl/worksheets/sheet{n}.xml"))
                self.assertFalse(sheet.findall(".//{*}hyperlink"))
                cells = {cell.get("r"): cell for cell in sheet.findall(".//{*}c")}
                for cell in cells.values():
                    self.assertNotEqual(cell.get("t"), "e")
                    self.assertNotEqual(cell.findtext("{*}f"), "1+1")
                sheets.append(cells)
        summary, inputs, debt, grid, cases = sheets
        self.assertAlmostEqual(
            float(inputs["C9"].findtext("{*}v")), score["rate"] / 100
        )
        self.assertIsNone(inputs["C9"].find("{*}f"))
        self.assertIsNotNone(debt["G21"].find("{*}f"))
        self.assertGreater(len(cases), 3000)
        for address, value in [
            ("C24", score["now"] / 100),
            ("C23", score["m"]["multiple"]),
            ("C25", score["ceiling"]),
            ("C31", score["old"] / 100),
        ]:
            self.assertIsNotNone(summary[address].find("{*}f"))
            self.assertAlmostEqual(float(summary[address].findtext("{*}v")), value)
        for axis, start in [("multiples", 7), ("funding", 15)]:
            for i, row in enumerate(grids[axis]["values"]):
                for col, value in zip("CDEFG", row):
                    cell = grid[f"{col}{start + i}"]
                    self.assertIsNotNone(cell.find("{*}f"))
                    if value is None:
                        self.assertEqual(cell.findtext("{*}v"), "–")
                    else:
                        self.assertAlmostEqual(
                            float(cell.findtext("{*}v")), value / 100
                        )

    def test_no_interest_and_shortfall(self) -> None:
        for deal in [
            dict(SAMPLE, debt=0, sub=0),
            dict(SAMPLE, conversion=0, amort=100),
        ]:
            score = screen(deal, 0)
            with ZipFile(BytesIO(export_model(deal, score))) as archive:
                page = ET.fromstring(archive.read("xl/worksheets/sheet1.xml"))
                readiness = page.find('.//{*}c[@r="C30"]/{*}v').text
                self.assertEqual(
                    readiness, "Blocked" if score["m"]["issues"] else "Screen only"
                )
