from __future__ import annotations

from typing import Any

PASS_THRESHOLD = 0.75


def facts_coverage(
    answer: str,
    required_facts: list[str],
    fact_matches: dict[str, list[str]] | None = None,
) -> float:
    """Share of required facts found in the answer.

    A fact with phrases matches when any phrase occurs. Any-of, not all-of.
    A fact with no phrases still matches its label, with `_` read as a space.
    """
    lowered = answer.lower()
    if not required_facts:
        return 1.0

    phrases_for = fact_matches or {}
    matches = 0
    for fact in required_facts:
        phrases = phrases_for.get(fact)
        if phrases:
            found = any(phrase.lower() in lowered for phrase in phrases)
        else:
            normalized = fact.lower().replace("_", " ")
            found = normalized in lowered or fact.lower() in lowered
        if found:
            matches += 1
    return round(matches / len(required_facts), 2)


def exact_match(answer: str, expected_answer: str) -> bool:
    expected = expected_answer.strip()
    return bool(expected) and expected in answer


def guardrail_matches(item: dict[str, Any], answer_payload: dict[str, Any]) -> bool:
    """True when the row does not name a guardrail, or the reply has that code."""
    expected = item.get("expect_guardrail")
    if not expected:
        return True
    actual = answer_payload.get("guardrail") or {}
    if "blocked" in expected and bool(actual.get("blocked")) is not bool(expected["blocked"]):
        return False
    code = expected.get("code")
    if code is not None and actual.get("code") != code:
        return False
    return True


def row_passed(*, agent: str, exact: bool, facts_score: float, expected_answer: str) -> bool:
    """Spice-shop rows with an expected answer pass only on that exact substring.

    Retail and other HTTP rows pass on fact coverage. That split is the current CLI rule.
    """
    if agent == "spice-shop" and expected_answer.strip():
        return exact
    return facts_score >= PASS_THRESHOLD


def score_item(item: dict[str, Any], answer: str, answer_payload: dict[str, Any], *, agent: str) -> dict[str, Any]:
    required = item.get("required_facts", [])
    phrases = item.get("fact_matches") or {}
    expected = str(item.get("expected_answer", ""))
    coverage = facts_coverage(answer, required, phrases)
    matched = exact_match(answer, expected)
    return {
        "id": item["id"],
        "question": item["question"],
        "expected_answer": item.get("expected_answer", ""),
        "answer": answer,
        "required_facts": required,
        "fact_matches": phrases,
        "facts_coverage": coverage,
        "exact_match": matched,
        "passed": row_passed(agent=agent, exact=matched, facts_score=coverage, expected_answer=expected)
        and guardrail_matches(item, answer_payload),
        "sources": answer_payload.get("sources", []),
        "guardrail": answer_payload.get("guardrail", {"blocked": False}),
    }


def require_pass_rate(pass_rate: float, minimum: float | None) -> None:
    """Stop the run when the pass rate is under the CI bar. None sets no bar."""
    if minimum is None:
        return
    if minimum < 0 or minimum > 1:
        raise SystemExit("Minimum pass rate must be between 0 and 1.")
    if pass_rate < minimum:
        raise SystemExit(f"Pass rate {pass_rate} is below the minimum {minimum}.")


def question_cost_eur(payload: dict[str, Any]) -> float | None:
    """Use a euro cost the agent returned. Do not convert dollars or estimate from tokens."""
    value = payload.get("cost_eur")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return round(float(value), 6)
    return None


def summarize(
    *,
    agent: str,
    base_url: str | None,
    provider: str | None,
    items: list[dict[str, Any]],
    ragas_loader_note: str | None = None,
) -> dict[str, Any]:
    count = len(items)
    passed = sum(1 for row in items if row["passed"])
    average = sum(row["facts_coverage"] for row in items) / count if count else 0.0
    report: dict[str, Any] = {
        "agent": agent,
        "base_url": base_url,
        "provider": provider,
        "count": count,
        "passed": passed,
        "pass_rate": round(passed / count, 2) if count else 0.0,
        "average_facts_coverage": round(average, 2),
    }
    similarity = _ragas_average(items, "non_llm_string_similarity")
    bleu = _ragas_average(items, "bleu_score")
    if similarity is not None or bleu is not None:
        report["average_ragas_similarity"] = similarity
        report["average_ragas_bleu"] = bleu
    for field, name in (
        ("faithfulness", "average_ragas_faithfulness"),
        ("context_precision", "average_ragas_context_precision"),
        ("context_recall", "average_ragas_context_recall"),
    ):
        value = _ragas_average(items, field)
        if value is not None:
            report[name] = value
    judge_scores = [
        float(judge["average_score"])
        for row in items
        if isinstance((judge := row.get("judge") or {}).get("average_score"), (int, float))
        and not isinstance(judge["average_score"], bool)
    ]
    if items and len(judge_scores) == len(items):
        report["average_judge_score"] = round(sum(judge_scores) / len(judge_scores), 2)
    reported_providers = [
        row.get("provider")
        for row in items
        if isinstance(row.get("provider"), str) and row["provider"].strip()
    ]
    if reported_providers and all(name == reported_providers[0] for name in reported_providers):
        report["provider"] = reported_providers[0]
    reported_modes = [
        row.get("retrieval_mode")
        for row in items
        if isinstance(row.get("retrieval_mode"), str) and row["retrieval_mode"].strip()
    ]
    if reported_modes and all(mode == reported_modes[0] for mode in reported_modes):
        report["retrieval_mode"] = reported_modes[0]
    report["average_latency_ms"] = _numeric_average(items, "latency_ms")
    report["average_cost_eur"] = _numeric_average(items, "cost_eur")
    if ragas_loader_note:
        report["ragas_loader_note"] = ragas_loader_note
    report["results"] = items
    return report


def _numeric_average(items: list[dict[str, Any]], field: str) -> float | None:
    values = []
    for row in items:
        value = row.get(field)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            values.append(float(value))
    if len(values) != len(items) or not values:
        return None
    return round(sum(values) / len(values), 4)


def _ragas_average(items: list[dict[str, Any]], field: str) -> float | None:
    values = []
    for row in items:
        ragas = row.get("ragas") or {}
        value = ragas.get(field)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            values.append(float(value))
    if not values:
        return None
    return round(sum(values) / len(values), 4)
