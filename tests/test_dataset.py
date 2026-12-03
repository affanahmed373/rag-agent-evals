from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from rag_agent_evals.dataset import load_dataset
from rag_agent_evals.schemas import JUDGE_METRICS, validate_dataset

ROOT = Path(__file__).resolve().parents[1]


class DatasetContractTests(unittest.TestCase):
    def test_checked_in_datasets_load(self) -> None:
        retail = load_dataset(ROOT / "offline" / "data" / "golden_qa.json")
        spice = load_dataset(ROOT / "offline" / "data" / "spice_shop_golden_qa.json")
        self.assertEqual(len(retail), 20)
        self.assertEqual(len(spice), 4)
        self.assertEqual([item["id"] for item in retail], [f"q{i:03d}" for i in range(1, 21)])
        self.assertEqual(list((ROOT / "online").glob("*.json")), [])

    def test_rubric_names_stay_out_of_the_deterministic_report(self) -> None:
        self.assertEqual(
            JUDGE_METRICS,
            ("correctness", "groundedness", "completeness", "helpfulness", "tone"),
        )

    def test_duplicate_id_is_rejected(self) -> None:
        payload = [
            {"id": "q001", "question": "First?"},
            {"id": "q001", "question": "Again?"},
        ]
        with self.assertRaisesRegex(ValueError, "Duplicate dataset id"):
            validate_dataset(payload)

    def test_retail_facts_each_have_a_phrase(self) -> None:
        retail = load_dataset(ROOT / "offline" / "data" / "golden_qa.json")
        for item in retail:
            self.assertEqual(set(item["fact_matches"]), set(item["required_facts"]))

    def test_fact_matches_must_cover_every_label(self) -> None:
        payload = [
            {
                "id": "q001",
                "question": "Do you ship to Berlin?",
                "required_facts": ["ships_to_berlin", "express_available"],
                "fact_matches": {"ships_to_berlin": ["Berlin"]},
            }
        ]
        with self.assertRaisesRegex(ValueError, "missing labels"):
            validate_dataset(payload)

    def test_missing_question_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "question"):
            validate_dataset([{"id": "q001"}])

    def test_load_dataset_checks_the_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            path.write_text(json.dumps({"id": "q001"}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "JSON list"):
                load_dataset(path)


if __name__ == "__main__":
    unittest.main()
