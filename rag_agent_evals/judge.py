from __future__ import annotations

import json
import re
from typing import Any, Callable

from rag_agent_evals.dataset import load_rubric
from rag_agent_evals.schemas import JUDGE_METRICS

ALLOWED_SCORES = frozenset({1, 3, 5})
Complete = Callable[[str], str]


def judge_answer(
    *,
    question: str,
    expected: str,
    answer: str,
    contexts: list[str],
    complete: Complete,
    rubric_path: str = "offline/data/rubric.yaml",
) -> dict[str, Any]:
    """Score one reply with the rubric. The caller decides pass or fail separately."""
    names = _dimension_names(load_rubric(rubric_path))
    prompt = _prompt(
        question=question,
        expected=expected,
        answer=answer,
        contexts=contexts,
        rubric_path=rubric_path,
        names=names,
    )
    try:
        raw = complete(prompt)
        return _scores_from_text(raw, names)
    except (json.JSONDecodeError, ValueError, RuntimeError) as exc:
        return {"skipped": str(exc)}


def _dimension_names(rubric: dict[str, Any]) -> list[str]:
    names = [str(item["name"]) for item in rubric.get("dimensions") or [] if item.get("name")]
    if tuple(names) != JUDGE_METRICS:
        expected = ", ".join(JUDGE_METRICS)
        found = ", ".join(names) or "(none)"
        raise ValueError(f"Rubric dimensions must be {expected}. Found {found}.")
    return names


def _prompt(
    *,
    question: str,
    expected: str,
    answer: str,
    contexts: list[str],
    rubric_path: str,
    names: list[str],
) -> str:
    rubric = load_rubric(rubric_path)
    lines = []
    for item in rubric["dimensions"]:
        scale = item.get("scale") or {}
        choices = ", ".join(f"{score}: {scale[score]}" for score in sorted(scale, key=int))
        lines.append(f"- {item['name']}: {item.get('description', '')} Scores: {choices}")
    context_text = "\n".join(contexts) if contexts else "(none)"
    fields = ", ".join(names)
    return (
        "Score the reply using only this rubric. "
        "Each score must be 1, 3, or 5. "
        "Groundedness uses only the retrieved text below. "
        "Return one JSON object and no other text. "
        f"Keys: {fields}. Each value is an integer score.\n\n"
        f"Rubric:\n" + "\n".join(lines) + "\n\n"
        f"Question:\n{question}\n\n"
        f"Reference answer:\n{expected}\n\n"
        f"Reply:\n{answer}\n\n"
        f"Retrieved text:\n{context_text}\n"
    )


def _scores_from_text(raw: str, names: list[str]) -> dict[str, Any]:
    parsed = _extract_json(raw)
    scores: dict[str, int] = {}
    for name in names:
        if name not in parsed:
            raise ValueError(f"Judge JSON is missing {name}.")
        score = parsed[name]
        if isinstance(score, dict):
            score = score.get("score")
        if score not in ALLOWED_SCORES:
            raise ValueError(f"Judge score for {name} must be 1, 3, or 5.")
        scores[name] = int(score)
    average = round(sum(scores.values()) / len(scores), 2)
    return {"scores": scores, "average_score": average}


def _extract_json(raw: str) -> dict[str, Any]:
    text = raw.strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, flags=re.DOTALL)
    if fenced:
        text = fenced.group(1)
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            text = text[start : end + 1]
    payload = json.loads(text)
    if not isinstance(payload, dict):
        raise ValueError("Judge response must be a JSON object.")
    return payload
