from __future__ import annotations

import html
from pathlib import Path
from typing import Any

from rag_agent_evals.agreement import judge_agreement
from rag_agent_evals.schemas import JUDGE_METRICS


def write_report(report: dict[str, Any], path: str | Path) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(render_report(report), encoding="utf-8")


def render_report(report: dict[str, Any]) -> str:
    if "agents" in report:
        return _render_suite(report)
    return _render_one(report)


def _render_suite(report: dict[str, Any]) -> str:
    agents = list(report["agents"])
    header = "\n".join(
        _cells([
            item.get("agent"),
            item.get("count"),
            f"{item.get('passed')} of {item.get('count')}",
            item.get("pass_rate"),
            item.get("average_facts_coverage"),
            "not returned" if item.get("average_cost_eur") is None else item.get("average_cost_eur"),
        ])
        for item in agents
    )
    sections = "\n".join(_render_one(item, in_suite=True) for item in agents)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Both shop agents</title>
  <style>
    body {{ font-family: Georgia, serif; max-width: 52rem; margin: 2rem auto; padding: 0 1rem; background: #fff; color: #1a1a1a; line-height: 1.45; }}
    table {{ border-collapse: collapse; width: 100%; margin: 0.5rem 0 1.5rem; }}
    th, td {{ text-align: left; padding: 0.4rem 0.6rem; border-bottom: 1px solid #ccc; vertical-align: top; }}
    th {{ font-weight: 600; }}
    .bar {{ background: #e6e6e6; height: 0.55rem; width: 6rem; }}
    .bar > span {{ display: block; background: #1a1a1a; height: 0.55rem; }}
    code {{ font-family: Consolas, monospace; font-size: 0.92em; }}
  </style>
</head>
<body>
  <h1>Both shop agents</h1>
  <p>One offline run. Pass or fail comes from the expected answer or fact coverage. The judge score does not change it.</p>
  <table>
    <thead>
      <tr><th>Agent</th><th>Questions</th><th>Passed</th><th>Pass rate</th><th>Fact coverage</th><th>Cost (EUR)</th></tr>
    </thead>
    <tbody>
      {header}
    </tbody>
  </table>
  {sections}
</body>
</html>
"""


def _render_one(report: dict[str, Any], *, in_suite: bool = False) -> str:
    rows = list(report.get("results") or [])
    agreement = judge_agreement(rows)
    agent = _text(report.get("agent") or "eval")
    judge_model = _judge_model(rows)
    passed = report.get("passed")
    count = report.get("count", len(rows))
    average_judge = report.get("average_judge_score")
    cost = report.get("average_cost_eur")
    cost_text = "not returned" if cost is None else str(cost)
    judge_text = "not scored" if average_judge is None else str(average_judge)
    title = f"{agent} eval"
    h_agent = "h2" if in_suite else "h1"
    h_section = "h3" if in_suite else "h2"
    summary_rows = "\n".join(
        [
            _cells(["Questions", count]),
            _cells(["Passed", f"{passed} of {count}" if passed is not None else ""]),
            _cells(["Fact coverage", report.get("average_facts_coverage")]),
            _cells(["RAGAS similarity", report.get("average_ragas_similarity")]),
            _cells(["RAGAS BLEU", report.get("average_ragas_bleu")]),
            _cells(["Judge average", judge_text]),
            _cells(["Judge model", judge_model or "not called"]),
            _cells(["Provider", report.get("provider") or "not returned"]),
            _cells(["Retrieval", report.get("retrieval_mode") or "not returned"]),
            _cells(["Mean latency (ms)", report.get("average_latency_ms")]),
            _cells(["Cost (EUR)", cost_text]),
        ]
    )
    question_blocks = "\n".join(_question_block(row) for row in rows)
    dimension_rows = "\n".join(_dimension_row(name, rows) for name in JUDGE_METRICS)
    gaps = "\n".join(f"<li>{html.escape(item)}</li>" for item in _gaps(report, agreement, in_suite=in_suite))
    agreement_block = _agreement_block(agreement, heading=h_section)
    body = f"""
  <{h_agent}>{html.escape(title)}</{h_agent}>
  <p>Local offline report. Pass or fail comes from the expected answer or fact coverage. The judge score does not change it. Source: the results file for <code>{html.escape(agent)}</code>.</p>
  <table>
    <tbody>
      {summary_rows}
    </tbody>
  </table>
  <p>{html.escape(_latency_note(report, rows))}</p>
  <{h_section}>Judge score by dimension</{h_section}>
  <p>Each score is 1, 3, or 5. The bar length is that score out of 5.</p>
  <table>
    <thead>
      <tr><th>Dimension</th><th>Mean</th><th></th></tr>
    </thead>
    <tbody>
      {dimension_rows}
    </tbody>
  </table>
  <{h_section}>Each question</{h_section}>
  {question_blocks}
  {agreement_block}
  <{h_section}>What this report cannot tell you</{h_section}>
  <ul>
    {gaps}
  </ul>
"""
    if in_suite:
        return body
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(title)}</title>
  <style>
    body {{ font-family: Georgia, serif; max-width: 52rem; margin: 2rem auto; padding: 0 1rem; background: #fff; color: #1a1a1a; line-height: 1.45; }}
    table {{ border-collapse: collapse; width: 100%; margin: 0.5rem 0 1.5rem; }}
    th, td {{ text-align: left; padding: 0.4rem 0.6rem; border-bottom: 1px solid #ccc; vertical-align: top; }}
    th {{ font-weight: 600; }}
    .bar {{ background: #e6e6e6; height: 0.55rem; width: 6rem; }}
    .bar > span {{ display: block; background: #1a1a1a; height: 0.55rem; }}
    code {{ font-family: Consolas, monospace; font-size: 0.92em; }}
  </style>
</head>
<body>
{body}
</body>
</html>
"""


def _agreement_block(agreement: dict[str, Any], heading: str = "h2") -> str:
    if not agreement.get("measured"):
        reason = html.escape(str(agreement.get("reason") or "Judge agreement is not measured."))
        return f"<{heading}>Judge agreement</{heading}><p>{reason}</p>"
    lines = [
        _cells(["Exact score match", agreement.get("exact_rate")]),
        _cells(["Rows matching on every dimension", agreement.get("full_row_rate")]),
        _cells(["Hand-labelled answers", agreement.get("labelled")]),
    ]
    for name, stats in (agreement.get("by_dimension") or {}).items():
        lines.append(_cells([name, f"exact {stats['exact_rate']}, mean abs diff {stats['mean_abs_diff']}"]))
    body = "\n".join(lines)
    return f"<{heading}>Judge agreement</{heading}><table><tbody>{body}</tbody></table>"


def _gaps(report: dict[str, Any], agreement: dict[str, Any], *, in_suite: bool = False) -> list[str]:
    rows = list(report.get("results") or [])
    gaps: list[str] = []
    if not agreement.get("measured"):
        gaps.append(str(agreement.get("reason")))
    context_counts = [
        int((row.get("ragas") or {}).get("retrieved_context_count") or 0)
        for row in rows
    ]
    if rows and sum(context_counts) == 0:
        gaps.append(
            "Groundedness and the RAGAS context metrics have no retrieved chunk text. "
            "Faithfulness, context precision, and context recall stay skipped."
        )
    elif rows and any(
        any(
            skipped.get("metric") in {"faithfulness", "context_precision", "context_recall"}
            for skipped in (row.get("ragas") or {}).get("skipped") or []
            if isinstance(skipped, dict)
        )
        for row in rows
    ):
        gaps.append(
            "Chunk text is on the response. Faithfulness, context precision, and context recall still need an LLM judge, and this offline run does not call one."
        )
    if report.get("average_cost_eur") is None:
        gaps.append("Cost in euros is empty. The response had no cost_eur field, and a dollar amount is not converted.")
    if report.get("agent") == "http" and not report.get("provider"):
        gaps.append("The chat response did not name a provider, so there is no provider row.")
    if report.get("agent") == "http" and not report.get("retrieval_mode"):
        gaps.append("Retrieval mode was not on the chat response, so there is no retrieval row.")
    if report.get("agent") != "http" and not in_suite:
        gaps.append("The retail clothing agent is not in this file. Its /chat run, provider rows, and retrieval mode are still missing.")
    gaps.append("Langfuse keys are not used by this report. Live traces are not shown here.")
    return gaps


def _question_block(row: dict[str, Any]) -> str:
    scores = (row.get("judge") or {}).get("scores") or {}
    question = html.escape(str(row.get("question") or row.get("id") or ""))
    passed = "yes" if row.get("passed") else "no"
    latency = row.get("latency_ms") if row.get("latency_ms") is not None else ""
    score_rows = "\n".join(
        _cells([name, scores.get(name, "not scored")])
        for name in JUDGE_METRICS
    )
    return (
        f"<h3>{question}</h3>"
        f"<p>Passed: {passed}. Latency: {html.escape(str(latency))} ms.</p>"
        f"<table><tbody>{score_rows}</tbody></table>"
    )


def _dimension_row(name: str, rows: list[dict[str, Any]]) -> str:
    values = [
        int(scores[name])
        for row in rows
        if isinstance((scores := (row.get("judge") or {}).get("scores")), dict) and name in scores
    ]
    if not values:
        return _cells([name, "not scored", ""])
    mean = round(sum(values) / len(values), 2)
    width = max(0, min(100, round(mean / 5 * 100)))
    bar = f'<div class="bar"><span style="width:{width}%"></span></div>'
    return (
        "<tr>"
        f"<td>{html.escape(name)}</td>"
        f"<td>{mean}</td>"
        f"<td>{bar}</td>"
        "</tr>"
    )


def _latency_note(report: dict[str, Any], rows: list[dict[str, Any]]) -> str:
    latencies = [
        row["latency_ms"]
        for row in rows
        if isinstance(row.get("latency_ms"), (int, float)) and not isinstance(row.get("latency_ms"), bool)
    ]
    if len(latencies) < 2:
        return "Latency is the client round trip in milliseconds."
    later = ", ".join(str(value) for value in latencies[1:])
    return (
        f"Mean latency is {report.get('average_latency_ms')} ms. "
        f"The first question is {latencies[0]} ms. Later questions are {later} ms."
    )


def _judge_model(rows: list[dict[str, Any]]) -> str:
    models = {
        str(judge["model"])
        for row in rows
        if isinstance((judge := row.get("judge")), dict) and judge.get("model")
    }
    if len(models) == 1:
        return models.pop()
    return ""


def _cells(values: list[Any]) -> str:
    return "<tr>" + "".join(f"<td>{html.escape(str(value))}</td>" for value in values) + "</tr>"


def _text(value: Any) -> str:
    return str(value)
