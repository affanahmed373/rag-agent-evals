# Changelog

A record of this eval repo. Scores below were produced by a local run of the RAGAS metric classes. No pass rate against a live agent is published here.

## 2026-12-03

- Scored the 20 saved DeepSeek answers on the rubric and compared those scores with a DeepSeek judge. Exact cell agreement is 0.77. Full-row agreement is 0.40. The labels were written in this session.
- Filled RAGAS faithfulness, context precision, and context recall for those answers. Faithfulness averaged 0.01. Context precision averaged 0.28 and context recall 0.38. None of the three changes `passed`.

- Added `promptfoo/promptfooconfig.yaml` for the 20 retail questions and the five measured refusals. The pass/fail line stays fact coverage.
- Re-scored the retail mock through `/chat`. It returned `provider=mock`, `retrieval_mode=dense`, 3 chunks on q001, and `cost_eur` 0.00. Passed 5/20. Faithfulness, context precision, and context recall stayed skipped.
- Scored the same 20 questions with DeepSeek. Passed 5/20 (q001, q003, q005, q011, q015), fact coverage 0.44. `cost_eur` was not returned.

- Added `offline/data/golden_qa_v2.json`: the 20 retail questions, five refusal rows measured against the local agent, and three catalog follow-ups. A refusal row fails when `guardrail.code` does not match. Urdu and German questions are not included. The CI gate still uses `golden_qa.json`.

- Ran `--agent both` against the local spice-shop API and the clothing agent with `LLM_PROVIDER=mock`. Spice-shop passed 4/4. The retail mock passed 5/20 (q001–q005), fact coverage 0.30. Cost was not returned.
- Rewrote q006–q008 expected answers to match the current catalog: no XXL, largest size XL, festive items for Eid, and a real lawn suit plus waistcoat set for a summer wedding.

- Roadmap item 6, in part. `python scripts/run_eval.py --agent both` scores the spice-shop golden file and the retail golden file in one report. CI starts the clothing agent with `LLM_PROVIDER=mock` and Qdrant, then scores that file. The spice-shop job still fails below pass rate 1.0. The retail job records the mock's real pass rate and does not require 1.0. The README retail row is still empty until that run is saved.

- The eval gate writes `docs/index.html` from the spice-shop run and deploys that file to GitHub Pages on a push to `main`. The 2026-12-03 publish is live at https://affanahmed373.github.io/rag-agent-evals/ and shows 4/4 passed. Pull requests still run the gate and do not publish. The page contains scores and golden questions, and no API key.

- Roadmap item 4, in part. `.github/workflows/eval-gate.yml` runs the unit tests and the spice-shop eval on pull requests and on pushes to `main`. `--min-pass-rate 1` fails the job when any invoice question misses. The workflow does not call a judge and does not publish the HTML report. GitHub has not executed it until the file is pushed.

- Retail golden set grew from 8 to 20 questions. `q009` to `q020` come from `multi-cloud-retail-agent` `backend/eval/golden_qa.json`. Their expected answers were rewritten against the current `products.json`. The agent file still names products, prices, and stock that are not in that catalog, including a 249 EUR bridal lehenga and a white shalwar kameez. Those claims were not copied.

- Roadmap item 2, in part. `--judge` scores the five rubric dimensions as 1, 3, or 5 and does not change `passed`. With only `DEEPSEEK_API_KEY` set, the CLI calls DeepSeek `deepseek-chat`. The spice-shop run scored 3.8 on average (correctness 5, groundedness 1, completeness 5, helpfulness 5, tone 3) and still passed 4/4. Groundedness is 1 because the invoice API returns no retrieved text. `docs/index.html` lists those scores and the gaps. Agreement stays unmeasured: 0 hand labels and 4 judged answers, below the 15-label minimum. Langfuse keys in `.env` are not read.
- Cost is recorded in euros (`cost_eur`). A `cost_usd` value is ignored rather than relabelled.
- Roadmap item 1, in part. The spice-shop table now includes client latency: 1321 ms on the first question, then under 1 ms. Cost is empty because the API returns no usage. Retail provider rows stay open.
- Published the spice-shop run from 3 December 2026 in the README and `docs/index.html`: 4 questions, 4 passed, fact coverage 1.00, RAGAS similarity 1.00, BLEU 1.00. The retail agent has no saved run. A spice-shop report no longer claims it called `http://localhost:8000`.
- Documented hosting. GitHub Pages will serve the static offline report and will not hold API keys. The page is not enabled until a real run exists. Online traces stay in Langfuse Cloud. This repo does not add Vercel, Grafana, Gradio, or Streamlit.
- Split the repo into `offline/` and `online/`. The golden questions and the rubric moved from `data/` to `offline/data/`. `online/` holds no dataset. Governance guardrails stay in `ai-governance-gateway`.
- The offline runner now also calls RAGAS 0.4.4 `NonLLMStringSimilarity` and `BleuScore`, comparing the agent reply with `expected_answer`. An identical pair scores 1.0 on both. A different reply scores below that. These numbers are stored under `ragas` and do not change `passed`.
- Faithfulness, context precision, and context recall are listed as skipped. `POST /chat` still returns source ids, not chunk text, and those three metrics need a judge model.
- On this machine, importing RAGAS pulls Hugging Face `datasets`, and Windows application control blocks the pandas DLL that `datasets` loads. The loader then places a placeholder `datasets` module and still calls the RAGAS metric classes. A machine that can import pandas uses the normal import.

## 2026-12-02

- Added `IMPLEMENTATION_PLAN.md` from an audit of this runner and the retail `POST /chat` response.
- Dataset rows now have to carry a unique `id` and a non-empty `question`. Reports gained `passed` and `pass_rate`. Judge dimensions stay out of the report.
- Retail fact labels such as `ships_to_berlin` gained `fact_matches` phrases from the policy files and from catalog words that also appear in the expected answer. Each expected answer scores fact coverage 1.0.
- Unit tests cover dataset validation, the 0.75 pass line, and the spice-shop exact-answer rule.

## 2026-11-17

- Noted that a results page, when there is one, belongs on GitHub Pages. This repo has no application to host.

## 2026-11-11

- Roadmap item for one harness covering the clothing agent and the spice-shop agent, plus a CI badge.

## 2026-11-07

- Added `ROADMAP.md`.

## 2026-11-02

- Documented fact coverage and pointed the README at the retail agent.
- Added the Cursor implementation instructions.

## 2026-09-01

- Added the retail golden file, the package, and `scripts/run_eval.py`.
