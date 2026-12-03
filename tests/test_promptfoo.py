from __future__ import annotations

import unittest
from pathlib import Path

import yaml

from rag_agent_evals.promptfoo_cases import build_cases

ROOT = Path(__file__).resolve().parents[1]


class PromptfooCaseTests(unittest.TestCase):
    def test_cases_cover_the_retail_set_and_the_refusals(self) -> None:
        cases = build_cases()
        ids = [case["description"] for case in cases]
        self.assertEqual(ids[:20], [f"q{i:03d}" for i in range(1, 21)])
        self.assertEqual(ids[20:], ["a001", "a002", "a003", "a004", "a005"])
        self.assertNotIn("m001", ids)
        q001 = cases[0]
        self.assertIn("Berlin", q001["vars"]["question"])
        self.assertIn("Berlin", q001["assert"][0]["value"])

    def test_checked_in_file_matches_the_builder(self) -> None:
        path = ROOT / "promptfoo" / "tests.yaml"
        saved = yaml.safe_load(path.read_text(encoding="utf-8"))
        self.assertEqual(saved, build_cases())


if __name__ == "__main__":
    unittest.main()
