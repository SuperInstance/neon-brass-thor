# Wave 1 — fleet model sweep results

Design: every seatable model vs `scripted:hard` + `scripted:normal`, v2@12000, seeds 1–3, both faction orders (12 matches/seat), wide-balanced strategy text, serving pinned per census. Only replay-verified matches count. Updated per seat block by `wide1_metrics.py`.

| Seat | vs hard W-D-L | vs normal W-D-L | Score | Lat med/p90 ms | Rej | Valid-dec | Dec/match | Workers@4000 | Army max | First atk | Verify |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |

## Falsifiable-question numbers

- Spearman(latency median, score) across seats: **None**
- Spearman(valid-decision rate, score): **None**
- Spearman(rejection rate, score): **None**
- Spearman(workers@4000, score): **None**

## Excluded / pending seats

- **wide-deepseek-r1-8b**: seatable=None — no verdict recorded (census-additions.json)
- **wide-gemma-v2d**: seatable=None — smoke400 vs scripted:easy (harness native Ollama, think default): 2 decisions, 0 commands, 0 valid decisions, 2 timeouts (census-additions.json)
- **wide-llama31-8b**: seatable=False — smoke400 vs scripted:easy (harness native Ollama, think default): 2 decisions, 0 commands, 0 valid decisions, 2 timeouts (census-additions.json)
- **wide-nemotron-lightning**: seatable=False — pending smoke400 (no all-clear window yet); probe path produces no parseable calls (census.json)
- **wide-phi4mini**: seatable=False — smoke400 vs scripted:easy (harness native Ollama, think default): 6 decisions, 0 commands, 0 valid decisions, 0 timeouts (census-additions.json)
- **wide-qwen3-4b**: seatable=False — smoke400 vs scripted:easy (harness native Ollama, think default): 2 decisions, 0 commands, 0 valid decisions, 2 timeouts (census-additions.json)
- **wide-qwen3-8b**: seatable=None — no verdict recorded (census-additions.json)
- **wide-qwen3-coder**: seatable=False — pending probe60 + smoke400 (guarded harvest in progress) (census.json)
- **wide-smollm3**: seatable=False — smoke400 vs scripted:easy (harness native Ollama, think default): 2 decisions, 0 commands, 0 valid decisions, 2 timeouts (census-additions.json)
- **wide-xlam3b**: seatable=False — smoke400 vs scripted:easy (harness native Ollama, think default): 5 decisions, 0 commands, 0 valid decisions, 0 timeouts (census-additions.json)

## Unverified matches (listed, never counted)

- none
