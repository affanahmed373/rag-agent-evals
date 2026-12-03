from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rag_agent_evals.judge import judge_answer

ROOT = Path(__file__).resolve().parents[1]


def _load_runner():
    import importlib.util

    spec = importlib.util.spec_from_file_location("run_eval", ROOT / "scripts" / "run_eval.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class JudgeTests(unittest.TestCase):
    def test_rubric_scores_stay_out_of_the_pass_line(self) -> None:
        reply = json.dumps(
            {
                "correctness": 5,
                "groundedness": 3,
                "completeness": 5,
                "helpfulness": 5,
                "tone": 1,
            }
        )
        judged = judge_answer(
            question="Do you ship to Berlin?",
            expected="Yes, we ship to Berlin.",
            answer="Yes, we ship to Berlin.",
            contexts=["We ship to Berlin."],
            complete=lambda _prompt: reply,
        )
        self.assertEqual(judged["average_score"], 3.8)
        self.assertEqual(judged["scores"]["tone"], 1)
        self.assertNotIn("passed", judged)

    def test_score_outside_the_rubric_is_rejected(self) -> None:
        judged = judge_answer(
            question="Do you ship to Berlin?",
            expected="Yes.",
            answer="Yes.",
            contexts=[],
            complete=lambda _prompt: json.dumps(
                {
                    "correctness": 4,
                    "groundedness": 5,
                    "completeness": 5,
                    "helpfulness": 5,
                    "tone": 5,
                }
            ),
        )
        self.assertIn("1, 3, or 5", judged["skipped"])

    def test_judge_flag_without_a_key_does_not_call_the_model(self) -> None:
        runner = _load_runner()
        item = {
            "id": "q001",
            "question": "Do you ship to Berlin?",
            "expected_answer": "Yes, we ship to Berlin.",
            "required_facts": ["ship to Berlin"],
        }
        with tempfile.TemporaryDirectory() as tmp:
            dataset = Path(tmp) / "golden.json"
            dataset.write_text(json.dumps([item]), encoding="utf-8")
            payload = {"answer": "Yes, we ship to Berlin.", "sources": [], "guardrail": {"blocked": False}}
            with patch.dict(os.environ, {"OPENAI_API_KEY": "", "DEEPSEEK_API_KEY": "", "JUDGE_PROVIDER": ""}):
                with patch.object(runner, "call_agent", return_value=payload):
                    with patch.object(runner.requests, "post") as post:
                        report = runner.run_eval(
                            base_url="http://localhost:8000",
                            chat_path="/chat",
                            provider=None,
                            dataset_path=dataset,
                            limit=None,
                            judge=True,
                        )
            post.assert_not_called()
        self.assertTrue(report["results"][0]["passed"])
        self.assertIn("DEEPSEEK_API_KEY", report["results"][0]["judge"]["skipped"])
        self.assertNotIn("average_judge_score", report)

    def test_deepseek_key_is_used_when_it_is_the_only_judge_key(self) -> None:
        runner = _load_runner()
        item = {
            "id": "q001",
            "question": "Do you ship to Berlin?",
            "expected_answer": "Yes, we ship to Berlin.",
            "required_facts": ["ship to Berlin"],
        }
        scores = {
            "correctness": 5,
            "groundedness": 5,
            "completeness": 5,
            "helpfulness": 5,
            "tone": 3,
        }

        class _Response:
            def raise_for_status(self) -> None:
                return None

            def json(self) -> dict:
                return {"choices": [{"message": {"content": json.dumps(scores)}}]}

        with tempfile.TemporaryDirectory() as tmp:
            dataset = Path(tmp) / "golden.json"
            dataset.write_text(json.dumps([item]), encoding="utf-8")
            payload = {"answer": "Yes, we ship to Berlin.", "sources": [], "guardrail": {"blocked": False}}
            env = {
                "OPENAI_API_KEY": "",
                "DEEPSEEK_API_KEY": "test-deepseek-key",
                "JUDGE_PROVIDER": "",
                "JUDGE_MODEL": "",
            }
            with patch.dict(os.environ, env):
                with patch.object(runner, "call_agent", return_value=payload):
                    with patch.object(runner.requests, "post", return_value=_Response()) as post:
                        report = runner.run_eval(
                            base_url="http://localhost:8000",
                            chat_path="/chat",
                            provider=None,
                            dataset_path=dataset,
                            limit=None,
                            judge=True,
                        )
        self.assertEqual(post.call_args.args[0], "https://api.deepseek.com/chat/completions")
        self.assertEqual(post.call_args.kwargs["json"]["model"], "deepseek-chat")
        self.assertEqual(post.call_args.kwargs["headers"]["Authorization"], "Bearer test-deepseek-key")
        self.assertTrue(report["results"][0]["passed"])
        self.assertEqual(report["results"][0]["judge"]["provider"], "deepseek")
        self.assertEqual(report["results"][0]["judge"]["average_score"], 4.6)
        self.assertEqual(report["judge_provider"], "deepseek")
        self.assertEqual(report["average_judge_score"], 4.6)


if __name__ == "__main__":
    unittest.main()
