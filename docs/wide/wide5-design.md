# Wave 5 design — coaching uplift + new drills (pre-registered before counted matches)

Lane neon-brass-wide, Thor, booked 2026-12-24 03:25 UTC (~12h, check-by 05:25).
Design on: Wave 2 doctrine text moves behaviour, numeric targets do not;
Wave 3 think-off is the latency lever; Wave 4 SFT transferred format+economy
to gemma3:4b but zero military units in 24 matches.

## Q1 coaching
Subjects: wide-gemma-v2f (ollama neon-brass-gemma-v2f, think-off lite default,
no think key) and wide4-gemma3-sft1 (ollama wide4-gemma3-sft1). Both carry the
wide-balanced strategy text unchanged; coaching is the only variable.
Mechanism (docs/orders.md): profiles cannot carry an orders list, so the
runner generates each batch with profiles.py league --dry-run, then injects
into batch.json controller config: mode="coached", orders=[{tick,text}...]
(the documented headless route; MatchRunner reads config orders). Uncoached
twin cells are left byte-identical strategy-mode and re-run fresh in-window.
Conditions: v2@12000, seeds 1-3, both faction orders, vs scripted:normal
(2 subjects x 4 conditions x 6 = 48); best coached script per subject
(rank: score, survival med, army_max med, workers@4000 med) vs scripted:easy
(12). One match at a time, replay-verify before counting, portal courtesy
between cells, foreign-match overlap quarantine (>300s).

Coach scripts (identical both subjects, order text <=200 chars, ticks
2500/3500/4500; latest order persists in ORDERS block):
- mil: depot+infantry nonstop, stop workers / infantry+depot, hold /
  attack-move enemy hq at >=6 infantry else keep training.
- eco: 12 workers gathering, only affordable orders / brass check, replace
  workers / keep gathering, infantry only if brass>300.
- comb: depot+12 workers+infantry, affordable only / workers+infantry+depot /
  attack at >=6, keep gathering+training.
Exact texts in system/wide5_runner.py COACH dict (source of record).

Pre-registered expectations:
- mil on sft1 (headline): accepted military train orders >0 in >=3/6 matches
  and army_max med >=3, vs Wave 4 zero military in 24 and twin expected ~0.
  Compliance >=0.5 of injections.
- mil on v2f: army_max med up vs twin, first attack with larger army.
- eco: workers@4000 med up >=2 vs twin, cant_afford share of rejections down,
  rejection rate down.
- comb: both movements, best survival/score of the three scripts.
- Null that falsifies coaching: compliance at twin pseudo-compliance level
  (same intent windows measured on twin traces) and no metric movement.

Metrics per cell: W-D-L/score, survival med, workers@4000 med, accepted
military train orders (total + matches with >0), military train attempts,
army_max med, first-attack tick/army med, rejection rate, cant_afford share,
valid-decision rate, coach compliance (accepted intent-matching command
within 600 ticks after each injection; twin pseudo-compliance as baseline),
median worker/army curves by 500-tick bins. system/wide5_metrics.py.

Order: sft1 block first (sharpest test; interim push), then v2f, then easy,
then drills.

## Q2 drills
New v2 drills (canonical JSON docs/wide/wide5-drills/, runtime copy in game
repo game/data/scenarios/ on Thor only, not pushed to the game repo):
- defend_the_expansion: rotate 3 infantry+tank from HQ to eastern depot
  expansion vs 6 infantry raid; protect depot+workers, destroy raiders,
  2000 ticks. Calibration seeds1-5: idle 0.0, scripted:normal 47.0,
  naive 87.0.
- counter_harassment: gather 350 with 6 workers, 5 infantry vs two
  harassment waves (3 east @100, 2 north-east @650), 3000 ticks.
  Calibration: idle 4.0, scripted:normal 7.0, naive 57.8.
  (raider unit type is rejected by scenario validator; harassers infantry.)
Field: v2f, v2g (wide-gemma), qwen35, llama32, nemotron30, gemma3-base,
wide4-gemma3-sft1, scripted:easy/normal/hard; 5 seeds each drill, replay
--verify, serial. Discrimination: score spread/IQR, win counts, Spearman
vs Wave 1 league survival, compared with existing four drills
(results/drills/, seeds1-3, v1) where Gemma scored worst-in-class.
