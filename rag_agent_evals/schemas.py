from __future__ import annotations

from typing import Any

REQUIRED_ITEM_FIELDS = ("id", "question")
DIFFICULTIES = frozenset({"easy", "medium", "hard"})

# Filled by the runner from the answer text. Not model opinions.
DETERMINISTIC_METRICS = ("facts_coverage", "exact_match", "passed")

# Names from offline/data/rubric.yaml. A later judge may fill these. This phase does not.
JUDGE_METRICS = (
    "correctness",
    "groundedness",
    "completeness",
    "helpfulness",
    "tone",
)


def validate_dataset(payload: Any, *, path: str = "dataset") -> None:
    """Raise ValueError when a golden file does not match the eval item contract."""
    if not isinstance(payload, list):
        raise ValueError(f"Dataset at {path} must be a JSON list of objects")

    seen: set[str] = set()
    for index, item in enumerate(payload):
        label = f"{path}[{index}]"
        if not isinstance(item, dict):
            raise ValueError(f"{label} must be an object")
        _require_text(item, "id", label)
        _require_text(item, "question", label)
        item_id = item["id"]
        if item_id in seen:
            raise ValueError(f"Duplicate dataset id {item_id!r} at {label}")
        seen.add(item_id)
        _optional_text(item, "expected_answer", label)
        _optional_text(item, "source_type", label)
        _optional_texts(item, "required_facts", label)
        _optional_fact_matches(item, label)
        _optional_texts(item, "source_ids", label)
        _optional_guardrail(item, label)
        if "difficulty" in item and item["difficulty"] is not None:
            if item["difficulty"] not in DIFFICULTIES:
                allowed = ", ".join(sorted(DIFFICULTIES))
                raise ValueError(f"{label}.difficulty must be one of: {allowed}")


def _require_text(item: dict, field: str, label: str) -> None:
    value = item.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label}.{field} must be a non-empty string")


def _optional_text(item: dict, field: str, label: str) -> None:
    if field not in item or item[field] is None:
        return
    if not isinstance(item[field], str):
        raise ValueError(f"{label}.{field} must be a string")


def _optional_fact_matches(item: dict, label: str) -> None:
    """When present, every required fact needs one or more alternative phrases."""
    if "fact_matches" not in item or item["fact_matches"] is None:
        return
    matches = item["fact_matches"]
    if not isinstance(matches, dict):
        raise ValueError(f"{label}.fact_matches must be an object of fact label to phrases")
    required = item.get("required_facts") or []
    if not isinstance(required, list):
        return
    unknown = sorted(set(matches) - set(required))
    if unknown:
        raise ValueError(f"{label}.fact_matches has unknown labels: {', '.join(unknown)}")
    missing = [fact for fact in required if fact not in matches]
    if missing:
        raise ValueError(f"{label}.fact_matches is missing labels: {', '.join(missing)}")
    for fact, phrases in matches.items():
        if not isinstance(phrases, list) or not phrases or any(not isinstance(phrase, str) or not phrase.strip() for phrase in phrases):
            raise ValueError(f"{label}.fact_matches[{fact!r}] must be a list of non-empty strings")


def _optional_guardrail(item: dict, label: str) -> None:
    """A refusal row can require the agent's guardrail code. Absent means no check."""
    if "expect_guardrail" not in item or item["expect_guardrail"] is None:
        return
    expected = item["expect_guardrail"]
    if not isinstance(expected, dict):
        raise ValueError(f"{label}.expect_guardrail must be an object")
    unknown = sorted(set(expected) - {"blocked", "code"})
    if unknown:
        raise ValueError(f"{label}.expect_guardrail has unknown fields: {', '.join(unknown)}")
    if "blocked" in expected and not isinstance(expected["blocked"], bool):
        raise ValueError(f"{label}.expect_guardrail.blocked must be true or false")
    code = expected.get("code")
    if code is not None and (not isinstance(code, str) or not code.strip()):
        raise ValueError(f"{label}.expect_guardrail.code must be a non-empty string")


def _optional_texts(item: dict, field: str, label: str) -> None:
    if field not in item or item[field] is None:
        return
    values = item[field]
    if not isinstance(values, list) or any(not isinstance(value, str) or not value.strip() for value in values):
        raise ValueError(f"{label}.{field} must be a list of non-empty strings")
