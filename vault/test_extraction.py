from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from .extraction import MODEL, RULES, extract_note


class NoteReviewTests(TestCase):
    def test_explicit_gap(self) -> None:
        note = "The price gap was $9.5M. Resume if the seller moves."
        result = extract_note(note, use_model=False)
        self.assertEqual(result["blocker"], "Valuation")
        self.assertEqual(result["price_gap"], "$9.5M")
        self.assertEqual(result["reopen"], "Resume if the seller moves.")

    def test_no_inferred_gap(self) -> None:
        for note in (
            "$13M ask and $5M offer.",
            "EBITDA of $9M.",
            "The $9M financing gap.",
            "Price gap was $1M. Price gap was $2M.",
        ):
            self.assertEqual(extract_note(note, use_model=False)["price_gap"], "")

    @patch("vault.extraction.BINARY")
    @patch("vault.extraction.subprocess.run")
    def test_grounded_selection(self, call, binary) -> None:
        binary.is_file.return_value = True
        note = "Q1 update. Board would not sell. Resume after shareholder vote."
        call.return_value = SimpleNamespace(stdout="Management|2|3")
        result = extract_note(note)
        self.assertEqual(result["method"], MODEL)
        self.assertEqual(result["evidence"], "Board would not sell.")
        self.assertEqual(result["reopen"], "Resume after shareholder vote.")
        for malformed in ("Made up|1|2", "Return|99|0", "unavailable"):
            call.return_value = SimpleNamespace(stdout=malformed)
            result = extract_note(note)
            self.assertEqual(result["method"], RULES)
            for key in ("reopen", "evidence", "price_gap"):
                self.assertIn(result[key], note)
