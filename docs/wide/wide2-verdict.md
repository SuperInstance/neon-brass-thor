# Wave 2 — strategy space verdict

Run 2026-12-22 06:47Z to 2026-12-23 03:38Z on the Thor, serial, one match
at a time. 180 matches counted (Stage A 108 + Stage B 36 + Stage C 36),
every one replay-verified (180/180; unverified list empty). Design and
deviations: `docs/wide-experiments.md` §4.1. Cell tables, main effects and
selection: `docs/wide/wide2-results.md` + `results/wide2-standings.json`.
Highlights: `docs/wide/wide2-economy-curves.png`,
`docs/wide/wide2-main-effects.png`, `docs/wide/wide2-best-frame.png`,
`docs/wide/wide2-dashboard-ipad.png`.

## Answer

**No strategy axis moved win rate against scripted:normal, because neither
model executed the axis it was given.** All 18 Stage-A cells finished 0-0-6.
The fidelity metrics are the result:

- **Economy floor — not executed by either model, in opposite directions.**
  v2f overshot every target: workers@4000 median 16.5–18.5 across targets
  6/10/14 (main effect of target 14 vs 6 on workers@4000: −0.33; the w6
  curves end *highest*, ~24 workers late). qwen35 never moved: workers@2000
  and @4000 = 4.0 (the starting count) in all 9 cells, targets 6/10/14
  alike. Strategy text does not rescue the non-converter.
- **Aggression timing — not executed.** v2f first-attacked at tick ~2973–3111
  with army 1.5–4.0 in every cell, thresholds 6/10/15 alike (main effect of
  threshold 15 vs 6 on first-attack tick: −7 ticks). qwen35 attacked in
  only 0–33% of matches per cell, late (tick 4754–7638) with whatever army
  existed. The do-not-attack-until clause had no measurable effect.
- **Unit mix — not executed.** Tank-leaning reruns (Stage B) produced tank
  share end 0.0 in all 4 cells (max share 0.0–0.19 transiently), same as
  infantry-only. Score stayed 0-0-6 in all 4; survival moved within noise
  (v2f best cell 10456 → 8893 tank; v2f worst 9149 → 9808 tank; qwen best
  8698 → 8957; qwen worst 8033 → 8275).
- **Survival main effects are small and non-monotone** (Stage A, mean of
  cell medians): v2f workers 14 vs 6: −482 ticks; army 15 vs 6: −121.
  qwen35 workers 14 vs 6: −179; army 15 vs 6: −261. Pooled score effect of
  every axis: exactly 0.0. These survival deltas are what unexecuted
  prompts do to a fixed behaviour, not strategy effects.
- **Best Stage-A cell** by the pre-registered rank (score, survival,
  workers@4000, army_max): v2f w6-a10 (0-0-6, survival 10456). Vs
  scripted:easy it went 0-1-5 (score 0.083, first non-loss of the wave);
  vs scripted:hard 0-0-6 (survival 9573). "Best" here is a survival-noise
  pick, not a strategy that worked — its workers@4000 was 18.5 against a
  target of 6.

## Define-bot doctrines (Stage C, v2f)

Doctrine text *did* change behaviour where axis numbers did not — but only
against scripted:easy, and only the timing-attack doctrine won a match:

| Bot | vs normal | vs easy | workers@4000 (normal/easy) | Rej | Valid-dec |
| --- | --- | --- | --- | --- | --- |
| economy-max | 0-0-6, surv 9450 | 0-3-3, score 0.25, surv 11957 | 18.0 / 17.0 | 0.34–0.37 | 0.68–0.71 |
| timing-attack | 0-0-6, surv 9816 | **1-0-5, score 0.167**, surv 12000 | 14.0 / 13.5 | 0.16–0.18 | 0.85–0.88 |
| harassment | 0-0-6, surv 9972 | 0-2-4, score 0.167, surv 11317 | 17.5 / 19.5 | 0.26–0.27 | 0.77–0.79 |

Timing-attack is the one profile whose text visibly bent the seat: workers
held near 14 instead of 18, rejection halved vs Stage-A v2f cells
(0.16–0.18 vs 0.28–0.37), valid-decision rate 0.85–0.88 vs 0.64–0.74, and
it produced the wave's only LLM win (vs easy, seed 1, suits order, replay
hash 0000000007041f359; frame in `wide2-best-frame.png`, trace-rendered —
make_video.sh failed on an ffmpeg `crf` option in this environment).
Against normal all three doctrines still lost every match: doctrine moves
behaviour and easy-opponent score, not normal-opponent outcomes.

## Gating consequence

Per §4 gating: no cell beat balanced by >1/12 pooled score against normal
(all zero), so **balanced stands**; Wave 3 should not adopt a Wave-2 cell.
The null is a finding about prompt-level strategy control on these seats:
numeric targets in strategy text are not control inputs for either model —
v2f's SFT behaviour (ramp to ~18 workers, attack ~tick 3000 with 2–4 units)
and qwen35's (never train workers, ~67 decisions/match at ~4.8 s) run
regardless. What did move behaviour was a whole-doctrine rewrite
(timing-attack), which is a Wave 5 coaching-shaped lever, not an axis knob.

## Deficits

- Game-rendered win frame unavailable: make_video.sh's ffmpeg step rejects
  `crf` here (exit 8); trace-rendered frame shipped instead, labelled.
- qwen35 army_max medians of 0.0 hide occasional armies (army at first
  attack up to 10.5 in cells where it attacked at all); attacked-fraction
  is the honest read.
- Survival "best cell" selection is noise-dominated at n=6/cell with zero
  score variance; Stage B inherited that pick by design.
- Monitor/push loop ran from the orchestrator side and was restarted after
  runtime drains; no cell was lost or double-counted (runner state +
  per-cell done markers), but two heartbeat bookings landed late.
- Cloudflare-plane candidates (flagged, nothing built): this verdict +
  economy-curve chart as a public "prompt strategy is not a control knob"
  page; timing-attack win replay in R2; per-cell fidelity table as trait
  state if a public league follows.
