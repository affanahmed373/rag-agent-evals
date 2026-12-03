from __future__ import annotations

import json
import unittest
from pathlib import Path

from rag_agent_evals.agreement import judge_agreement
from rag_agent_evals.report_html import render_report
from rag_agent_evals.schemas import JUDGE_METRICS


def _pair(row_id: str, human_tone: int, judge_tone: int) -> dict:
    human = {name: 5 for name in JUDGE_METRICS}
    judge = {name: 5 for name in JUDGE_METRICS}
    human["tone"] = human_tone
    judge["tone"] = judge_tone
    return {"id": row_id, "human": human, "judge": {"scores": judge}}


ROOT = Path(__file__).resolve().parents[1]


class AgreementTests(unittest.TestCase):
    def test_checked_in_labels_cover_the_twenty_retail_answers(self) -> None:
        payload = json.loads((ROOT / "offline" / "data" / "judge_labels.json").read_text(encoding="utf-8"))
        self.assertEqual([row["id"] for row in payload["rows"]], [f"q{i:03d}" for i in range(1, 21)])
        paired = [
            {"id": row["id"], "human": row["human"], "judge": {"scores": dict(row["human"])}}
            for row in payload["rows"]
        ]
        report = judge_agreement(paired)
        self.assertTrue(report["measured"])
        self.assertEqual(report["labelled"], 20)
        self.assertEqual(report["exact_rate"], 1.0)

    def test_fewer_than_15_labels_is_not_a_rate(self) -> None:
        report = judge_agreement([_pair("q1", 5, 3)])
        self.assertFalse(report["measured"])
        self.assertEqual(report["labelled"], 1)
        self.assertNotIn("exact_rate", report)
        self.assertIn("15", report["reason"])

    def test_fifteen_labels_report_exact_agreement(self) -> None:
        rows = [_pair(f"q{index}", 5, 5) for index in range(14)]
        rows.append(_pair("q14", 5, 3))
        report = judge_agreement(rows)
        self.assertTrue(report["measured"])
        self.assertEqual(report["labelled"], 15)
        self.assertEqual(report["by_dimension"]["tone"]["exact_rate"], 0.93)
        self.assertEqual(report["by_dimension"]["correctness"]["exact_rate"], 1.0)
        self.assertEqual(report["full_row_rate"], 0.93)

    def test_html_shows_scores_and_the_missing_agreement(self) -> None:
        page = render_report(
            {
                "agent": "spice-shop",
                "count": 1,
                "passed": 1,
                "average_facts_coverage": 1.0,
                "average_cost_eur": None,
                "results": [
                    {
                        "id": "q1",
                        "question": "Price <script> for atta?",
                        "passed": True,
                        "latency_ms": 1.2,
                        "ragas": {"retrieved_context_count": 0},
                        "judge": {
                            "model": "deepseek-chat",
                            "scores": {
                                "correctness": 5,
                                "groundedness": 1,
                                "completeness": 5,
                                "helpfulness": 5,
                                "tone": 3,
                            },
                        },
                    }
                ],
            }
        )
        self.assertNotIn("<script>", page)
        self.assertIn("Price &lt;script&gt; for atta?", page)
        self.assertIn("groundedness", page)
        self.assertIn("0 hand labels", page)
        self.assertIn("no retrieved chunk text", page)
        self.assertIn("not returned", page)
        self.assertIn("client round trip", page)


if __name__ == "__main__":
    unittest.main()
