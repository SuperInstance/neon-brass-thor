# Wave 5 verdict — coaching uplift + new drills

Run 2026-12-24 03:33–11:40 UTC on the Thor, serial, one match at a time.
60 coaching matches counted, 60/60 replay-verified; 100 drill runs
(10 seats × 2 drills × 5 seeds), all replay-verified (`--verify`).
Design: `docs/wide/wide5-design.md`. Cells: `docs/wide/wide5-results.md` +
`results/wide5-standings.json`. Highlights: `wide5-economy-army-curves.png`,
`wide5-best-frame.png` (trace-rendered), `wide5-drill-scorecard.png`,
`wide5-dashboard-ipad.png`. Dashboard Wave 5 round live (60 matches).

Mechanism: profiles cannot carry an orders list, so each batch was generated
with `profiles.py league --dry-run` and the controller config in `batch.json`
was set to `mode: "coached"` with `orders: [{tick, text}]` at ticks
2500/3500/4500 (docs/orders.md headless route; smoke-verified in trace
`prompt_meta.order` before counted matches). Both subjects carried the
wide-balanced strategy text unchanged; uncoached twins re-ran fresh in-window.

## Q1 — coaching

| subject / cell | W-D-L | surv med | workers@4000 | mil train ok | army_max med | rej | valid | compliance |
|---|---|---|---|---|---|---|---|---|
| sft1 twin | 0-0-6 | 8556 | 11.0 | 5 (1/6) | 0 | 0.132 | 0.793 | pseudo mil 0.111 |
| sft1 mil | 0-0-6 | 8222 | 10.0 | 14 (1/6) | 0 | 0.115 | 0.845 | 0.278 |
| sft1 eco | 0-0-6 | 8029 | 12.5 | 5 (1/6) | 0 | 0.111 | 0.846 | 1.0 |
| sft1 comb | 0-0-6 | 8179 | 10.5 | 0 (0/6) | 0 | 0.105 | 0.847 | 1.0 |
| sft1 mil vs easy | 0-0-6 | 8478 | 11.0 | 0 (0/6) | 0 | 0.091 | 0.872 | 0.167 |
| v2f twin | 0-0-6 | 9218 | 17.0 | 182 (6/6) | 9.0 | 0.289 | 0.737 | pseudo mil 0.944 |
| v2f mil | 0-0-6 | **10648** | 18.0 | **315 (6/6)** | **14.0** | 0.263 | 0.750 | 0.722 |
| v2f eco | 0-0-6 | 9781 | 17.0 | 187 (6/6) | 13.5 | 0.284 | 0.728 | 1.0 |
| v2f comb | 0-0-6 | 10338 | 16.0 | 279 (6/6) | **15.0** | 0.289 | 0.730 | 1.0 |
| v2f mil vs easy | **0-5-1** | **12000** | 18.0 | 304 (6/6) | 15.5 | 0.260 | 0.747 | 0.889 |

**Coaching amplifies a converter; it does not create conversion.**

- **sft1: clean negative on the headline question.** Coach orders did not
  supply the military conversion SFT missed. Pre-registered mil gate
  (military train in ≥3/6, army_max med ≥3) failed: 1/6, army_max med 0 in
  every cell including vs easy (0/6). Compliance 0.278 vs twin
  pseudo-compliance 0.111 — orders are heard weakly, not executed as army
  production. What coaching did move: valid rate 0.793 → 0.845–0.847,
  rejection down, eco workers@4000 11.0 → 12.5. Survival fell in all
  coached cells (−334 to −527). No first-military-unit frame exists to
  show; army stayed at median 0.
- **v2f: measurable uplift, no wins vs normal.** Mil coach: survival
  +1,430 ticks (+15.5%), army_max med 9 → 14, accepted military train
  orders 182 → 315. Comb: +1,120 survival, army_max 15. Eco: +563,
  workers@4000 flat at 17 (already overshooting; cant_afford share of
  rejections stayed ~0.62–0.66 in all v2f cells — economy-discipline
  orders did not dent resource-blind ordering). Best script (mil) vs easy:
  0-5-1, score 0.417, survival at the 12,000 cap — the programme's best
  easy-opponent score, still winless.
- Compliance caveat: eco/comb compliance 1.0 is gather-dominated and the
  twin pseudo-compliance is also 1.0 — that metric does not discriminate
  for economy intent. Mil compliance discriminates for sft1 (0.278 vs
  0.111 pseudo) but not v2f (0.722 vs 0.944 pseudo — v2f already does
  military intent uncoached; the uplift is in volume/timing, not intent
  presence).

## Q2 — new drills

Authored v2 drills (canonical `docs/wide/wide5-drills/`; runtime copies in
the game repo on Thor only): `defend_the_expansion` (rotate army to a
raided depot expansion; protect depot+workers) and `counter_harassment`
(gather 350 through two harassment waves). Calibration: defend idle 0 /
scripted:normal 47 / naive 87; counter idle 4 / scripted:normal 7 /
naive 58.

| seat | defend | counter | mean |
|---|---|---|---|
| v2g | 33.2 (2/5) | 60.4 (3/5) | **46.8** |
| scripted:easy | 84.6 (5/5) | 4.0 (0/5) | 44.3 |
| v2f | 0.0 (0/5) | 77.6 (5/5) | 38.8 |
| scripted:normal | 47.0 (2/5) | 7.0 (0/5) | 27.0 |
| scripted:hard | 40.6 (2/5) | 7.0 (0/5) | 23.8 |
| gemma3-base | 21.6 (1/5) | 18.0 (1/5) | 19.8 |
| sft1 | 17.6 (1/5) | 10.4 (0/5) | 14.0 |
| qwen35 | 0.0 | 3.6 | 1.8 |
| nemotron30 | 0.0 | 2.4 | 1.2 |
| llama32 | 0.0 | 1.8 | 0.9 |

**Discrimination verdict: yes, better than the existing four — with a
split personality.** The existing four (seeds 1–3) ranked qwen35 first
(mean 41.8, retreat_wounded 91.3) and Gemma worst-in-class (19.9), i.e.
anti-correlated with league strength. The new pair ranks the Gemma family
top among LLMs (v2g 46.8, v2f 38.8) and the non-converters at the floor
(≤1.8); Spearman(new-drill mean, Wave 1 league survival vs normal,
6 LLM seats) = **0.60** (counter alone 0.54, defend alone 0.34).
Spread is wide (defend 0–84.6, counter 1.8–77.6). Caveats: defend is
scripted-easy's drill (84.6, 5/5 — its army happens to rotate) and v2f
scores 0 there while winning counter 5/5, so the pair discriminates
*which* skill, not a single ladder; counter is near-binary (Gemma family
passes, everyone else floors).

## Cloudflare candidates (flagged, nothing built)

Coached-vs-twin curves + per-script table as a public plane panel;
drill scorecard as a public drill page; v2f mil-vs-easy draw replay in R2.

## Deficits

n=6/cell, zero score variance vs normal; compliance intent windows are
coarse (600 ticks, gather-dominated for eco/comb); eco/comb compliance
does not beat twin pseudo-compliance; drill field profiles carry
wide-balanced strategy text into drills (ORDERS block after SCENARIO
block); nemotron30 warm-up 500'd once (drills still ran, 10/10 verified);
best frame trace-rendered, not game-rendered; scenario JSONs live in the
game clone on Thor (canonical copies pushed here, game repo untouched);
metrics script needed two quote fixes mid-wave (standings unaffected,
recomputed).
