# Wave 1 — fleet model sweep results

Design: every seatable model vs `scripted:hard` + `scripted:normal`, v2@12000, seeds 1–3, both faction orders (12 matches/seat), wide-balanced strategy text, serving pinned per census. Only replay-verified matches count. Updated per seat block by `wide1_metrics.py`.

| Seat | vs hard W-D-L | vs normal W-D-L | Score | Lat med/p90 ms | Rej | Valid-dec | Dec/match | Workers@4000 | Army max | First atk | Verify |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| wide-coder30b | 0-0-6 | 0-0-6 | 0.0 | 7068.5 / 11895.8 | 0.5629 | 0.75 | 48.7 | 4.0 | 0.0 | 2620.5 | 18/18 |
| wide-gemma | 0-0-6 | 0-0-6 | 0.0 | 990.0 / 1559.0 | 0.2509 | 0.7814 | 297.0 | 13.5 | 13.0 | 3145.0 | 18/18 |
| wide-gemma-v2d | 0-0-6 | 0-0-6 | 0.0 | 938 / 1690.0 | 0.2868 | 0.7611 | 323.8 | 16.0 | 10.0 | 2960.5 | 18/18 |
| wide-gemma-v2f | 0-0-6 | 0-0-6 | 0.0 | 969 / 1731.4 | 0.2627 | 0.7607 | 322.4 | 18.0 | 10.0 | 3119.5 | 18/18 |
| wide-gemma3-4b | 0-0-6 | 0-0-6 | 0.0 | 1447 / 2069.2 | 0.1523 | 0.0349 | 224.6 | 3.5 | 0.0 | 5910 | 18/18 |
| wide-hammer3b | 0-0-6 | 0-0-6 | 0.0 | 3069.5 / 10849.1 | 0.8078 | 0.6179 | 64.3 | 6.0 | 0.0 | 4793.5 | 18/18 |
| wide-llama32 | 0-0-6 | 0-0-6 | 0.0 | 711.0 / 923.7 | 0.5656 | 0.4051 | 333.7 | 4.0 | 0.0 | None | 18/18 |
| wide-nemotron30 | 0-0-6 | 0-0-6 | 0.0 | 2146.0 / 2761.1 | 0.6749 | 0.1459 | 163.3 | 8.0 | 0.0 | None | 18/18 |
| wide-qwen3-8b | 0-0-6 | 0-0-6 | 0.0 | 3784 / 5614 | 0.8477 | 0.2488 | 86.8 | 4.0 | 3.0 | 5711 | 18/18 |
| wide-qwen35 | 0-0-6 | 0-0-6 | 0.0 | 4737 / 9727.2 | 0.1643 | 0.8835 | 67.2 | 4.0 | 0.0 | None | 18/18 |
| wide-vl30b | 0-0-6 | 0-0-6 | 0.0 | 5129.5 / 9411.0 | 0.5841 | 0.8199 | 68.0 | 13.0 | 0.0 | 8404.0 | 18/18 |

## Falsifiable-question numbers

- Spearman(latency median, score) across seats: **None**
- Spearman(valid-decision rate, score): **None**
- Spearman(rejection rate, score): **None**
- Spearman(workers@4000, score): **None**

## Excluded / pending seats

- **wide-deepseek-r1-8b**: seatable=False — smoke400 vs scripted:easy (harness native Ollama, think default): 3 decisions, 0 commands, 0 valid decisions, 1 timeouts (census-additions.json)
- **wide-llama31-8b**: seatable=False — smoke400 vs scripted:easy (harness native Ollama, think default): 2 decisions, 0 commands, 0 valid decisions, 2 timeouts (census-additions.json)
- **wide-nemotron-lightning**: seatable=False — pending smoke400 (no all-clear window yet); probe path produces no parseable calls (census.json)
- **wide-phi4mini**: seatable=False — smoke400 vs scripted:easy (harness native Ollama, think default): 6 decisions, 0 commands, 0 valid decisions, 0 timeouts (census-additions.json)
- **wide-qwen3-4b**: seatable=False — smoke400 vs scripted:easy (harness native Ollama, think default): 2 decisions, 0 commands, 0 valid decisions, 2 timeouts (census-additions.json)
- **wide-qwen3-coder**: seatable=False — pending probe60 + smoke400 (guarded harvest in progress) (census.json)
- **wide-smollm3**: seatable=False — smoke400 vs scripted:easy (harness native Ollama, think default): 2 decisions, 0 commands, 0 valid decisions, 2 timeouts (census-additions.json)
- **wide-xlam3b**: seatable=False — smoke400 vs scripted:easy (harness native Ollama, think default): 5 decisions, 0 commands, 0 valid decisions, 0 timeouts (census-additions.json)

## Unverified matches (listed, never counted)

- none
