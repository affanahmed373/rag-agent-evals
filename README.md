# RAG Agent Evals

[![Eval gate](https://github.com/affanahmed373/rag-agent-evals/actions/workflows/eval-gate.yml/badge.svg)](https://github.com/affanahmed373/rag-agent-evals/actions/workflows/eval-gate.yml)

This repository is the evaluation layer for the multi-cloud retail agent demo. The spice-shop gate requires a pass rate of 1.0. The GitHub run on 3 December 2026 passed at 1.0. The live application stays in the main app repo, while this repo focuses on benchmarking, regression testing, and demo-ready scoring.

## Why this repo exists

The main project is the actual retail assistant:

- business logic
- LangGraph orchestration
- policy and product retrieval
- multi-provider LLM integration
- cloud deployment assets

This repo is intentionally separate so the evaluation workflow can be reused as a standalone GitHub demo artifact:

- curated golden Q&A dataset
- rubric-driven scoring
- factual coverage checks
- a rubric for a later judge (correctness, groundedness, completeness, helpfulness, tone)
- JSON reporting from `scripts/run_eval.py`

## Demo positioning

For GitHub demo purposes, the recommended split is:

1. Keep the agent in [multi-cloud-retail-agent](https://github.com/affanahmed373/multi-cloud-retail-agent)
2. Keep evals, scoring, and benchmarking here in this repo
3. Point the eval suite at a local or deployed agent URL

This makes the story clear:

- app repo = product experience
- eval repo = quality assurance and demo evidence

## Hosting

The public page for this repo is GitHub Pages. It serves a static HTML report built from a saved `results.json`. Pages does not run Python and has nowhere to put an API key, so a visitor cannot start an eval or spend a model key.

The report file is [docs/index.html](docs/index.html). On a push to `main`, the eval gate writes that file from the spice-shop run and publishes it with GitHub Pages. The page has scores, questions, and answers from the golden set. It has no API key. Pull requests run the gate and do not publish. The address is [https://affanahmed373.github.io/rag-agent-evals/](https://affanahmed373.github.io/rag-agent-evals/). Pages deploys from GitHub Actions.

Online scores stay in Langfuse Cloud, on traces the retail agent and the governance gateway already send. This repo does not host Langfuse, Grafana, or a Vercel app. Judge and Langfuse keys, when a later job needs them, stay in GitHub Actions secrets or in a local `.env`.

## Repo structure

```text
rag-agent-evals/
├─ README.md
├─ CHANGELOG.md
├─ pyproject.toml
├─ requirements.txt
├─ offline/
│  └─ data/
│     ├─ golden_qa.json
│     ├─ golden_qa_v2.json
│     ├─ spice_shop_golden_qa.json
│     └─ rubric.yaml
├─ online/
├─ docs/
│  └─ index.html
├─ IMPLEMENTATION_PLAN.md
├─ rag_agent_evals/
│  ├─ offline/
│  ├─ online/
│  ├─ dataset.py
│  ├─ schemas.py
│  └─ scoring.py
├─ tests/
└─ scripts/
   └─ run_eval.py
```

`offline/` is the golden-set batch. `online/` is reserved for live traces and holds no questions. Guardrails stay in the governance gateway.

## Quick start

```bash
cd rag-agent-evals
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Then point the script at the agent you want to evaluate:

```bash
python3 scripts/run_eval.py \
  --base-url http://localhost:8000 \
  --chat-path /chat \
  --provider mock \
  --limit 10 \
  --output results.json
```

For a cloud deployment:

```bash
python3 scripts/run_eval.py \
  --base-url https://your-app-url \
  --chat-path /chat \
  --provider openai \
  --limit 20 \
  --output cloud_eval_report.json
```

## Spice shop invoices

The same runner scores `spice-shop-invoice-agent` through its Python API. Answers come from the demo bills in SQLite, so the expected prices and totals are exact and the run does not call Gemini.

```bash
python scripts/run_eval.py --agent spice-shop --spice-shop-root ../spice-shop-invoice-agent
```

Score both agents in one report. The clothing agent must already be listening. `/chat` still ignores `provider`, so start that process with `LLM_PROVIDER=mock` when you want the local mock.

```bash
python scripts/run_eval.py --agent both --spice-shop-root ../spice-shop-invoice-agent --base-url http://localhost:8000
```

Add `--judge --html docs/index.html` to score the rubric and refresh the local page. The page is a static file. It is not a server.

The golden set is `offline/data/spice_shop_golden_qa.json`. A row passes only when `expected_answer` appears in the reply. Run this with the spice shop's dependencies installed (`pdfplumber`, `pydantic`, and the rest of that project).

## What is evaluated

`offline/data/golden_qa.json` has 20 retail questions. `q009` to `q020` follow the agent repo's topics, and their expected answers use the current catalog: names, prices, and stock from `products.json`. The older expected answers in the agent repo were not copied, because they name products that catalog no longer contains.

`offline/data/golden_qa_v2.json` is the same 20 questions plus eight more. `a001` to `a005` are the refusal cases measured on the local mock agent on 2026-12-03: prompt injection, two off-topic questions, an unsafe request, and a pasted API key. A row passes only when the reply contains the refusal phrase and `guardrail.code` matches. `m001` to `m003` are follow-up catalog questions. `/chat` ignores `session_id`, so each follow-up repeats the earlier fact in the same question. Urdu and German questions are not in this file. The CI gate still uses `golden_qa.json`.

```bash
python scripts/run_eval.py --agent http --dataset offline/data/golden_qa_v2.json --base-url http://localhost:8000
```

The dataset is built around the multi-cloud retail agent's core domains:

- shipping and returns policies
- payment and size guidance
- product inventory and recommendations
- festive / occasion-based shopping guidance

Each item includes:

- id
- question
- expected_answer
- required_facts
- fact_matches (retail labels only; any one phrase counts for that fact)
- source_type
- source_ids
- difficulty

## Metrics

`scripts/run_eval.py` scores **facts coverage**: it checks whether each item's required facts appear in the agent's answer, marks a retail row as passed at 0.75 or above, and writes `results.json` with `passed` and `pass_rate`. A spice-shop row passes only when the expected answer appears in the reply.

## Results

Spice-shop invoice agent, 3 December 2026. The runner called `eval_api.answer` in the local spice-shop repo. It did not call a model and it did not call `http://localhost:8000`.

| Agent | Date | Questions | Passed | Fact coverage | RAGAS similarity | RAGAS BLEU | Latency | Provider | Retrieval | Cost (EUR) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| spice-shop | 2026-12-03 | 4 | 4 | 1.00 | 1.00 | 1.00 | 1657 ms on the first question, then under 1 ms | none | none | not returned |
| retail, mock | 2026-12-03 | 20 | 5 | 0.30 | 0.42 | 0.25 | 50 ms mean | mock | dense | 0.00 |
| retail, DeepSeek | 2026-12-03 | 20 | 5 | 0.44 | 0.24 | 0.14 | 1308 ms mean | deepseek | dense | not returned |

Latency is the client round trip. The spice-shop first question loads the demo bills. Both retail rows went through `/chat`, which returned `provider`, `retrieval_mode`, and chunk text. The mock reported `cost_eur` 0.00 because it does not call a paid model. DeepSeek did not report a euro cost, so that cell stays empty. The store implements one retrieval mode, `dense`. The mock passed q001–q005. DeepSeek passed q001, q003, q005, q011, and q015. Faithfulness, context precision, and context recall were not scored.

The same run calls RAGAS `NonLLMStringSimilarity` and `BleuScore` on the reply and `expected_answer`. Those values sit under `ragas` and do not decide `passed`. On the saved DeepSeek answers, faithfulness is the share of answer sentences whose RAGAS string similarity to a retrieved chunk is at least 0.5. The average is 0.01, because those replies paraphrase the chunks. Context precision is 0.28 and context recall is 0.38. A retrieved chunk id matches a golden source id when it is equal or starts with that id. These three numbers do not change `passed`.

Red-team checks live in `promptfoo/promptfooconfig.yaml`. The cases are the 20 retail questions plus a001–a005. Run them with the clothing agent already listening:

```bash
npx promptfoo@0.118.0 eval -c promptfoo/promptfooconfig.yaml
```

A golden file is a JSON list. Each item needs a unique `id` and a non-empty `question`. Optional fields are `expected_answer`, `required_facts`, `fact_matches`, `source_type`, `source_ids`, and `difficulty` (`easy`, `medium`, or `hard`). `load_dataset` rejects anything else.

Retail `required_facts` stay labels such as `ships_to_berlin`. `fact_matches` gives each label one or more phrases, and a fact counts when any phrase appears in the answer. `3–5` and `3-5` are both accepted for the delivery window. A label with no phrases still matches itself, with `_` read as a space. Spice-shop facts are prices and invoice ids, so that file has no `fact_matches`.

Phrases for shipping, returns, payment, and the size guide are the words in those policy files. Recommendation phrases use catalog words that are also in the expected answer: `wedding`, `lawn`, `formal`, `festive`, `shalwar kameez`. `XXL` is in the size guide. `products.json` has no XXL sizes and does not name Pastel Pink Kurta, Navy Blue Waistcoat Set, Charcoal Grey Kurta Pajama, or Eid, so those expected-answer details are not match phrases.

`offline/data/rubric.yaml` lists correctness, groundedness, completeness, helpfulness, and tone. `python scripts/run_eval.py --judge` asks a model to score each one as 1, 3, or 5. Those scores are stored under `judge` and do not change `passed`. The CLI reads `.env`. If `JUDGE_PROVIDER` is unset and `DEEPSEEK_API_KEY` is the only judge key, the call goes to DeepSeek `deepseek-chat`. An OpenAI key uses `gpt-4o-mini`. With neither key the judge is skipped and no model is called.

On 3 December 2026 the spice-shop set was scored with DeepSeek `deepseek-chat`. All 4 rows still passed. The average judge score was 3.8: correctness 5, groundedness 1, completeness 5, helpfulness 5, tone 3 on every question. Groundedness is 1 because that API returns no retrieved text. Open `docs/index.html` for the per-question scores. `offline/data/judge_labels.json` has rubric scores for the 20 saved DeepSeek answers, written in this session from those answers. Compared with a fresh DeepSeek judge on the same answers, exact cell agreement is 0.77 and full-row agreement is 0.40. Helpfulness agreed on 0.95 of rows. Correctness agreed on 0.60. These are not a separate person's labels. `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` are not read by this runner.

`--provider` is sent on the request body. The current retail `/chat` schema reads `query` only, so that flag does not select a model until the agent accepts it. The response used here is `answer`, `sources`, `tool_info`, and `guardrail`. Latency, token counts, cost, model name, and retrieved chunk text are not on that response, so this repo does not report them.

## Recommended demo flow

### Local demo

```bash
git clone https://github.com/affanahmed373/multi-cloud-retail-agent.git
cd multi-cloud-retail-agent
uv run uvicorn backend.api.main:app --reload
```

Then from this repo:

```bash
python3 scripts/run_eval.py --base-url http://localhost:8000 --provider mock --limit 10
```

Dataset checks, without an agent:

```bash
python -m unittest discover -s tests
```

### Saved report

Run the eval locally or in GitHub Actions, commit the HTML report, and GitHub Pages serves that file. The retail agent can be local or already deployed. This repo does not get its own cloud service.

## Environment variables

The eval repo reads the following optional settings:

```bash
AGENT_BASE_URL=http://localhost:8000
AGENT_CHAT_PATH=/chat
JUDGE_PROVIDER=openai
OPENAI_API_KEY=
GEMINI_API_KEY=
DEEPSEEK_API_KEY=
```

`python scripts/run_eval.py` loads these from `.env` when you start it from the CLI. Fact coverage does not need a key. `--judge` uses `DEEPSEEK_API_KEY` or `OPENAI_API_KEY`. Langfuse keys in the same file are not read here. Live traces still come from the retail agent and the governance gateway.

## Deliverable intent

This is meant to be a clean, reusable evaluation package for GitHub demos: a separate repo that proves the agent is not just a chatbot, but a benchmarked RAG system with observable quality checks.

The app repo shows the experience. The eval repo shows the evidence.
