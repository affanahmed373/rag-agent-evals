from __future__ import annotations

import re
import sys
import types
from typing import Any

CONTEXT_METRICS = ("faithfulness", "context_precision", "context_recall")
_NO_TEXT = "No retrieved chunk text was returned, so this metric is not scored."
_NO_REFERENCE_IDS = "The golden row has no source ids, so this metric is not scored."
_SUPPORT_THRESHOLD = 0.5

_metrics: tuple[Any, Any, str | None] | None = None


def score_against_reference(
    *,
    response: str,
    reference: str,
    retrieved_contexts: list[str] | None = None,
    retrieved_ids: list[str] | None = None,
    reference_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Score one golden row with RAGAS metrics that do not call a model.

    Faithfulness is the share of answer sentences whose RAGAS string similarity
    to a retrieved chunk is at least 0.5. Context precision and recall compare
    golden source ids with retrieved chunk ids. A chunk id matches a source id
    when they are equal or the chunk id starts with that source id.
    `passed` stays on fact coverage.
    """
    contexts = [text for text in (retrieved_contexts or []) if text.strip()]
    skipped: list[dict[str, str]] = []
    faithfulness = _faithfulness(response, contexts, skipped)
    precision = _id_precision(retrieved_ids or [], reference_ids or [], skipped)
    recall = _id_recall(retrieved_ids or [], reference_ids or [], skipped)
    reference = reference.strip()
    if not reference:
        skipped.insert(0, {"metric": "non_llm_string_similarity", "reason": "No expected_answer on this row."})
        skipped.insert(1, {"metric": "bleu_score", "reason": "No expected_answer on this row."})
        return {
            "non_llm_string_similarity": None,
            "bleu_score": None,
            "faithfulness": faithfulness,
            "context_precision": precision,
            "context_recall": recall,
            "retrieved_context_count": len(contexts),
            "skipped": skipped,
        }

    similarity_cls, bleu_cls, _loader_note = _reference_metrics()
    similarity = _value(similarity_cls, reference=reference, response=response)
    bleu = _value(bleu_cls, reference=reference, response=response)
    if similarity is None:
        skipped.append({"metric": "non_llm_string_similarity", "reason": "RAGAS did not return a score."})
    if bleu is None:
        skipped.append({"metric": "bleu_score", "reason": "RAGAS did not return a score."})
    result: dict[str, Any] = {
        "non_llm_string_similarity": similarity,
        "bleu_score": bleu,
        "faithfulness": faithfulness,
        "context_precision": precision,
        "context_recall": recall,
        "retrieved_context_count": len(contexts),
        "skipped": skipped,
    }
    return result


def _faithfulness(response: str, contexts: list[str], skipped: list[dict[str, str]]) -> float | None:
    if not contexts:
        skipped.append({"metric": "faithfulness", "reason": _NO_TEXT})
        return None
    sentences = _sentences(response)
    if not sentences:
        skipped.append({"metric": "faithfulness", "reason": "The answer has no sentence to compare with the chunks."})
        return None
    similarity_cls, _, _loader_note = _reference_metrics()
    supported = 0
    for sentence in sentences:
        best = 0.0
        for context in contexts:
            value = _value(similarity_cls, reference=context, response=sentence)
            if value is not None:
                best = max(best, value)
        if best >= _SUPPORT_THRESHOLD:
            supported += 1
    return round(supported / len(sentences), 4)


def _id_precision(retrieved_ids: list[str], reference_ids: list[str], skipped: list[dict[str, str]]) -> float | None:
    retrieved = _unique_ids(retrieved_ids)
    reference = _unique_ids(reference_ids)
    if not reference:
        skipped.append({"metric": "context_precision", "reason": _NO_REFERENCE_IDS})
        return None
    if not retrieved:
        skipped.append({"metric": "context_precision", "reason": _NO_TEXT})
        return None
    hits = sum(1 for item in retrieved if any(_same_source(item, source) for source in reference))
    return round(hits / len(retrieved), 4)


def _id_recall(retrieved_ids: list[str], reference_ids: list[str], skipped: list[dict[str, str]]) -> float | None:
    retrieved = _unique_ids(retrieved_ids)
    reference = _unique_ids(reference_ids)
    if not reference:
        skipped.append({"metric": "context_recall", "reason": _NO_REFERENCE_IDS})
        return None
    if not retrieved:
        skipped.append({"metric": "context_recall", "reason": _NO_TEXT})
        return None
    hits = sum(1 for source in reference if any(_same_source(item, source) for item in retrieved))
    return round(hits / len(reference), 4)


def _unique_ids(values: list[str]) -> list[str]:
    seen: set[str] = set()
    unique: list[str] = []
    for value in values:
        text = str(value).strip()
        if text and text not in seen:
            seen.add(text)
            unique.append(text)
    return unique


def _same_source(retrieved: str, reference: str) -> bool:
    left = retrieved.strip().lower()
    right = reference.strip().lower()
    return left == right or left.startswith(right + "_") or left.startswith(right + "-")


def _sentences(response: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", response)
    sentences = []
    for part in parts:
        text = part.strip(" \t-*#>")
        if len(text) >= 12:
            sentences.append(text)
    return sentences


def ragas_loader_note() -> str | None:
    """Set after the first RAGAS score. Empty when the normal import worked."""
    if _metrics is None:
        return None
    return _metrics[2]


def retrieved_texts(payload: dict[str, Any]) -> list[str]:
    """Chunk text from a chat payload. Source ids are not text.

    `contexts` and `context_chunks` often carry the same passages. Each passage
    is kept once, in the order it first appears.
    """
    texts: list[str] = []
    seen: set[str] = set()

    def add(text: str) -> None:
        stripped = text.strip()
        if stripped and stripped not in seen:
            seen.add(stripped)
            texts.append(stripped)

    for key in ("contexts", "retrieved_contexts"):
        value = payload.get(key) or []
        if isinstance(value, list):
            for item in value:
                if isinstance(item, str):
                    add(item)
    for chunk in payload.get("context_chunks") or []:
        if isinstance(chunk, dict) and isinstance(chunk.get("text"), str):
            add(chunk["text"])
    return texts


def _value(metric_cls: Any, *, reference: str, response: str) -> float | None:
    try:
        result = metric_cls().score(reference=reference, response=response)
    except Exception:
        return None
    value = getattr(result, "value", None)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return round(float(value), 4)


def _reference_metrics() -> tuple[Any, Any, str | None]:
    global _metrics
    if _metrics is not None:
        return _metrics
    try:
        from ragas.metrics.collections._bleu_score import BleuScore
        from ragas.metrics.collections._string import NonLLMStringSimilarity
        _metrics = (NonLLMStringSimilarity, BleuScore, None)
        return _metrics
    except Exception as exc:
        _drop_modules("ragas")
        _drop_modules("datasets")
        stub = types.ModuleType("datasets")
        stub.Dataset = object
        sys.modules["datasets"] = stub
        from ragas.metrics.collections._bleu_score import BleuScore
        from ragas.metrics.collections._string import NonLLMStringSimilarity
        note = (
            "Hugging Face datasets did not import "
            f"({type(exc).__name__}: {exc}). "
            "The RAGAS metric classes still ran after datasets was set to a placeholder."
        )
        _metrics = (NonLLMStringSimilarity, BleuScore, note)
        return _metrics


def _drop_modules(prefix: str) -> None:
    for name in list(sys.modules):
        if name == prefix or name.startswith(prefix + "."):
            del sys.modules[name]
