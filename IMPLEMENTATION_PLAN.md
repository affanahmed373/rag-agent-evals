# Implementation plan

Source of truth for scope, order, and acceptance. The live agent stays in `multi-cloud-retail-agent`. This repo measures it.

## Steps completed

1. **Baseline runner.** `scripts/run_eval.py` loads a golden JSON file, POSTs each question to `{base-url}{chat-path}`, and scores `facts_coverage` (share of `required_facts` found in the answer, `_` treated as a space). A retail row passes at 0.75 or above. The script writes `results.json`.
2. **Retail golden set and rubric.** `offline/data/golden_qa.json` has 20 questions (policy, inventory, recommendations). `q009` to `q020` keep the question topics from the agent repo and use names, prices, and stock from the current `products.json`. `offline/data/rubric.yaml` defines correctness, groundedness, completeness, helpfulness, and tone on a 1 / 3 / 5 scale. `--judge` fills those scores and does not change `passed`.
3. **Spice-shop adapter.** `--agent spice-shop` calls `eval_api.answer` in the sibling `spice-shop-invoice-agent` repo. `offline/data/spice_shop_golden_qa.json` has 4 invoice questions whose `required_facts` are literal prices and invoice ids. Those rows pass only when `expected_answer` is contained in the reply.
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

Retail `required_facts` stay labels such as `ships_to_berlin`. `offline/data/golden_qa.json` pairs each label with `fact_matches` phrases taken from the policy files or from catalog words that also appear in the expected answer. Spice-shop facts are already the phrases, so that file has no `fact_matches`. The golden files live under `offline/`. `online/` has no dataset.

`products.json` has no XXL sizes and does not name Pastel Pink Kurta, Navy Blue Waistcoat Set, Charcoal Grey Kurta Pajama, or Eid. Those expected-answer details are not used as match phrases. `XXL` is taken from the size guide.

`rag_agent_evals/__init__.py` used to export `judge`, `report`, and `cli`. Those modules are not in the tree. The package export list now matches the modules that exist.

No tests existed before phase 1. No results table is published. No judge, CI gate, or Langfuse job runs from this repo.

## Phase status

| Phase | Status |
| --- | --- |
| 0. Audit and baseline | Done. Findings are this file. |
| 1. Evaluation schemas and datasets | Done. Both golden files validate. Reports store deterministic fields only. `python -m unittest discover -s tests` — 11 tests, OK. |
| 2. Offline RAG evaluation | Partial. Fact phrases are in place. RAGAS string similarity and BLEU score the reply against `expected_answer` and do not set `passed`. Faithfulness, context precision, and context recall stay skipped until `/chat` returns chunk text. |
| 3. Model routing / provider benchmarks | Not started. Blocked on the agent honouring a provider (or an eval-only query param) and returning model, latency, and usage. |
| 4. Security and governance evaluation | Not started. Guardrail `blocked` is stored and not yet asserted. |
| 5. Optional Langfuse online evaluation | Not started. This runner does not read `LANGFUSE_PUBLIC_KEY` or `LANGFUSE_SECRET_KEY`. The app repo already has its own Langfuse eval. |
| 6. CI/CD regression gates | Partial. `.github/workflows/eval-gate.yml` runs the unit tests and the spice-shop eval, and fails when the pass rate is below 1.0. The 2026-12-03 run passed at 1.0. A later push to `main` deploys `docs/index.html` to GitHub Pages. That publish has not completed. |
| 7. Documentation and reproducible demo | Partial. `docs/index.html` shows the spice-shop judge run: 4/4 passed, judge average 3.8, groundedness 1, and the missing agreement, cost, retail, and Langfuse rows. Pages still has to be switched on for the `docs` folder. No retail run is saved. |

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

## Phase 2 — match phrases

Done for the part that does not need a new agent field.

- `fact_matches` maps each retail fact label to alternative phrases. Any one phrase marks that fact found.
- Shipping, returns, payment, and size-guide phrases come from those policy files. `3-5` is accepted beside the policy's `3–5`.
- Recommendation phrases are catalog words that also sit in the expected answer.
- Rows with no `fact_matches` keep the old label check. The spice-shop file is unchanged.
- RAGAS `NonLLMStringSimilarity` and `BleuScore` compare the reply with `expected_answer`. They are stored under `ragas` and do not change `passed`.
- Faithfulness, context precision, and context recall are recorded as skipped. `/chat` still does not return chunk text, and those metrics need a judge model.

Acceptance for this part: both datasets load from `offline/data`, every retail expected answer scores fact coverage 1.0, an identical reply scores RAGAS similarity and BLEU at 1.0, and a different reply scores similarity below 1.0.

Still blocked: context precision, context recall, and faithfulness, until `/chat` returns the retrieved chunk text. Keep those metrics separate from fact coverage.

## Later phases

2. Score retrieval only when `/chat` returns chunk text. Keep that metric separate from fact coverage.
3. Record provider, model, latency, and token usage only from fields the agent returns. Publish a dated README table from a real run.
4. Add deterministic cases for prompt injection, off-topic, and blocked tool actions. A judge score must not be the only pass/fail signal.
5. Optional Langfuse export of the same report. Local runs must still work with no keys.
6. GitHub Actions job on the mock or spice-shop path. Fail when pass rate drops under a fixed threshold.
7. After a real run, add the README results table and publish the HTML report to GitHub Pages. Do not deploy this repo to Vercel or another app host. Model keys stay in Actions secrets or a local `.env`. Online traces stay in Langfuse Cloud.
