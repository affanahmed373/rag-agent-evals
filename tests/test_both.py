from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

from rag_agent_evals.report_html import render_report

ROOT = Path(__file__).resolve().parents[1]


def _load_runner():
    spec = importlib.util.spec_from_file_location("run_eval", ROOT / "scripts" / "run_eval.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class BothAgentsTests(unittest.TestCase):
    def test_one_command_scores_each_golden_file(self) -> None:
        runner = _load_runner()
        item = {
            "id": "q001",
            "question": "Do you ship to Berlin?",
            "expected_answer": "Yes, we ship to Berlin.",
            "required_facts": ["Berlin"],
        }

        def fake_load(path):
            self.loaded.append(Path(path).name)
            return [item]

        self.loaded = []
        payload = {"answer": "Yes, we ship to Berlin.", "sources": [], "guardrail": {"blocked": False}}
        with patch.object(runner, "load_dataset", side_effect=fake_load):
            with patch.object(runner, "call_spice_shop", return_value=payload) as spice:
                with patch.object(runner, "call_agent", return_value=payload) as retail:
                    report = runner.run_both(
                        base_url="http://localhost:8000",
                        chat_path="/chat",
                        provider=None,
                        limit=None,
                        spice_shop_root=ROOT,
                    )
        spice.assert_called_once()
        retail.assert_called_once()
        self.assertEqual(self.loaded, ["spice_shop_golden_qa.json", "golden_qa.json"])
        self.assertEqual([row["agent"] for row in report["agents"]], ["spice-shop", "http"])
        self.assertTrue(all(row["pass_rate"] == 1.0 for row in report["agents"]))
        page = render_report(report)
        self.assertIn("Both shop agents", page)
        self.assertIn("spice-shop", page)
        self.assertIn("http", page)
        self.assertNotIn("not in this file", page)


if __name__ == "__main__":
    unittest.main()
