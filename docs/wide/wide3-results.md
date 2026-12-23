# Wave 3 — think-cap Pareto results

Design: caps 500/1000/2000/4000/uncapped (20000 ms) × wide-qwen35, wide-gemma v2g think:true, wide-llama32; wide-balanced text, v2@12000, scripted:normal primary (seeds 1–3, both sides, 6 matches/cell, 90 matches); best cell per model vs scripted:easy (18); overall best vs scripted:hard (6). Only replay-verified matches count. Updated per cell by wide3_metrics.py; deviations from the matrix are recorded in docs/wide-experiments.md §5.1. max_think_ms aborts the whole decision call (timeout = no commands, latency = cap); it does not truncate thinking. Achieved latency and timeout rate are therefore reported per cell, not just the requested cap.

## Unverified matches (listed, never counted)

- none
