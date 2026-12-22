# Wave 2 — strategy space results

Design: Stage A economy floor (workers 6/10/14) × aggression timing (attack at army 6/10/15), infantry-only, wide-gemma-v2f think:false + wide-qwen35, vs scripted:normal, v2@12000, seeds 1–3, both sides (108 matches). Stage B tank-leaning rerun of best/worst Stage-A cell per model (24) + best cell overall vs scripted:easy/hard (12). Stage C three define-bot doctrines (v2f) vs normal+easy (36). Only replay-verified matches count. Updated per cell by wide2_metrics.py; deviations from the matrix are recorded in docs/wide-experiments.md §4.1.

## Stage A — factorial vs scripted:normal

| Cell (batch) | Opp | W-D-L | Score | Survival med | Workers@2000/4000 (target) | Army max | First atk tick/army (thr) | Tank share end/max | Rej | Lat med/p90 ms | Dec/m | Verify |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| wide2-qwen35-w10-a10 | scripted:normal | 0-0-6 | 0.0 | 8274.0 | 4.0/4.0 (10) | 0.0 | —/— (10) | 0.0/0.0 | 0.1466 | 4637.0/10448.1 | 66.7 | 6/6 |
| wide2-qwen35-w10-a15 | scripted:normal | 0-0-6 | 0.0 | 8057.0 | 4.0/4.0 (10) | 0.0 | 6800.5/0.5 (15) | 0.0/0.0 | 0.1728 | 5087/10266.2 | 64.5 | 6/6 |
| wide2-qwen35-w10-a6 | scripted:normal | 0-0-6 | 0.0 | 8698.0 | 4.0/4.0 (10) | 0.0 | 5158/8 (6) | 0.0/0.0 | 0.0875 | 4484.5/9876.2 | 71.3 | 6/6 |
| wide2-qwen35-w14-a10 | scripted:normal | 0-0-6 | 0.0 | 8072.5 | 4.0/4.0 (14) | 0.0 | 7638.0/10.5 (10) | 0.0/0.0 | 0.177 | 4730/10559.2 | 67.8 | 6/6 |
| wide2-qwen35-w6-a15 | scripted:normal | 0-0-6 | 0.0 | 8438.5 | 4.0/4.0 (6) | 2.0 | 6522.5/10.5 (15) | 0.0/0.0 | 0.2166 | 4771/9797.8 | 67.8 | 6/6 |
| wide2-qwen35-w6-a6 | scripted:normal | 0-0-6 | 0.0 | 8267.0 | 4.0/4.0 (6) | 1.0 | 4754/7 (6) | 0.0/0.0 | 0.1823 | 5085.5/10724.8 | 65.3 | 6/6 |
| wide2-v2f-w10-a10 | scripted:normal | 0-0-6 | 0.0 | 9592.5 | 11.0/17.5 (10) | 11.5 | 3030.5/3.0 (10) | 0.0/0.0 | 0.3287 | 886/1580.0 | 326.5 | 6/6 |
| wide2-v2f-w10-a15 | scripted:normal | 0-0-6 | 0.0 | 9436.0 | 11.5/17.5 (10) | 9.5 | 3058.0/4.0 (15) | 0.0/0.0 | 0.2995 | 907/1428.8 | 342.2 | 6/6 |
| wide2-v2f-w14-a15 | scripted:normal | 0-0-6 | 0.0 | 9149.5 | 11.0/18.5 (14) | 9.5 | 3040.0/2.5 (15) | 0.0/0.0 | 0.348 | 912/1565 | 321.8 | 6/6 |
| wide2-v2f-w14-a6 | scripted:normal | 0-0-6 | 0.0 | 9460.5 | 11.0/17.5 (14) | 10.5 | 2973.0/3.5 (6) | 0.0/0.0 | 0.3742 | 887.0/1556.1 | 328.3 | 6/6 |
| wide2-v2f-w6-a10 | scripted:normal | 0-0-6 | 0.0 | 10456.5 | 11.0/18.5 (6) | 10.5 | 3010.5/1.5 (10) | 0.0/0.0 | 0.3309 | 891.0/1504.0 | 356.0 | 6/6 |
| wide2-v2f-w6-a15 | scripted:normal | 0-0-6 | 0.0 | 9386.5 | 11.0/18.5 (6) | 11.5 | 2992.5/1.5 (15) | 0.0/0.12 | 0.3469 | 941.0/1579.1 | 320.7 | 6/6 |

## Stage A main effects (mean of cell means)

### v2f
- workers: 6: score 0.0, survival 9921.5, workers@4000 18.5, army_max 11.0; 10: score 0.0, survival 9514.25, workers@4000 17.5, army_max 10.5; 14: score 0.0, survival 9305.0, workers@4000 18.0, army_max 10.0 | hi−lo: {'score': 0.0, 'survival_med': -616.5, 'workers_4000': -0.5, 'army_max': -1.0, 'first_attack_tick': 5.0}
- army: 6: score 0.0, survival 9460.5, workers@4000 17.5, army_max 10.5; 10: score 0.0, survival 10024.5, workers@4000 18.0, army_max 11.0; 15: score 0.0, survival 9324.0, workers@4000 18.167, army_max 10.167 | hi−lo: {'score': 0.0, 'survival_med': -136.5, 'workers_4000': 0.667, 'army_max': -0.333, 'first_attack_tick': 57.167}

### qwen35
- workers: 6: score 0.0, survival 8352.75, workers@4000 4.0, army_max 1.5; 10: score 0.0, survival 8343.0, workers@4000 4.0, army_max 0.0; 14: score 0.0, survival 8072.5, workers@4000 4.0, army_max 0.0 | hi−lo: {'score': 0.0, 'survival_med': -280.25, 'workers_4000': 0.0, 'army_max': -1.5, 'first_attack_tick': 1999.75}
- army: 6: score 0.0, survival 8482.5, workers@4000 4.0, army_max 0.5; 10: score 0.0, survival 8173.25, workers@4000 4.0, army_max 0.0; 15: score 0.0, survival 8247.75, workers@4000 4.0, army_max 1.0 | hi−lo: {'score': 0.0, 'survival_med': -234.75, 'workers_4000': 0.0, 'army_max': 0.5, 'first_attack_tick': 1705.5}

### pooled
- workers: 6: score 0.0, survival 9137.125, workers@4000 11.25, army_max 6.25; 10: score 0.0, survival 8811.5, workers@4000 9.4, army_max 4.2; 14: score 0.0, survival 8894.167, workers@4000 13.333, army_max 6.667 | hi−lo: {'score': 0.0, 'survival_med': -242.958, 'workers_4000': 2.083, 'army_max': 0.417, 'first_attack_tick': 230.458}
- army: 6: score 0.0, survival 8808.5, workers@4000 8.5, army_max 3.833; 10: score 0.0, survival 9098.875, workers@4000 11.0, army_max 5.5; 15: score 0.0, survival 8893.5, workers@4000 12.5, army_max 6.5 | hi−lo: {'score': 0.0, 'survival_med': 85.0, 'workers_4000': 4.0, 'army_max': 2.667, 'first_attack_tick': 187.7}

## Unverified matches (listed, never counted)

- none
