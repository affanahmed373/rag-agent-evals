# RAG Agent Evals

This repository is the evaluation layer for the multi-cloud retail agent demo. The live application stays in the main app repo, while this repo focuses on benchmarking, regression testing, and demo-ready scoring.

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

## Repo structure

```text
rag-agent-evals/
├─ README.md
├─ pyproject.toml
├─ requirements.txt
├─ data/
│  ├─ golden_qa.json
│  ├─ spice_shop_golden_qa.json
│  └─ rubric.yaml
├─ IMPLEMENTATION_PLAN.md
├─ rag_agent_evals/
│  ├─ __init__.py
│  ├─ dataset.py
│  ├─ schemas.py
│  └─ scoring.py
├─ tests/
└─ scripts/
   └─ run_eval.py
```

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

The golden set is `data/spice_shop_golden_qa.json`. A row passes only when `expected_answer` appears in the reply. Run this with the spice shop's dependencies installed (`pdfplumber`, `pydantic`, and the rest of that project).

## What is evaluated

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
- source_type
- source_ids
- difficulty

## Metrics

`scripts/run_eval.py` scores **facts coverage**: it checks whether each item's required facts appear in the agent's answer, marks a retail row as passed at 0.75 or above, and writes `results.json` with `passed` and `pass_rate`. It calls a running agent. This repository has no saved run, so no score is published here.

A golden file is a JSON list. Each item needs a unique `id` and a non-empty `question`. Optional fields are `expected_answer`, `required_facts`, `source_type`, `source_ids`, and `difficulty` (`easy`, `medium`, or `hard`). `load_dataset` rejects anything else.

Retail `required_facts` are labels such as `ships_to_berlin`. Fact coverage treats `_` as a space, so those labels match only when the answer contains that phrase. Spice-shop facts are prices and invoice ids copied from the expected answer.

`data/rubric.yaml` lists correctness, groundedness, completeness, helpfulness, and tone for a later judge. The script does not fill those dimensions. The report stores only the deterministic fields above.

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

### Cloud demo

- deploy the app repo to a cloud endpoint
- run this eval repo against that public URL
- save generated JSON to show before/after performance on a known golden set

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

`scripts/run_eval.py` scores facts coverage against the agent URL. It does not call a judge, and it does not read these keys.

## Deliverable intent

This is meant to be a clean, reusable evaluation package for GitHub demos: a separate repo that proves the agent is not just a chatbot, but a benchmarked RAG system with observable quality checks.

The app repo shows the experience. The eval repo shows the evidence.
