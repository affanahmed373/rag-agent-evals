# Offline eval

Batch scoring of the fixed golden questions. Run it when you want a report. It does not read live shopper traffic.

- `data/golden_qa.json` — 20 retail questions, expected answers, and fact phrases. `q009` to `q020` use the current catalog.
- `data/spice_shop_golden_qa.json` — invoice questions
- `data/rubric.yaml` — judge dimensions. `scripts/run_eval.py --judge` fills them and does not change `passed`

`scripts/run_eval.py` calls the agent, then writes fact coverage and two RAGAS reference scores (string similarity and BLEU). A row passes or fails on fact coverage only. Faithfulness, context precision, and context recall are left unscored until the agent returns the retrieved chunk text.

The saved report is what GitHub Pages will serve. The page is static. It does not run this script and it does not hold API keys.
