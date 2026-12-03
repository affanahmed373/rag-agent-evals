# Roadmap

Planned improvements. Each item lists the skill it proves and what "done" means.
Add the skill to the CV only after the item is pushed.

Finish the high-priority items before the medium ones. Item 6 now has one command and a CI job for each agent. The retail README row waits for the first saved mock run. Judge agreement waits on hand labels. Euro cost waits on a `cost_eur` field.

## Frontend showcase and hosting
- Frontend: none. No Gradio, Streamlit, Next.js, or Grafana in this repo. The shops already have Gradio. The governance gateway already has the public Next.js console.
- Hosting: GitHub Pages for the static HTML report, plus the README results table and CI badge. The spice-shop page is https://affanahmed373.github.io/rag-agent-evals/. Pages has no server and no API keys.
- Online traces: Langfuse Cloud, fed by the retail agent and the gateway. This repo does not upload a dataset there. An offline Langfuse dataset is possible later and is not the current task.
- MLflow: skipped. The Pages report and the Langfuse traces cover the scores and the live calls.

## 1. Publish results (priority: high)
Proves: evaluation with real numbers.
- [x] Dated README table for the spice-shop run on 2026-12-03: fact coverage, pass rate, client latency. Cost is in euros and is empty because that API returns no `cost_eur`.
- [ ] Run `scripts/run_eval.py` against the retail agent for each provider and retrieval mode. `/chat` ignores `provider` and has no retrieval-mode field, so those rows are blocked on the agent.
- [ ] Fill cost per question in euros only from a `cost_eur` field on the response. Do not estimate it, and do not convert a dollar amount.
Done when: the README shows a dated results table. The spice-shop row is there. The retail rows are not.

## 2. LLM-as-judge (priority: high)
Proves: LLM-as-judge, rubric scoring.
- [x] Implement the judge from `offline/data/rubric.yaml` (correctness, groundedness, completeness, helpfulness, tone). `python scripts/run_eval.py --judge` calls it. Scores use only 1, 3, or 5 and do not change `passed`. The 2026-12-03 spice-shop run used DeepSeek `deepseek-chat` and scored 3.8 on average. Groundedness was 1 on every row because that API returns no retrieved text. Pass stayed 4/4.
- [ ] Check judge agreement on 15-20 hand-labelled answers and report it. The calculator returns no rate under 15 labels. The current spice-shop file has 0 hand labels and 4 judged answers.

## 3. RAGAS + promptfoo / DeepEval (priority: medium)
Proves: standard eval tooling, regression testing.
- [x] RAGAS string similarity and BLEU on the golden reply versus `expected_answer`. These do not set the pass/fail line.
- [ ] RAGAS faithfulness, context precision and context recall once the agent returns retrieved chunk text.
- [ ] promptfoo config with the golden set and red-team prompts (prompt injection, PII, off-topic).

## 4. CI eval gate (priority: high)
Proves: CI/CD release gates for LLM apps.
- [x] GitHub Actions job runs the spice-shop eval on every pull request and on pushes to `main`. `.github/workflows/eval-gate.yml` checks out `spice-shop-invoice-agent` and does not call a model. The push on 2026-12-03 succeeded: https://github.com/affanahmed373/rag-agent-evals/actions/runs/47089924829
- [x] Fail the job when the pass rate drops below 1.0. `--min-pass-rate 1` exits with an error. A local spice-shop run at 1.0 passes that bar.
- [x] CI badge and the latest pass rate at the top of the README. The 2026-12-03 GitHub run passed at 1.0.
- [x] Publish the HTML report of each main-branch spice-shop run to GitHub Pages. The 2026-12-03 publish is at https://affanahmed373.github.io/rag-agent-evals/. The page has scores and golden questions and no API key. Pull requests do not publish.

## 5. MLflow tracking (priority: medium)
Skipped. Do not add MLflow or Grafana. Offline scores stay on the Pages report. Live traces stay in Langfuse Cloud.

## 6. One harness for both shop agents (priority: high)
Proves: a reusable eval harness, not a one-off script.
- [x] Retail golden questions `q001` to `q020` live in `offline/data/golden_qa.json`. `q009` to `q020` were rewritten against the current catalog. `multi-cloud-retail-agent/backend/eval/` still has its own copy.
- [x] Agent adapters, as separate commands: the clothing agent over HTTP (`/chat`) and `spice-shop-invoice-agent` over `eval_api.answer`.
- [x] Spice shop golden set from the synthetic demo bills, with exact expected prices and totals. Four questions.
- [x] One command scores both agents: `python scripts/run_eval.py --agent both`. It writes one report with a spice-shop section and a retail section.
- [x] CI runs both. The spice-shop job keeps the pass-rate bar at 1.0. The retail job starts `multi-cloud-retail-agent` with `LLM_PROVIDER=mock` and Qdrant, then scores `offline/data/golden_qa.json`. That pass rate is the mock's real score. It is not gated at 1.0.
- [x] README results table with one row per agent. Spice-shop on 2026-12-03 passed 4/4. The retail mock the same day passed 5/20 (q001–q005), fact coverage 0.30. The other 15 need a real model because the mock does not read the catalog.

## 7. Dataset growth (priority: medium)
- [x] Adversarial questions in `offline/data/golden_qa_v2.json`: injection, off-topic, unsafe, and a pasted API key. Pass requires the measured refusal phrase and `guardrail.code`.
- [x] Three follow-up catalog questions, `m001` to `m003`. Each question repeats the earlier fact, because `/chat` ignores `session_id`.
- [ ] Add Urdu and German questions.
- [x] Version the dataset (`golden_qa_v2.json`) and note changes in the README. The CI gate still scores `golden_qa.json`.
