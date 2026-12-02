# Implementation plan

Source of truth for scope, order, and acceptance. The live agent stays in `multi-cloud-retail-agent`. This repo measures it.

## Steps completed

1. **Baseline runner.** `scripts/run_eval.py` loads a golden JSON file, POSTs each question to `{base-url}{chat-path}`, and scores `facts_coverage` (share of `required_facts` found in the answer, `_` treated as a space). A retail row passes at 0.75 or above. The script writes `results.json`.
2. **Retail golden set and rubric.** `data/golden_qa.json` has 8 questions (policy, inventory, recommendations). `data/rubric.yaml` defines correctness, groundedness, completeness, helpfulness, and tone on a 1 / 3 / 5 scale. The runner does not call a judge.
3. **Spice-shop adapter (local, not committed).** `--agent spice-shop` calls `eval_api.answer` in the sibling `spice-shop-invoice-agent` repo. `data/spice_shop_golden_qa.json` has 4 invoice questions whose `required_facts` are literal prices and invoice ids. Those rows pass only when `expected_answer` is contained in the reply.
4. **Docs.** `README.md` and `ROADMAP.md` describe the split, the two commands, and later work (published results, judge, RAGAS, CI, MLflow).

## Phase 0 audit (this file)

Checked against the code in this repo and `multi-cloud-retail-agent` `POST /chat` (`backend/api/main.py`, `backend/app/schemas.py`).

What the retail `/chat` response actually returns today:

- `answer` (string)
- `sources` (list of chunk ids)
- `tool_info` (string)
- `guardrail` (`{"blocked": bool}` plus any extra keys the graph sets)

`ChatRequest` is only `query` and optional `session_id`. The eval CLI sends `provider` in the JSON body, and the endpoint never reads it, so `--provider` does not select a model.

Fields this eval still cannot measure, because the agent does not return them:

- retrieved chunk text (only source ids)
- selected provider, model, and routing reason
- latency, token counts, and cost

Do not invent those numbers in reports. The smallest app-side change, when a later phase needs them, is to add them on the `/chat` JSON response.

Known scoring limit: retail `required_facts` are labels such as `ships_to_berlin`, not phrases that appear in a normal answer. Fact coverage on those rows stays near zero until the labels are paired with match phrases. Spice-shop facts are already match phrases. Leave both files unchanged until that dataset task.

`rag_agent_evals/__init__.py` used to export `judge`, `report`, and `cli`. Those modules are not in the tree. The package export list now matches the modules that exist.

No tests existed before phase 1. No results table is published. No judge, CI gate, or Langfuse job runs from this repo.

## Phase status

| Phase | Status |
| --- | --- |
| 0. Audit and baseline | Done. Findings are this file. |
| 1. Evaluation schemas and datasets | Done. Both golden files validate. Reports store deterministic fields only. `python -m unittest discover -s tests` — 11 tests, OK. |
| 2. Offline RAG evaluation | Not started. Blocked on match phrases for retail facts, and on chunk text from `/chat` for context metrics. |
| 3. Model routing / provider benchmarks | Not started. Blocked on the agent honouring a provider (or an eval-only query param) and returning model, latency, and usage. |
| 4. Security and governance evaluation | Not started. Guardrail `blocked` is stored and not yet asserted. |
| 5. Optional Langfuse online evaluation | Not started. Keys in `.env.example` are unused here. The app repo already has its own Langfuse eval. |
| 6. CI/CD regression gates | Not started. |
| 7. Documentation and reproducible demo | Partial. README matches the CLI. No dated results table, because no run has been saved. |

## Phase 1 — schemas and datasets

Smallest next task. No new services and no judge calls.

Behaviour:

- Every golden file must be a JSON list of objects with a unique `id` and a non-empty `question`.
- Optional fields, when present: `expected_answer` (string), `required_facts` (list of non-empty strings), `source_type` (string), `source_ids` (list of strings), `difficulty` (`easy`, `medium`, or `hard`).
- The report keeps deterministic fields only: `facts_coverage`, `exact_match`, `passed`, plus summary `passed` and `pass_rate`. Rubric dimension names stay listed as judge metrics and are not filled in.
- CLI flags and the spice-shop pass rule stay as they are.

Acceptance:

- Both checked-in datasets load.
- A duplicate id or a missing question fails validation.
- Unit tests cover fact coverage, the 0.75 pass line, and the spice-shop exact-answer pass line, with the HTTP call mocked.
- `python -m unittest discover -s tests` passes.

## Later phases (do not start until the phase above is accepted)

2. Add match phrases for retail facts. Score retrieval only when `/chat` returns chunk text. Keep that metric separate from fact coverage.
3. Record provider, model, latency, and token usage only from fields the agent returns. Publish a dated README table from a real run.
4. Add deterministic cases for prompt injection, off-topic, and blocked tool actions. A judge score must not be the only pass/fail signal.
5. Optional Langfuse export of the same report. Local runs must still work with no keys.
6. GitHub Actions job on the mock or spice-shop path. Fail when pass rate drops under a fixed threshold.
7. README results table and the command that regenerates it, after a real run.
