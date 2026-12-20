# Wide census additions — newly acquired player models

Model-acquisition track of the wide experimentation programme (Casey,
2026-12-19: "Keep going strong download other models that might be
awesome for this too"). Method mirrors Wave 0: fixed-state probe60
(60 items from `eval_v2.jsonl`, seed 0, authors' `eval.py` unmodified,
run as 12 chunks of 5 so per-chunk backend seconds give a latency
median/p90; scores aggregated from per-item rows with `score.py`'s
exact math) plus a 400-tick smoke match vs `scripted:easy` (ruleset
v2) in a match-free window. A seat is *seatable* if its smoke shows
real decisions with at least one accepted command. Footprint is
Ollama `size_vram` when loaded; cold load is Ollama `load_duration`
after unload. Downloads were serial, smallest first, digest/sha256
verified before use. Running total: **0.00 GB of the 40 GB cap**.

| Seat | Model | Size GB | Digest/sha256 | Footprint GiB | Cold load s | Probe60 agree/valid/parse/plan | Probe lat med/p90 ms | Smoke rej % | Valid-dec % | Seatable? | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| wide-xlam3b | xlam-2-3b-fc-r | — | — | — | — | pending | — | — | — | pending | census pending |
| wide-smollm3 | smollm3 | — | — | — | — | pending | — | — | — | pending | census pending |
| wide-phi4mini | phi4-mini | — | — | — | — | pending | — | — | — | pending | census pending |
| wide-qwen3-4b | qwen3:4b | — | — | — | — | pending | — | — | — | pending | census pending |
| wide-gemma-v2d | neon-brass-gemma-v2d | — | — | — | — | pending | — | — | — | pending | census pending |
| wide-gemma-v2f | neon-brass-gemma-v2f | — | — | — | — | pending | — | — | — | pending | census pending |
| wide-gemma3-4b | gemma3:4b | — | — | — | — | pending | — | — | — | pending | census pending |
| wide-llama31-8b | llama3.1:8b | — | — | — | — | pending | — | — | — | pending | census pending |
| wide-qwen3-8b | qwen3:8b | — | — | — | — | pending | — | — | — | pending | census pending |
| wide-deepseek-r1-8b | deepseek-r1:8b | — | — | — | — | pending | — | — | — | pending | census pending |

## Evidence and negatives

- **wide-xlam3b**: census pending.
- **wide-smollm3**: census pending.
- **wide-phi4mini**: census pending.
- **wide-qwen3-4b**: census pending.
- **wide-gemma-v2d**: census pending.
- **wide-gemma-v2f**: census pending.
- **wide-gemma3-4b**: census pending.
- **wide-llama31-8b**: census pending.
- **wide-qwen3-8b**: census pending.
- **wide-deepseek-r1-8b**: census pending.

Machine-readable record: `census-additions.json` (same schema family as
Wave 0 `census.json`). Per-item probe rows: `census-additions-<seat>-eval60.jsonl`.
Smoke batches: `system/results/batches/wide-add-smoke400-<seat>/`.
