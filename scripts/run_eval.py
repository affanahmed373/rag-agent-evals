#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Callable, Dict, List

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
OPENAI_CHAT_URL = "https://api.openai.com/v1/chat/completions"
DEEPSEEK_CHAT_URL = "https://api.deepseek.com/chat/completions"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from rag_agent_evals.dataset import load_dataset
from rag_agent_evals.agreement import judge_agreement
from rag_agent_evals.judge import judge_answer
from rag_agent_evals.offline.ragas_eval import ragas_loader_note, retrieved_texts, score_against_reference
from rag_agent_evals.report_html import write_report
from rag_agent_evals.scoring import question_cost_eur, require_pass_rate, score_item, summarize


def call_spice_shop(root: Path, query: str) -> Dict[str, Any]:
    root_str = str(root)
    if root_str not in sys.path:
        sys.path.insert(0, root_str)
    from eval_api import answer

    return {"answer": answer(query), "sources": [], "tool_info": "invoice_lines", "guardrail": {"blocked": False}}


def call_agent(
    base_url: str,
    chat_path: str,
    query: str,
    provider: str | None = None,
    retrieval_mode: str | None = None,
) -> Dict[str, Any]:
    url = base_url.rstrip("/") + (chat_path if chat_path.startswith("/") else f"/{chat_path}")
    payload: Dict[str, Any] = {"query": query}
    if provider:
        payload["provider"] = provider
    if retrieval_mode:
        payload["retrieval_mode"] = retrieval_mode

    response = requests.post(url, json=payload, timeout=120)
    response.raise_for_status()
    data = response.json()
    forwarded: Dict[str, Any] = {
        "answer": data.get("answer", ""),
        "sources": data.get("sources", []),
        "tool_info": data.get("tool_info", ""),
        "guardrail": data.get("guardrail", {"blocked": False}),
        "cost_eur": data.get("cost_eur"),
    }
    for key in ("contexts", "retrieved_contexts", "context_chunks", "retrieval_mode", "provider"):
        if key in data and data[key] is not None:
            forwarded[key] = data[key]
    return forwarded


def _timed(call: Callable[[], Dict[str, Any]]) -> tuple[Dict[str, Any], float]:
    started = time.perf_counter()
    payload = call()
    return payload, round((time.perf_counter() - started) * 1000, 1)


def run_eval(base_url: str, chat_path: str, provider: str | None, dataset_path: str | Path, limit: int | None, agent: str = "http", spice_shop_root: Path | None = None, judge: bool = False, complete: Callable[[str], str] | None = None, retrieval_mode: str | None = None) -> Dict[str, Any]:
    dataset = load_dataset(dataset_path)
    if limit is not None:
        dataset = dataset[:limit]

    items: List[Dict[str, Any]] = []
    for item in dataset:
        if agent == "spice-shop":
            if spice_shop_root is None:
                raise SystemExit("spice-shop eval needs --spice-shop-root")
            answer_payload, latency_ms = _timed(lambda: call_spice_shop(spice_shop_root, item["question"]))
        else:
            answer_payload, latency_ms = _timed(
                lambda: call_agent(
                    base_url,
                    chat_path,
                    item["question"],
                    provider=provider,
                    retrieval_mode=retrieval_mode,
                )
            )
        row = score_item(item, answer_payload["answer"], answer_payload, agent=agent)
        row["latency_ms"] = latency_ms
        row["cost_eur"] = question_cost_eur(answer_payload)
        if answer_payload.get("provider"):
            row["provider"] = answer_payload["provider"]
        if answer_payload.get("retrieval_mode"):
            row["retrieval_mode"] = answer_payload["retrieval_mode"]
        elif retrieval_mode:
            row["retrieval_mode"] = retrieval_mode
        contexts = retrieved_texts(answer_payload)
        row["ragas"] = score_against_reference(
            response=row["answer"],
            reference=str(item.get("expected_answer") or ""),
            retrieved_contexts=contexts,
            retrieved_ids=[str(source) for source in answer_payload.get("sources") or [] if str(source).strip()],
            reference_ids=[str(source) for source in item.get("source_ids") or [] if str(source).strip()],
        )
        if judge:
            row["judge"] = _judge_row(item, row["answer"], contexts, complete)
        items.append(row)

    report = summarize(
        agent=agent,
        base_url=None if agent == "spice-shop" else base_url,
        provider=provider,
        items=items,
        ragas_loader_note=ragas_loader_note(),
    )
    judge_providers = {
        str(row["judge"]["provider"])
        for row in items
        if isinstance(row.get("judge"), dict) and row["judge"].get("provider")
    }
    if len(judge_providers) == 1:
        report["judge_provider"] = judge_providers.pop()
    return report


def _judge_row(item: Dict[str, Any], answer: str, contexts: List[str], complete: Callable[[str], str] | None) -> Dict[str, Any]:
    chosen = None if complete is not None else _judge_target()
    if complete is None and chosen is None:
        return {
            "skipped": "No judge API key is set. Set DEEPSEEK_API_KEY or OPENAI_API_KEY. The judge was not called."
        }
    if complete is None and chosen is not None and chosen[0] not in {"deepseek", "openai"}:
        return {"skipped": f"Judge provider {chosen[0]} is not supported. Use deepseek or openai. The judge was not called."}
    if complete is None and chosen is not None:
        _provider_name, url, key_name, model = chosen
        if not os.environ.get(key_name, "").strip():
            return {"skipped": f"{key_name} is not set. The judge was not called."}

        def complete(prompt: str, url: str = url, key_name: str = key_name, model: str = model) -> str:
            return _chat_complete(url, key_name, model, prompt)

    judged = judge_answer(
        question=str(item.get("question") or ""),
        expected=str(item.get("expected_answer") or ""),
        answer=answer,
        contexts=contexts,
        complete=complete,
    )
    if chosen is not None:
        judged["provider"] = chosen[0]
        judged["model"] = chosen[3]
    return judged


def _judge_target() -> tuple[str, str, str, str] | None:
    """Pick the judge model from JUDGE_PROVIDER, or from whichever API key is set."""
    provider = os.environ.get("JUDGE_PROVIDER", "").strip().lower()
    has_deepseek = bool(os.environ.get("DEEPSEEK_API_KEY", "").strip())
    has_openai = bool(os.environ.get("OPENAI_API_KEY", "").strip())
    if not provider:
        if has_deepseek and not has_openai:
            provider = "deepseek"
        elif has_openai:
            provider = "openai"
        else:
            return None
    model_override = os.environ.get("JUDGE_MODEL", "").strip()
    if provider == "deepseek":
        return provider, DEEPSEEK_CHAT_URL, "DEEPSEEK_API_KEY", model_override or "deepseek-chat"
    if provider == "openai":
        return provider, OPENAI_CHAT_URL, "OPENAI_API_KEY", model_override or "gpt-4o-mini"
    return provider, "", "", model_override


def _chat_complete(url: str, key_name: str, model: str, prompt: str) -> str:
    key = os.environ.get(key_name, "").strip()
    if not key:
        raise RuntimeError(f"{key_name} is not set. The judge was not called.")
    try:
        response = requests.post(
            url,
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": model,
                "temperature": 0,
                "messages": [{"role": "user", "content": prompt}],
            },
            timeout=60,
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        status = getattr(getattr(exc, "response", None), "status_code", None)
        detail = f" HTTP {status}" if status else ""
        raise RuntimeError(f"Judge call failed.{detail}") from exc
    return str(response.json()["choices"][0]["message"]["content"])


def rescore_saved(
    path: Path,
    base_url: str,
    chat_path: str,
    judge: bool,
    complete: Callable[[str], str] | None = None,
) -> Dict[str, Any]:
    """Score a saved run again. Answers stay as saved. Chunk text comes from /chat."""
    report = json.loads(path.read_text(encoding="utf-8"))
    golden = {item["id"]: item for item in load_dataset(ROOT / "offline" / "data" / "golden_qa.json")}
    label_file = json.loads((ROOT / "offline" / "data" / "judge_labels.json").read_text(encoding="utf-8"))
    labels = {row["id"]: row["human"] for row in label_file["rows"]}
    for row in report["results"]:
        item = golden[row["id"]]
        payload = call_agent(base_url, chat_path, row["question"])
        contexts = retrieved_texts(payload)
        row["ragas"] = score_against_reference(
            response=row["answer"],
            reference=str(item.get("expected_answer") or ""),
            retrieved_contexts=contexts,
            retrieved_ids=[str(source) for source in row.get("sources") or []],
            reference_ids=[str(source) for source in item.get("source_ids") or []],
        )
        if judge:
            row["judge"] = _judge_row(item, row["answer"], contexts, complete)
        if row["id"] in labels:
            row["human"] = labels[row["id"]]
    report["agreement"] = judge_agreement(report["results"])
    for field, name in (
        ("faithfulness", "average_ragas_faithfulness"),
        ("context_precision", "average_ragas_context_precision"),
        ("context_recall", "average_ragas_context_recall"),
    ):
        values = [
            float(row["ragas"][field])
            for row in report["results"]
            if isinstance((row.get("ragas") or {}).get(field), (int, float))
        ]
        if values:
            report[name] = round(sum(values) / len(values), 4)
    return report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run evaluation against the retail agent API.")
    parser.add_argument("--base-url", default="http://localhost:8000", help="Base URL for the agent API")
    parser.add_argument("--chat-path", default="/chat", help="Chat endpoint path")
    parser.add_argument("--provider", default=None, help="Provider name to pass through to the agent")
    parser.add_argument("--retrieval-mode", default=None, help="Retrieval mode to pass through to the agent")
    parser.add_argument("--agent", choices=["http", "spice-shop", "both"], default="http", help="http calls a retail /chat API; spice-shop calls eval_api.answer; both scores the two agents")
    parser.add_argument("--spice-shop-root", default=None, help="Path to spice-shop-invoice-agent. Defaults to the sibling directory.")
    parser.add_argument("--dataset", default=None, help="Path to the JSON dataset")
    parser.add_argument("--limit", type=int, default=None, help="Optional limit for number of eval rows")
    parser.add_argument("--output", default="results.json", help="Path to write JSON results")
    parser.add_argument("--results-file", default=None, help="Rescore this saved JSON. Keeps the answers and reads chunk text from /chat.")
    parser.add_argument("--judge", action="store_true", help="Score the rubric with an LLM. Does not change passed.")
    parser.add_argument("--html", default=None, help="Also write a static HTML report to this path")
    parser.add_argument("--min-pass-rate", type=float, default=None, help="Exit with an error when the pass rate is below this value")
    return parser.parse_args()


def run_both(base_url: str, chat_path: str, provider: str | None, limit: int | None, spice_shop_root: Path, judge: bool = False, complete: Callable[[str], str] | None = None, retrieval_mode: str | None = None) -> Dict[str, Any]:
    """Score the spice-shop golden file and the retail golden file in one report."""
    shared = {
        "base_url": base_url,
        "chat_path": chat_path,
        "provider": provider,
        "limit": limit,
        "spice_shop_root": spice_shop_root,
        "judge": judge,
        "complete": complete,
        "retrieval_mode": retrieval_mode,
    }
    spice = run_eval(
        **shared,
        dataset_path=ROOT / "offline" / "data" / "spice_shop_golden_qa.json",
        agent="spice-shop",
    )
    retail = run_eval(
        **shared,
        dataset_path=ROOT / "offline" / "data" / "golden_qa.json",
        agent="http",
    )
    return {"agents": [spice, retail]}


def _summary_line(results: Dict[str, Any], output_path: Path, html: str | None) -> Dict[str, Any]:
    return {
        "agent": results["agent"],
        "count": results["count"],
        "passed": results["passed"],
        "pass_rate": results["pass_rate"],
        "average_facts_coverage": results["average_facts_coverage"],
        "average_latency_ms": results.get("average_latency_ms"),
        "provider": results.get("provider"),
        "retrieval_mode": results.get("retrieval_mode"),
        "average_cost_eur": results.get("average_cost_eur"),
        "average_ragas_similarity": results.get("average_ragas_similarity"),
        "average_ragas_bleu": results.get("average_ragas_bleu"),
        "average_judge_score": results.get("average_judge_score"),
        "judge_provider": results.get("judge_provider"),
        "output": str(output_path),
        "html": html,
    }


def main() -> None:
    load_dotenv(ROOT / ".env")
    args = parse_args()
    if args.agent == "both" and args.dataset is not None:
        raise SystemExit("--agent both uses the two golden files. Do not pass --dataset.")
    if args.dataset is None and args.agent != "both":
        args.dataset = (
            "offline/data/spice_shop_golden_qa.json"
            if args.agent == "spice-shop"
            else "offline/data/golden_qa.json"
        )
    spice_root = Path(args.spice_shop_root) if args.spice_shop_root else ROOT.parent / "spice-shop-invoice-agent"
    if args.results_file:
        results = rescore_saved(
            Path(args.results_file),
            base_url=args.base_url,
            chat_path=args.chat_path,
            judge=args.judge,
        )
        output_path = Path(args.output)
        output_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
        print(json.dumps({
            "agreement": results.get("agreement"),
            "average_ragas_faithfulness": results.get("average_ragas_faithfulness"),
            "average_ragas_context_precision": results.get("average_ragas_context_precision"),
            "average_ragas_context_recall": results.get("average_ragas_context_recall"),
            "output": str(output_path),
        }, indent=2))
        return
    if args.agent == "both":
        results = run_both(
            base_url=args.base_url,
            chat_path=args.chat_path,
            provider=args.provider,
            limit=args.limit,
            spice_shop_root=spice_root,
            judge=args.judge,
            retrieval_mode=args.retrieval_mode,
        )
    else:
        results = run_eval(
            base_url=args.base_url,
            chat_path=args.chat_path,
            provider=args.provider,
            dataset_path=Path(args.dataset),
            limit=args.limit,
            agent=args.agent,
            spice_shop_root=spice_root,
            judge=args.judge,
            retrieval_mode=args.retrieval_mode,
        )

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        json.dump(results, handle, ensure_ascii=False, indent=2)
    if args.html:
        write_report(results, args.html)

    reports = results["agents"] if "agents" in results else [results]
    lines = [_summary_line(report, output_path, args.html) for report in reports]
    print(json.dumps(lines if len(lines) > 1 else lines[0], ensure_ascii=False, indent=2))
    for report in reports:
        require_pass_rate(report["pass_rate"], args.min_pass_rate)


if __name__ == "__main__":
    main()
