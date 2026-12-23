# Wave 2 — strategy space results

Design: Stage A economy floor (workers 6/10/14) × aggression timing (attack at army 6/10/15), infantry-only, wide-gemma-v2f think:false + wide-qwen35, vs scripted:normal, v2@12000, seeds 1–3, both sides (108 matches). Stage B tank-leaning rerun of best/worst Stage-A cell per model (24) + best cell overall vs scripted:easy/hard (12). Stage C three define-bot doctrines (v2f) vs normal+easy (36). Only replay-verified matches count. Updated per cell by wide2_metrics.py; deviations from the matrix are recorded in docs/wide-experiments.md §4.1.

## Stage A — factorial vs scripted:normal

| Cell (batch) | Opp | W-D-L | Score | Survival med | Workers@2000/4000 (target) | Army max | First atk tick/army (thr) | Tank share end/max | Rej | Lat med/p90 ms | Dec/m | Verify |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| wide2-qwen35-w10-a10 | scripted:normal | 0-0-6 | 0.0 | 8274.0 | 4.0/4.0 (10) | 0.0 | —/— (10) | 0.0/0.0 | 0.1466 | 4637.0/10448.1 | 66.7 | 6/6 |
| wide2-qwen35-w10-a15 | scripted:normal | 0-0-6 | 0.0 | 8057.0 | 4.0/4.0 (10) | 0.0 | 6800.5/0.5 (15) | 0.0/0.0 | 0.1728 | 5087/10266.2 | 64.5 | 6/6 |
| wide2-qwen35-w10-a6 | scripted:normal | 0-0-6 | 0.0 | 8698.0 | 4.0/4.0 (10) | 0.0 | 5158/8 (6) | 0.0/0.0 | 0.0875 | 4484.5/9876.2 | 71.3 | 6/6 |
| wide2-qwen35-w14-a10 | scripted:normal | 0-0-6 | 0.0 | 8072.5 | 4.0/4.0 (14) | 0.0 | 7638.0/10.5 (10) | 0.0/0.0 | 0.177 | 4730/10559.2 | 67.8 | 6/6 |
| wide2-qwen35-w14-a15 | scripted:normal | 0-0-6 | 0.0 | 8033.0 | 4.0/4.0 (14) | 1.0 | —/— (15) | 0.0/0.0 | 0.1897 | 5322/10794.8 | 61.5 | 6/6 |
| wide2-qwen35-w14-a6 | scripted:normal | 0-0-6 | 0.0 | 8346.5 | 4.0/4.0 (14) | 0.5 | 7289/6 (6) | 0.0/0.0 | 0.1588 | 4812/10055.2 | 67.8 | 6/6 |
| wide2-qwen35-w6-a10 | scripted:normal | 0-0-6 | 0.0 | 8283.0 | 4.0/4.0 (6) | 0.0 | 7166/1 (10) | 0.0/0.0 | 0.1313 | 4797/10016.4 | 67.8 | 6/6 |
| wide2-qwen35-w6-a15 | scripted:normal | 0-0-6 | 0.0 | 8438.5 | 4.0/4.0 (6) | 2.0 | 6522.5/10.5 (15) | 0.0/0.0 | 0.2166 | 4771/9797.8 | 67.8 | 6/6 |
| wide2-qwen35-w6-a6 | scripted:normal | 0-0-6 | 0.0 | 8267.0 | 4.0/4.0 (6) | 1.0 | 4754/7 (6) | 0.0/0.0 | 0.1823 | 5085.5/10724.8 | 65.3 | 6/6 |
| wide2-v2f-w10-a10 | scripted:normal | 0-0-6 | 0.0 | 9592.5 | 11.0/17.5 (10) | 11.5 | 3030.5/3.0 (10) | 0.0/0.0 | 0.3287 | 886/1580.0 | 326.5 | 6/6 |
| wide2-v2f-w10-a15 | scripted:normal | 0-0-6 | 0.0 | 9436.0 | 11.5/17.5 (10) | 9.5 | 3058.0/4.0 (15) | 0.0/0.0 | 0.2995 | 907/1428.8 | 342.2 | 6/6 |
| wide2-v2f-w10-a6 | scripted:normal | 0-0-6 | 0.0 | 9418.0 | 11.0/16.5 (10) | 14.0 | 3027.0/1.5 (6) | 0.0/0.16 | 0.3195 | 901/1473.0 | 339.5 | 6/6 |
| wide2-v2f-w14-a10 | scripted:normal | 0-0-6 | 0.0 | 9245.0 | 11.0/18.0 (14) | 11.5 | 2977.0/3.0 (10) | 0.0/0.2 | 0.3022 | 917.0/1616.3 | 325.0 | 6/6 |
| wide2-v2f-w14-a15 | scripted:normal | 0-0-6 | 0.0 | 9149.5 | 11.0/18.5 (14) | 9.5 | 3040.0/2.5 (15) | 0.0/0.0 | 0.348 | 912/1565 | 321.8 | 6/6 |
| wide2-v2f-w14-a6 | scripted:normal | 0-0-6 | 0.0 | 9460.5 | 11.0/17.5 (14) | 10.5 | 2973.0/3.5 (6) | 0.0/0.0 | 0.3742 | 887.0/1556.1 | 328.3 | 6/6 |
| wide2-v2f-w6-a10 | scripted:normal | 0-0-6 | 0.0 | 10456.5 | 11.0/18.5 (6) | 10.5 | 3010.5/1.5 (10) | 0.0/0.0 | 0.3309 | 891.0/1504.0 | 356.0 | 6/6 |
| wide2-v2f-w6-a15 | scripted:normal | 0-0-6 | 0.0 | 9386.5 | 11.0/18.5 (6) | 11.5 | 2992.5/1.5 (15) | 0.0/0.12 | 0.3469 | 941.0/1579.1 | 320.7 | 6/6 |
| wide2-v2f-w6-a6 | scripted:normal | 0-0-6 | 0.0 | 9456.5 | 11.0/18.0 (6) | 12.0 | 3111.0/2.0 (6) | 0.0/0.0 | 0.2768 | 929/1543.0 | 324.5 | 6/6 |

## Stage B — unit mix + best-cell stretch

| Cell (batch) | Opp | W-D-L | Score | Survival med | Workers@2000/4000 (target) | Army max | First atk tick/army (thr) | Tank share end/max | Rej | Lat med/p90 ms | Dec/m | Verify |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| wide2-v2f-w6-a10 | scripted:easy | 0-1-5 | 0.083 | 10409.5 | 11.5/19.5 (6) | 12.5 | 6237.5/8.0 (10) | 0.0/0.15 | 0.3158 | 877/1370.8 | 377.2 | 6/6 |
| wide2-v2f-w6-a10 | scripted:hard | 0-0-6 | 0.0 | 9573.5 | 11.0/19.0 (6) | 9.5 | 2967.0/1.0 (10) | 0.0/0.0 | 0.3186 | 945.0/1601.0 | 331.0 | 6/6 |
| wide2-qwen35-w10-a6-tank | scripted:normal | 0-0-6 | 0.0 | 8957.0 | 4.0/4.0 (10) | 0.0 | —/— (6) | 0.0/0.0 | 0.2016 | 4552.5/9302.5 | 73.0 | 6/6 |
| wide2-qwen35-w14-a15-tank | scripted:normal | 0-0-6 | 0.0 | 8275.0 | 4.0/4.0 (14) | 0.0 | —/— (15) | 0.0/0.0 | 0.2084 | 5099/11029.6 | 63.8 | 6/6 |
| wide2-v2f-w14-a15-tank | scripted:normal | 0-0-6 | 0.0 | 9808.0 | 11.0/18.0 (14) | 9.5 | 2950.5/2.5 (15) | 0.0/0.19 | 0.3459 | 917.5/1509.0 | 335.3 | 6/6 |
| wide2-v2f-w6-a10-tank | scripted:normal | 0-0-6 | 0.0 | 8893.5 | 11.0/18.5 (6) | 8.5 | 3114.5/1.5 (10) | 0.0/0.0 | 0.321 | 918/1503.8 | 312.8 | 6/6 |

## Stage C — define-bot doctrines

| Cell (batch) | Opp | W-D-L | Score | Survival med | Workers@2000/4000 (target) | Army max | First atk tick/army (thr) | Tank share end/max | Rej | Lat med/p90 ms | Dec/m | Verify |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| wide2-bot-economy-max | scripted:easy | 0-3-3 | 0.25 | 11957.0 | 11.0/17.0 (—) | 16.0 | 4421.5/2.0 (—) | 0.0/0.11 | 0.3384 | 983/1675.4 | 399.8 | 6/6 |
| wide2-bot-economy-max | scripted:normal | 0-0-6 | 0.0 | 9450.5 | 11.0/18.0 (—) | 5.5 | 3738.0/1.0 (—) | 0.0/0.0 | 0.3687 | 970.0/1552.1 | 316.7 | 6/6 |
| wide2-bot-harassment | scripted:easy | 0-2-4 | 0.167 | 11317.0 | 11.5/19.5 (—) | 11.5 | 5026.0/4.0 (—) | 0.0/0.29 | 0.2687 | 926/1583 | 380.2 | 6/6 |
| wide2-bot-harassment | scripted:normal | 0-0-6 | 0.0 | 9972.5 | 11.0/17.5 (—) | 12.0 | 2977.5/2.0 (—) | 0.0/0.21 | 0.2579 | 992.5/1632.0 | 359.7 | 6/6 |
| wide2-bot-timing-attack | scripted:easy | 1-0-5 | 0.167 | 12000.0 | 9.5/13.5 (—) | 12.5 | 2524.5/2.0 (—) | 0.0/0.29 | 0.1809 | 985.5/1510.2 | 389.0 | 6/6 |
| wide2-bot-timing-attack | scripted:normal | 0-0-6 | 0.0 | 9816.5 | 9.0/14.0 (—) | 11.5 | 2815.5/3.0 (—) | 0.0/0.0 | 0.1587 | 999/1563 | 331.8 | 6/6 |

## Stage A main effects (mean of cell means)

### v2f
- workers: 6: score 0.0, survival 9766.5, workers@4000 18.333, army_max 11.333; 10: score 0.0, survival 9482.167, workers@4000 17.167, army_max 11.667; 14: score 0.0, survival 9285.0, workers@4000 18.0, army_max 10.5 | hi−lo: {'score': 0.0, 'survival_med': -481.5, 'workers_4000': -0.333, 'army_max': -0.833, 'first_attack_tick': -41.333}
- army: 6: score 0.0, survival 9445.0, workers@4000 17.333, army_max 12.167; 10: score 0.0, survival 9764.667, workers@4000 18.0, army_max 11.167; 15: score 0.0, survival 9324.0, workers@4000 18.167, army_max 10.167 | hi−lo: {'score': 0.0, 'survival_med': -121.0, 'workers_4000': 0.834, 'army_max': -2.0, 'first_attack_tick': -6.833}

### qwen35
- workers: 6: score 0.0, survival 8329.5, workers@4000 4.0, army_max 1.0; 10: score 0.0, survival 8343.0, workers@4000 4.0, army_max 0.0; 14: score 0.0, survival 8150.667, workers@4000 4.0, army_max 0.5 | hi−lo: {'score': 0.0, 'survival_med': -178.833, 'workers_4000': 0.0, 'army_max': -0.5, 'first_attack_tick': 1316.0}
- army: 6: score 0.0, survival 8437.167, workers@4000 4.0, army_max 0.5; 10: score 0.0, survival 8209.833, workers@4000 4.0, army_max 0.0; 15: score 0.0, survival 8176.167, workers@4000 4.0, army_max 1.0 | hi−lo: {'score': 0.0, 'survival_med': -261.0, 'workers_4000': 0.0, 'army_max': 0.5, 'first_attack_tick': 927.833}

### pooled
- workers: 6: score 0.0, survival 9048.0, workers@4000 11.167, army_max 6.167; 10: score 0.0, survival 8912.583, workers@4000 10.583, army_max 5.833; 14: score 0.0, survival 8717.833, workers@4000 11.0, army_max 5.5 | hi−lo: {'score': 0.0, 'survival_med': -330.167, 'workers_4000': -0.167, 'army_max': -0.667, 'first_attack_tick': 190.65}
- army: 6: score 0.0, survival 8941.083, workers@4000 10.667, army_max 6.333; 10: score 0.0, survival 8987.25, workers@4000 11.0, army_max 5.583; 15: score 0.0, survival 8750.083, workers@4000 11.083, army_max 5.583 | hi−lo: {'score': 0.0, 'survival_med': -191.0, 'workers_4000': 0.416, 'army_max': -0.75, 'first_attack_tick': 97.367}

## Stage A selection (score, then survival, workers@4000, army_max)

```json
{
 "v2f": {
  "worst": "wide2a-wide2-v2f-w14-a15",
  "best": "wide2a-wide2-v2f-w6-a10",
  "ranking": [
   "wide2a-wide2-v2f-w14-a15",
   "wide2a-wide2-v2f-w14-a10",
   "wide2a-wide2-v2f-w6-a15",
   "wide2a-wide2-v2f-w10-a6",
   "wide2a-wide2-v2f-w10-a15",
   "wide2a-wide2-v2f-w6-a6",
   "wide2a-wide2-v2f-w14-a6",
   "wide2a-wide2-v2f-w10-a10",
   "wide2a-wide2-v2f-w6-a10"
  ]
 },
 "qwen35": {
  "worst": "wide2a-wide2-qwen35-w14-a15",
  "best": "wide2a-wide2-qwen35-w10-a6",
  "ranking": [
   "wide2a-wide2-qwen35-w14-a15",
   "wide2a-wide2-qwen35-w10-a15",
   "wide2a-wide2-qwen35-w14-a10",
   "wide2a-wide2-qwen35-w6-a6",
   "wide2a-wide2-qwen35-w10-a10",
   "wide2a-wide2-qwen35-w6-a10",
   "wide2a-wide2-qwen35-w14-a6",
   "wide2a-wide2-qwen35-w6-a15",
   "wide2a-wide2-qwen35-w10-a6"
  ]
 },
 "overall": {
  "worst": "wide2a-wide2-qwen35-w14-a15",
  "best": "wide2a-wide2-v2f-w6-a10"
 }
}
```

## Unverified matches (listed, never counted)

- none
