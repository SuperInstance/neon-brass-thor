# Wave 2 — strategy space results

Design: Stage A economy floor (workers 6/10/14) × aggression timing (attack at army 6/10/15), infantry-only, wide-gemma-v2f think:false + wide-qwen35, vs scripted:normal, v2@12000, seeds 1–3, both sides (108 matches). Stage B tank-leaning rerun of best/worst Stage-A cell per model (24) + best cell overall vs scripted:easy/hard (12). Stage C three define-bot doctrines (v2f) vs normal+easy (36). Only replay-verified matches count. Updated per cell by wide2_metrics.py; deviations from the matrix are recorded in docs/wide-experiments.md §4.1.

## Stage A — factorial vs scripted:normal

| Cell (batch) | Opp | W-D-L | Score | Survival med | Workers@2000/4000 (target) | Army max | First atk tick/army (thr) | Tank share end/max | Rej | Lat med/p90 ms | Dec/m | Verify |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| wide2-qwen35-w10-a10 | scripted:normal | 0-0-6 | 0.0 | 8274.0 | 4.0/4.0 (10) | 0.0 | —/— (10) | 0.0/0.0 | 0.1466 | 4637.0/10448.1 | 66.7 | 6/6 |
| wide2-v2f-w10-a15 | scripted:normal | 0-0-6 | 0.0 | 9436.0 | 11.5/17.5 (10) | 9.5 | 3058.0/4.0 (15) | 0.0/0.0 | 0.2995 | 907/1428.8 | 342.2 | 6/6 |

## Stage A main effects (mean of cell means)

### v2f
- workers: 10: score 0.0, survival 9436.0, workers@4000 17.5, army_max 9.5 | hi−lo: {'score': 0.0, 'survival_med': 0.0, 'workers_4000': 0.0, 'army_max': 0.0, 'first_attack_tick': 0.0}
- army: 15: score 0.0, survival 9436.0, workers@4000 17.5, army_max 9.5 | hi−lo: {'score': 0.0, 'survival_med': 0.0, 'workers_4000': 0.0, 'army_max': 0.0, 'first_attack_tick': 0.0}

### qwen35
- workers: 10: score 0.0, survival 8274.0, workers@4000 4.0, army_max 0.0 | hi−lo: {'score': 0.0, 'survival_med': 0.0, 'workers_4000': 0.0, 'army_max': 0.0, 'first_attack_tick': None}
- army: 10: score 0.0, survival 8274.0, workers@4000 4.0, army_max 0.0 | hi−lo: {'score': 0.0, 'survival_med': 0.0, 'workers_4000': 0.0, 'army_max': 0.0, 'first_attack_tick': None}

### pooled
- workers: 10: score 0.0, survival 8855.0, workers@4000 10.75, army_max 4.75 | hi−lo: {'score': 0.0, 'survival_med': 0.0, 'workers_4000': 0.0, 'army_max': 0.0, 'first_attack_tick': 0.0}
- army: 10: score 0.0, survival 8274.0, workers@4000 4.0, army_max 0.0; 15: score 0.0, survival 9436.0, workers@4000 17.5, army_max 9.5 | hi−lo: {'score': 0.0, 'survival_med': 1162.0, 'workers_4000': 13.5, 'army_max': 9.5, 'first_attack_tick': None}

## Unverified matches (listed, never counted)

- none
