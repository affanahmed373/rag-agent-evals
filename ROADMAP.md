# Roadmap

Planned improvements. Each item lists the skill it proves and what "done" means.
Add the skill to the CV only after the item is pushed.

## Frontend showcase and hosting
- Frontend: none. No Gradio, Streamlit, Next.js, or Grafana in this repo. The shops already have Gradio. The governance gateway already has the public Next.js console.
- Hosting: GitHub Pages for the static HTML report of each offline run, plus the README results table and CI badge. Pages has no server and no API keys.
- Online traces: Langfuse Cloud, fed by the retail agent and the gateway. Not a second site deployed from this repo.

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
- [ ] Publish the HTML report of each main-branch spice-shop run to GitHub Pages. The workflow writes `docs/index.html` and deploys it on a push to `main`. The page has scores and golden questions and no API key. The first publish has not completed.

## 5. MLflow tracking (priority: medium)
Proves: MLflow experiment tracking.
- [ ] Log each eval run (provider, model, retrieval mode, prompt version) as an MLflow run with metrics and the JSON report as an artefact.
- [ ] Screenshot of the comparison view in the README.

## 6. One harness for both shop agents (priority: high)
Proves: a reusable eval harness, not a one-off script.
- [ ] Take over `backend/eval/` from `multi-cloud-retail-agent` so there is one golden set and one judge.
- [ ] Agent adapters: the clothing agent over HTTP (`/chat`) and `spice-shop-invoice-agent` over its Python API.
- [ ] Spice shop golden set from the synthetic demo bills, with exact expected prices and totals.
- [ ] README results table with one row per agent.
Done when: one command scores both agents and CI runs both.

## 7. Dataset growth (priority: medium)
- [ ] Add Urdu and German questions, multi-turn questions and adversarial questions.
- [ ] Version the dataset (`golden_qa_v2.json`) and note changes in the README.
