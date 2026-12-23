# Wave 3 — think-cap Pareto results

Design: caps 500/1000/2000/4000/uncapped (20000 ms) × wide-qwen35, wide-gemma v2g think:true, wide-llama32; wide-balanced text, v2@12000, scripted:normal primary (seeds 1–3, both sides, 6 matches/cell, 90 matches); best cell per model vs scripted:easy (18); overall best vs scripted:hard (6). Only replay-verified matches count. Updated per cell by wide3_metrics.py; deviations from the matrix are recorded in docs/wide-experiments.md §5.1. max_think_ms aborts the whole decision call (timeout = no commands, latency = cap); it does not truncate thinking. Achieved latency and timeout rate are therefore reported per cell, not just the requested cap.

## Stage A — cap grid vs scripted:normal

### qwen35

| Cap ms | Opp | W-D-L | Score | Survival med | Lat med/p90 ms | Timeout rate | Dec/m | Workers@4000 | Army max | Rej | Valid-dec | cost_ticks share | Think chars med | Verify |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 500 | scripted:normal | 0-0-6 | 0.0 | 8033.0 | 502.0/504.0 | 1.0 (4020) | 670.0 | 3.5 | 0.0 | — | 0.0 | 0.9169 | 0.0 | 6/6 |
| 1000 | scripted:normal | 0-0-6 | 0.0 | 8033.0 | 1002.0/1003.0 | 1.0 (2196) | 366.0 | 3.5 | 0.0 | — | 0.0 | 0.9562 | 0.0 | 6/6 |
| 2000 | scripted:normal | 0-0-6 | 0.0 | 8033.0 | 2002.0/2004.0 | 1.0 (1150) | 191.7 | 3.5 | 0.0 | — | 0.0 | 0.9777 | 0.0 | 6/6 |
| 4000 | scripted:normal | 0-0-6 | 0.0 | 8268.5 | 4002/4003.0 | 0.6683 (419) | 104.5 | 4.0 | 0.0 | 0.0106 | 0.2967 | 0.9863 | 214.5 | 6/6 |
| 20000 | scripted:normal | 0-0-6 | 0.0 | 8259.0 | 4983/9458.4 | 0.0 (0) | 68.8 | 4.0 | 0.0 | 0.1422 | 0.8789 | 1.0006 | 242.25 | 6/6 |

### gemma

| Cap ms | Opp | W-D-L | Score | Survival med | Lat med/p90 ms | Timeout rate | Dec/m | Workers@4000 | Army max | Rej | Valid-dec | cost_ticks share | Think chars med | Verify |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 500 | scripted:normal | 0-0-6 | 0.0 | 8033.0 | 502.0/503.0 | 1.0 (4020) | 670.0 | 3.5 | 0.0 | — | 0.0 | 0.9169 | 0.0 | 6/6 |
| 1000 | scripted:normal | 0-0-6 | 0.0 | 8033.0 | 1002.0/1003.0 | 1.0 (2196) | 366.0 | 3.5 | 0.0 | — | 0.0 | 0.9562 | 0.0 | 6/6 |
| 2000 | scripted:normal | 0-0-6 | 0.0 | 8033.0 | 2002.0/2003.0 | 1.0 (1150) | 191.7 | 3.5 | 0.0 | — | 0.0 | 0.9777 | 0.0 | 6/6 |
| 4000 | scripted:normal | 0-0-6 | 0.0 | 8160.5 | 4002.0/4003.0 | 0.7756 (484) | 104.0 | 4.0 | 0.5 | 0.2652 | 0.141 | 0.9735 | 1039.5 | 6/6 |
| 20000 | scripted:normal | 0-0-6 | 0.0 | 8962.5 | 4603/4703 | 0.0 (0) | 98.5 | 6.5 | 2.0 | 0.2699 | 0.2369 | 0.9752 | 1221.75 | 6/6 |

### llama32

| Cap ms | Opp | W-D-L | Score | Survival med | Lat med/p90 ms | Timeout rate | Dec/m | Workers@4000 | Army max | Rej | Valid-dec | cost_ticks share | Think chars med | Verify |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 500 | scripted:normal | 0-0-6 | 0.0 | 8033.0 | 502.0/504.0 | 1.0 (4020) | 670.0 | 3.5 | 0.0 | — | 0.0 | 0.9169 | 0.0 | 6/6 |
| 1000 | scripted:normal | 0-0-6 | 0.0 | 8033.0 | 1002.0/1003.0 | 1.0 (2196) | 366.0 | 3.5 | 0.0 | — | 0.0 | 0.9562 | 0.0 | 6/6 |
| 2000 | scripted:normal | 0-0-6 | 0.0 | 8092.5 | 721.0/935.0 | 0.0334 (78) | 388.7 | 3.5 | 0.0 | 0.5828 | 0.3889 | 0.7879 | 0.0 | 6/6 |
| 4000 | scripted:normal | 0-0-6 | 0.0 | 8098.5 | 730.0/931.0 | 0.0382 (78) | 340.7 | 3.5 | 0.0 | 0.5721 | 0.3914 | 0.7601 | 0.0 | 6/6 |
| 20000 | scripted:normal | 0-0-6 | 0.0 | 8099.5 | 718.0/921.0 | 0.0 (0) | 343.3 | 3.5 | 0.0 | 0.57 | 0.3835 | 0.8027 | 0.0 | 6/6 |

## Stage B — best cell per model vs scripted:easy

### qwen35

| Cap ms | Opp | W-D-L | Score | Survival med | Lat med/p90 ms | Timeout rate | Dec/m | Workers@4000 | Army max | Rej | Valid-dec | cost_ticks share | Think chars med | Verify |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 4000 | scripted:easy | 0-0-6 | 0.0 | 8319.5 | 4002/4003.0 | 0.7711 (485) | 104.8 | 4.0 | 0.0 | 0.0074 | 0.213 | 0.9864 | 95.75 | 6/6 |

### gemma

| Cap ms | Opp | W-D-L | Score | Survival med | Lat med/p90 ms | Timeout rate | Dec/m | Workers@4000 | Army max | Rej | Valid-dec | cost_ticks share | Think chars med | Verify |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 20000 | scripted:easy | 0-0-6 | 0.0 | 9309.5 | 4577.5/4651.5 | 0.0 (0) | 109.3 | 5.0 | 1.0 | 0.3258 | 0.2165 | 0.9778 | 1204.25 | 6/6 |

### llama32

| Cap ms | Opp | W-D-L | Score | Survival med | Lat med/p90 ms | Timeout rate | Dec/m | Workers@4000 | Army max | Rej | Valid-dec | cost_ticks share | Think chars med | Verify |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 20000 | scripted:easy | 0-0-6 | 0.0 | 8384.5 | 711/930 | 0.0 (0) | 331.8 | 4.0 | 0.0 | 0.5377 | 0.4244 | 0.7295 | 0.0 | 6/6 |

## Stage C — overall best vs scripted:hard

### gemma

| Cap ms | Opp | W-D-L | Score | Survival med | Lat med/p90 ms | Timeout rate | Dec/m | Workers@4000 | Army max | Rej | Valid-dec | cost_ticks share | Think chars med | Verify |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 20000 | scripted:hard | 0-0-6 | 0.0 | 7873.0 | 4573/4658.0 | 0.0 (0) | 85.8 | 5.5 | 0.5 | 0.2919 | 0.2311 | 0.9754 | 1223.0 | 6/6 |

## Knee analysis (pre-registered: ≥90% of uncapped score at ≥40% median-latency cut)

```json
{
 "qwen35": {
  "uncapped_score": 0.0,
  "uncapped_survival_med": 8259.0,
  "uncapped_lat_med_ms": 4983,
  "score_degenerate": true,
  "knee_cap_score": 500,
  "knee_cap_survival": 500,
  "by_cap": {
   "500": {
    "score": 0.0,
    "survival_med": 8033.0,
    "lat_med_ms": 502.0,
    "lat_cut_frac": 0.899,
    "score_frac_of_uncapped": null,
    "survival_frac_of_uncapped": 0.973,
    "timeout_rate": 1.0
   },
   "1000": {
    "score": 0.0,
    "survival_med": 8033.0,
    "lat_med_ms": 1002.0,
    "lat_cut_frac": 0.799,
    "score_frac_of_uncapped": null,
    "survival_frac_of_uncapped": 0.973,
    "timeout_rate": 1.0
   },
   "2000": {
    "score": 0.0,
    "survival_med": 8033.0,
    "lat_med_ms": 2002.0,
    "lat_cut_frac": 0.598,
    "score_frac_of_uncapped": null,
    "survival_frac_of_uncapped": 0.973,
    "timeout_rate": 1.0
   },
   "4000": {
    "score": 0.0,
    "survival_med": 8268.5,
    "lat_med_ms": 4002,
    "lat_cut_frac": 0.197,
    "score_frac_of_uncapped": null,
    "survival_frac_of_uncapped": 1.001,
    "timeout_rate": 0.6683
   },
   "20000": {
    "score": 0.0,
    "survival_med": 8259.0,
    "lat_med_ms": 4983,
    "lat_cut_frac": 0.0,
    "score_frac_of_uncapped": null,
    "survival_frac_of_uncapped": 1.0,
    "timeout_rate": 0.0
   }
  }
 },
 "gemma": {
  "uncapped_score": 0.0,
  "uncapped_survival_med": 8962.5,
  "uncapped_lat_med_ms": 4603,
  "score_degenerate": true,
  "knee_cap_score": 500,
  "knee_cap_survival": null,
  "by_cap": {
   "500": {
    "score": 0.0,
    "survival_med": 8033.0,
    "lat_med_ms": 502.0,
    "lat_cut_frac": 0.891,
    "score_frac_of_uncapped": null,
    "survival_frac_of_uncapped": 0.896,
    "timeout_rate": 1.0
   },
   "1000": {
    "score": 0.0,
    "survival_med": 8033.0,
    "lat_med_ms": 1002.0,
    "lat_cut_frac": 0.782,
    "score_frac_of_uncapped": null,
    "survival_frac_of_uncapped": 0.896,
    "timeout_rate": 1.0
   },
   "2000": {
    "score": 0.0,
    "survival_med": 8033.0,
    "lat_med_ms": 2002.0,
    "lat_cut_frac": 0.565,
    "score_frac_of_uncapped": null,
    "survival_frac_of_uncapped": 0.896,
    "timeout_rate": 1.0
   },
   "4000": {
    "score": 0.0,
    "survival_med": 8160.5,
    "lat_med_ms": 4002.0,
    "lat_cut_frac": 0.131,
    "score_frac_of_uncapped": null,
    "survival_frac_of_uncapped": 0.911,
    "timeout_rate": 0.7756
   },
   "20000": {
    "score": 0.0,
    "survival_med": 8962.5,
    "lat_med_ms": 4603,
    "lat_cut_frac": 0.0,
    "score_frac_of_uncapped": null,
    "survival_frac_of_uncapped": 1.0,
    "timeout_rate": 0.0
   }
  }
 },
 "llama32": {
  "uncapped_score": 0.0,
  "uncapped_survival_med": 8099.5,
  "uncapped_lat_med_ms": 718.0,
  "score_degenerate": true,
  "knee_cap_score": null,
  "knee_cap_survival": null,
  "by_cap": {
   "500": {
    "score": 0.0,
    "survival_med": 8033.0,
    "lat_med_ms": 502.0,
    "lat_cut_frac": 0.301,
    "score_frac_of_uncapped": null,
    "survival_frac_of_uncapped": 0.992,
    "timeout_rate": 1.0
   },
   "1000": {
    "score": 0.0,
    "survival_med": 8033.0,
    "lat_med_ms": 1002.0,
    "lat_cut_frac": -0.396,
    "score_frac_of_uncapped": null,
    "survival_frac_of_uncapped": 0.992,
    "timeout_rate": 1.0
   },
   "2000": {
    "score": 0.0,
    "survival_med": 8092.5,
    "lat_med_ms": 721.0,
    "lat_cut_frac": -0.004,
    "score_frac_of_uncapped": null,
    "survival_frac_of_uncapped": 0.999,
    "timeout_rate": 0.0334
   },
   "4000": {
    "score": 0.0,
    "survival_med": 8098.5,
    "lat_med_ms": 730.0,
    "lat_cut_frac": -0.017,
    "score_frac_of_uncapped": null,
    "survival_frac_of_uncapped": 1.0,
    "timeout_rate": 0.0382
   },
   "20000": {
    "score": 0.0,
    "survival_med": 8099.5,
    "lat_med_ms": 718.0,
    "lat_cut_frac": 0.0,
    "score_frac_of_uncapped": null,
    "survival_frac_of_uncapped": 1.0,
    "timeout_rate": 0.0
   }
  }
 }
}
```

## Stage A selection (score, then survival, workers@4000, army_max)

```json
{
 "qwen35": {
  "best": "wide3-wide3-qwen35-cap4000",
  "ranking": [
   "wide3-wide3-qwen35-cap1000",
   "wide3-wide3-qwen35-cap2000",
   "wide3-wide3-qwen35-cap500",
   "wide3-wide3-qwen35-capuncapped",
   "wide3-wide3-qwen35-cap4000"
  ]
 },
 "gemma": {
  "best": "wide3-wide3-gemma-capuncapped",
  "ranking": [
   "wide3-wide3-gemma-cap1000",
   "wide3-wide3-gemma-cap2000",
   "wide3-wide3-gemma-cap500",
   "wide3-wide3-gemma-cap4000",
   "wide3-wide3-gemma-capuncapped"
  ]
 },
 "llama32": {
  "best": "wide3-wide3-llama32-capuncapped",
  "ranking": [
   "wide3-wide3-llama32-cap1000",
   "wide3-wide3-llama32-cap500",
   "wide3-wide3-llama32-cap2000",
   "wide3-wide3-llama32-cap4000",
   "wide3-wide3-llama32-capuncapped"
  ]
 },
 "overall": {
  "best": "wide3-wide3-gemma-capuncapped"
 }
}
```

## Unverified matches (listed, never counted)

- none
