from __future__ import annotations

import sys
import types
from typing import Any

CONTEXT_METRICS = ("faithfulness", "context_precision", "context_recall")
_NO_TEXT = "No retrieved chunk text was returned, so this metric is not scored."
_NEEDS_JUDGE = "Chunk text is present. This metric needs an LLM judge and is not called on the offline run."

_metrics: tuple[Any, Any, str | None] | None = None


def score_against_reference(
    *,
    response: str,
    reference: str,
    retrieved_contexts: list[str] | None = None,
) -> dict[str, Any]:
    """Score one golden row with RAGAS metrics that do not call a model.

    `passed` stays on fact coverage. These numbers are a separate measurement.
    """
    contexts = [text for text in (retrieved_contexts or []) if text.strip()]
    context_reason = _NEEDS_JUDGE if contexts else _NO_TEXT
    skipped = [{"metric": name, "reason": context_reason} for name in CONTEXT_METRICS]
    reference = reference.strip()
    if not reference:
        skipped.insert(0, {"metric": "non_llm_string_similarity", "reason": "No expected_answer on this row."})
        skipped.insert(1, {"metric": "bleu_score", "reason": "No expected_answer on this row."})
        return {
            "non_llm_string_similarity": None,
            "bleu_score": None,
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
        "retrieved_context_count": len(contexts),
        "skipped": skipped,
    }
    return result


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
