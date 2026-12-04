import io
import json
import unittest
from contextlib import redirect_stdout

import helpers
from adit_parity import cli, sections


def conf(*names):
    return [{"id": n.lower(), "name": n} for n in names]


class MatchSectionsTests(unittest.TestCase):
    def test_exact_match_ignores_case_and_punctuation(self):
        out = sections.match_sections([{"id": "specs", "name": "Full Specification"}], ["Reviews", "full specification!"])
        self.assertEqual(out, {"specs": 1})

    def test_position_fallback_when_language_differs(self):
        out = sections.match_sections(conf("Vouchers", "Reviews"), ["Voucher", "Ulasan"])
        self.assertEqual(out, {"vouchers": 0, "reviews": 1})

    def test_no_position_guess_when_counts_differ(self):
        out = sections.match_sections(conf("Vouchers", "Reviews"), ["A", "B", "C"])
        self.assertEqual(out, {"vouchers": None, "reviews": None})

    def test_each_heading_used_once(self):
        out = sections.match_sections(conf("Ulasan", "Reviews"), ["Ulasan", "Ulasan"])
        self.assertEqual(out, {"ulasan": 0, "reviews": None})

    def test_no_position_guess_when_some_text_matched(self):
        # same language: "Rekomendasi" is missing, not the same section as "Ulasan"
        out = sections.match_sections(conf("Vouchers", "Rekomendasi"), ["Vouchers", "Ulasan"])
        self.assertEqual(out, {"vouchers": 0, "rekomendasi": None})
        out = sections.match_sections(conf("A", "B", "C"), ["X", "b", "Y"])
        self.assertEqual(out, {"a": None, "b": 1, "c": None})

    def test_empty_inputs(self):
        self.assertEqual(sections.match_sections([], []), {})
        self.assertEqual(sections.match_sections(conf("A"), []), {"a": None})

    def test_cli_match_sections_prints_json(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli.main(["match-sections", json.dumps(conf("A")), json.dumps(["a"])])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(buf.getvalue()), {"a": 0})


if __name__ == "__main__":
    unittest.main()
