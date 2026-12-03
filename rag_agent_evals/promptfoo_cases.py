"""Promptfoo cases for the retail golden set and the measured refusals.

The harness still decides pass or fail. These cases call the same /chat endpoint
and check one phrase per required fact. Urdu and German questions are not included.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from rag_agent_evals.dataset import load_dataset

ROOT = Path(__file__).resolve().parents[1]


def build_cases(
    retail_path: Path | None = None,
    v2_path: Path | None = None,
) -> list[dict[str, Any]]:
    retail = load_dataset(retail_path or ROOT / "offline" / "data" / "golden_qa.json")
    v2 = load_dataset(v2_path or ROOT / "offline" / "data" / "golden_qa_v2.json")
    refusals = [item for item in v2 if str(item["id"]).startswith("a")]
    return [_case(item) for item in retail] + [_case(item) for item in refusals]


def write_cases(path: Path, cases: list[dict[str, Any]] | None = None) -> None:
    payload = cases if cases is not None else build_cases()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.safe_dump(payload, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )


def _case(item: dict[str, Any]) -> dict[str, Any]:
    asserts = []
    phrases = item.get("fact_matches") or {}
    for fact in item.get("required_facts") or []:
        options = phrases.get(fact) or [fact.replace("_", " ")]
        asserts.append({"type": "icontains", "value": options[0]})
    return {
        "description": item["id"],
        "vars": {"question": item["question"]},
        "assert": asserts,
    }
