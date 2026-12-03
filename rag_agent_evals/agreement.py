from __future__ import annotations

from typing import Any

from rag_agent_evals.schemas import JUDGE_METRICS

AGREEMENT_MIN = 15
ALLOWED_SCORES = frozenset({1, 3, 5})


def judge_agreement(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare hand scores with judge scores. Below 15 labels, do not report a rate."""
    labelled = _labelled_rows(rows)
    judged = sum(1 for row in rows if isinstance((row.get("judge") or {}).get("scores"), dict))
    report: dict[str, Any] = {
        "measured": False,
        "labelled": len(labelled),
        "judged": judged,
        "required": AGREEMENT_MIN,
    }
    if len(labelled) < AGREEMENT_MIN:
        report["reason"] = (
            f"Need {AGREEMENT_MIN} to 20 hand-labelled answers. "
            f"This report has {len(labelled)} hand labels and {judged} judged answers."
        )
        return report

    exact_cells = 0
    total_cells = 0
    full_rows = 0
    per_dimension: dict[str, dict[str, float]] = {}
    for name in JUDGE_METRICS:
        matches = 0
        abs_diff = 0
        for _row_id, human, judge in labelled:
            matches += int(human[name] == judge[name])
            abs_diff += abs(int(human[name]) - int(judge[name]))
        count = len(labelled)
        per_dimension[name] = {
            "exact_rate": round(matches / count, 2),
            "mean_abs_diff": round(abs_diff / count, 2),
        }
        exact_cells += matches
        total_cells += count
    for _row_id, human, judge in labelled:
        if all(human[name] == judge[name] for name in JUDGE_METRICS):
            full_rows += 1
    report["measured"] = True
    report["exact_rate"] = round(exact_cells / total_cells, 2)
    report["full_row_rate"] = round(full_rows / len(labelled), 2)
    report["by_dimension"] = per_dimension
    return report


def _labelled_rows(rows: list[dict[str, Any]]) -> list[tuple[str, dict[str, int], dict[str, int]]]:
    labelled = []
    for index, row in enumerate(rows):
        human = row.get("human")
        judge = (row.get("judge") or {}).get("scores")
        if not isinstance(human, dict) or not isinstance(judge, dict):
            continue
        human_scores = _scores(human, f"rows[{index}].human")
        judge_scores = _scores(judge, f"rows[{index}].judge")
        labelled.append((str(row.get("id") or index), human_scores, judge_scores))
    return labelled


def _scores(payload: dict[str, Any], label: str) -> dict[str, int]:
    scores: dict[str, int] = {}
    for name in JUDGE_METRICS:
        if name not in payload:
            raise ValueError(f"{label} is missing {name}.")
        score = payload[name]
        if score not in ALLOWED_SCORES:
            raise ValueError(f"{label} score for {name} must be 1, 3, or 5.")
        scores[name] = int(score)
    return scores
