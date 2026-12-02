from __future__ import annotations

from typing import Any

PASS_THRESHOLD = 0.75


def facts_coverage(answer: str, required_facts: list[str]) -> float:
    lowered = answer.lower()
    if not required_facts:
        return 1.0

    matches = 0
    for fact in required_facts:
        normalized = fact.lower().replace("_", " ")
        if normalized in lowered or fact.lower() in lowered:
            matches += 1
    return round(matches / len(required_facts), 2)


def exact_match(answer: str, expected_answer: str) -> bool:
    expected = expected_answer.strip()
    return bool(expected) and expected in answer


def row_passed(*, agent: str, exact: bool, facts_score: float, expected_answer: str) -> bool:
    """Spice-shop rows with an expected answer pass only on that exact substring.

    Retail and other HTTP rows pass on fact coverage. That split is the current CLI rule.
    """
    if agent == "spice-shop" and expected_answer.strip():
        return exact
    return facts_score >= PASS_THRESHOLD


def score_item(item: dict[str, Any], answer: str, answer_payload: dict[str, Any], *, agent: str) -> dict[str, Any]:
    required = item.get("required_facts", [])
    expected = str(item.get("expected_answer", ""))
    coverage = facts_coverage(answer, required)
    matched = exact_match(answer, expected)
    return {
        "id": item["id"],
        "question": item["question"],
        "expected_answer": item.get("expected_answer", ""),
        "answer": answer,
        "required_facts": required,
        "facts_coverage": coverage,
        "exact_match": matched,
        "passed": row_passed(agent=agent, exact=matched, facts_score=coverage, expected_answer=expected),
        "sources": answer_payload.get("sources", []),
        "guardrail": answer_payload.get("guardrail", {"blocked": False}),
    }


def summarize(
    *,
    agent: str,
    base_url: str,
    provider: str | None,
    items: list[dict[str, Any]],
) -> dict[str, Any]:
    count = len(items)
    passed = sum(1 for row in items if row["passed"])
    average = sum(row["facts_coverage"] for row in items) / count if count else 0.0
    return {
        "agent": agent,
        "base_url": base_url,
        "provider": provider,
        "count": count,
        "passed": passed,
        "pass_rate": round(passed / count, 2) if count else 0.0,
        "average_facts_coverage": round(average, 2),
        "results": items,
    }
