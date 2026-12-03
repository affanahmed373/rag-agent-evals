#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any, Callable, Dict, List

import requests

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from rag_agent_evals.dataset import load_dataset
from rag_agent_evals.offline.ragas_eval import ragas_loader_note, retrieved_texts, score_against_reference
from rag_agent_evals.scoring import question_cost_eur, score_item, summarize


def call_spice_shop(root: Path, query: str) -> Dict[str, Any]:
    root_str = str(root)
    if root_str not in sys.path:
        sys.path.insert(0, root_str)
    from eval_api import answer

    return {"answer": answer(query), "sources": [], "tool_info": "invoice_lines", "guardrail": {"blocked": False}}


def call_agent(base_url: str, chat_path: str, query: str, provider: str | None = None) -> Dict[str, Any]:
    url = base_url.rstrip("/") + (chat_path if chat_path.startswith("/") else f"/{chat_path}")
    payload: Dict[str, Any] = {"query": query}
    if provider:
        payload["provider"] = provider

    response = requests.post(url, json=payload, timeout=120)
    response.raise_for_status()
    data = response.json()
    return {
        "answer": data.get("answer", ""),
        "sources": data.get("sources", []),
        "tool_info": data.get("tool_info", ""),
        "guardrail": data.get("guardrail", {"blocked": False}),
        "cost_eur": data.get("cost_eur"),
    }


def _timed(call: Callable[[], Dict[str, Any]]) -> tuple[Dict[str, Any], float]:
    started = time.perf_counter()
    payload = call()
    return payload, round((time.perf_counter() - started) * 1000, 1)


def run_eval(base_url: str, chat_path: str, provider: str | None, dataset_path: str | Path, limit: int | None, agent: str = "http", spice_shop_root: Path | None = None) -> Dict[str, Any]:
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
                lambda: call_agent(base_url, chat_path, item["question"], provider=provider)
            )
        row = score_item(item, answer_payload["answer"], answer_payload, agent=agent)
        row["latency_ms"] = latency_ms
        row["cost_eur"] = question_cost_eur(answer_payload)
        row["ragas"] = score_against_reference(
            response=row["answer"],
            reference=str(item.get("expected_answer") or ""),
            retrieved_contexts=retrieved_texts(answer_payload),
        )
        items.append(row)

    return summarize(
        agent=agent,
        base_url=None if agent == "spice-shop" else base_url,
        provider=provider,
        items=items,
        ragas_loader_note=ragas_loader_note(),
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run evaluation against the retail agent API.")
    parser.add_argument("--base-url", default="http://localhost:8000", help="Base URL for the agent API")
    parser.add_argument("--chat-path", default="/chat", help="Chat endpoint path")
    parser.add_argument("--provider", default=None, help="Provider name to pass through to the agent")
    parser.add_argument("--agent", choices=["http", "spice-shop"], default="http", help="http calls a retail /chat API; spice-shop calls eval_api.answer")
    parser.add_argument("--spice-shop-root", default=None, help="Path to spice-shop-invoice-agent. Defaults to the sibling directory.")
    parser.add_argument("--dataset", default=None, help="Path to the JSON dataset")
    parser.add_argument("--limit", type=int, default=None, help="Optional limit for number of eval rows")
    parser.add_argument("--output", default="results.json", help="Path to write JSON results")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.dataset is None:
        args.dataset = (
            "offline/data/spice_shop_golden_qa.json"
            if args.agent == "spice-shop"
            else "offline/data/golden_qa.json"
        )
    spice_root = Path(args.spice_shop_root) if args.spice_shop_root else ROOT.parent / "spice-shop-invoice-agent"
    results = run_eval(
        base_url=args.base_url,
        chat_path=args.chat_path,
        provider=args.provider,
        dataset_path=Path(args.dataset),
        limit=args.limit,
        agent=args.agent,
        spice_shop_root=spice_root,
    )

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        json.dump(results, handle, ensure_ascii=False, indent=2)

    print(json.dumps({
        "agent": results["agent"],
        "count": results["count"],
        "passed": results["passed"],
        "pass_rate": results["pass_rate"],
        "average_facts_coverage": results["average_facts_coverage"],
        "average_latency_ms": results.get("average_latency_ms"),
        "average_cost_eur": results.get("average_cost_eur"),
        "average_ragas_similarity": results.get("average_ragas_similarity"),
        "average_ragas_bleu": results.get("average_ragas_bleu"),
        "output": str(output_path),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
