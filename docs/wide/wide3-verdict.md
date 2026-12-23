# Wave 3 — think-cap Pareto verdict

Run 2026-12-23 03:51Z to 19:08Z on the Thor, serial, one match at a
time. 114 matches counted (Stage A 90 + Stage B 18 + Stage C 6), every
one replay-verified (114/114; unverified list empty). Design and
deviations: `docs/wide-experiments.md` §5.1. Cell tables and knee
analysis: `docs/wide/wide3-results.md` + `results/wide3-standings.json`.
Highlights: `docs/wide/wide3-pareto.png` (headline),
`docs/wide/wide3-best-frame.png`, `docs/wide/wide3-dashboard-ipad.png`.

## Answer

**No interior knee. The latency/score frontier is a cliff, not a
curve — because `max_think_ms` aborts the whole decision call, and a
binding cap is an empty decision, not a shallower one.** All 19 cells
finished 0-0-6 (score 0.0 vs normal, easy and hard alike), so the
pre-registered score knee (≥90% of uncapped score at ≥40% latency cut)
is degenerate for every model: uncapped score is 0. The survival
variant and the capability metrics (timeout rate, valid-decision rate,
workers@4000, army) give the honest read per model:

- **qwen35 — capping hurts, then annihilates.** Uncapped: 4983 ms
  median, valid-decision 0.879, survival 8259, workers@4000 4.0,
  army_max 0. Cap 4000: timeout rate 0.668, valid-decision 0.297,
  survival 8268.5 (the completed third of decisions carries the same
  non-economy). Caps ≤2000: timeout rate exactly 1.0, zero commands,
  survival 8033 at every cap — scripted:normal's kill clock against an
  inert seat. Decision frequency rose 68.8 → 670/match and converted
  nothing: the economy failure is not latency-bound. Formal survival
  knee at cap 500 (97.3% survival, 90% latency cut) is the degenerate
  corner — survival retained because the opponent's clock, not the
  seat, sets it.
- **gemma v2g think-ON — thinking is the cost, caps are the cliff.**
  Uncapped think-on: 4603 ms median (vs 990 ms think-off Wave 1,
  969 ms v2f think-off), thinking-chars median 1222, valid-decision
  0.237 (vs 0.78 think-off), workers@4000 6.5 (vs 13.5 v2g think-off,
  18 v2f), army_max 2.0, survival 8962.5 — the best survival of the
  wave, still 0-0-6, and 0-0-6 vs easy (9309.5) and hard (7873).
  Cap 4000: timeout 0.776, valid 0.141, survival 8160.5. Caps ≤2000:
  timeout 1.0, inert, survival 8033. No cap keeps ≥90% survival at
  ≥40% latency cut (survival knee: none). Think-off v2f remains the
  cap→0 limit and it dominates every think-on cell on latency,
  validity and economy conversion — Wave 1's think-off ≥ think-on
  verdict strengthens: at equal strategy text, thinking buys survival
  ticks and nothing else.
- **llama32 — caps don't bind until they annihilate.** Uncapped
  718 ms median, valid 0.384, survival 8099.5, workers@4000 3.5,
  army 0. Caps 2000/4000 are non-binding as designed (721/730 ms,
  timeout ~0.03 tail, survival 8092.5/8098.5 — flat, recorded not
  forced). Cap 1000 and 500: timeout rate 1.0, inert, survival 8033.
  Cap 1000 is the anomaly that names the mechanism: uncapped only
  7.1% of decisions exceed 1000 ms, yet capped at 1000 every one of
  2196 decisions timed out (first_token_ms −1 throughout). An aborted
  call apparently keeps generating server-side and queues the next
  decision behind it, so once the cap binds at all, the queue
  saturates and it binds forever. The frontier's fast anchor has no
  knee either: flat, then cliff.

**Gating consequence.** No knee cap exists for any model, so per §5
gating each seat keeps its uncapped latency and Waves 4–5 must budget
for it — with the sharper form: budget for time-to-first-command, not
median latency. A cap below a model's completion time does not trade
depth for speed; it deletes the seat (and, via server-side queueing,
can delete a seat whose median is well under the cap). The only
latency lever that has ever worked in this programme is think-off
(v2f: 969 ms, workers@4000 18), which is a serving choice, not a cap.

## Serving-config adoption

`results/serving-config.md` recommendation was still pending
measurement at wave start; adopted exactly the measured Ollama q4_0
baseline with `think: true` explicit for Gemma (see §5.1). No conflict
with the cap sweep. Wave 1 traces show every seat ran think:false by
lite-seat default, so think-on Gemma cells are not serving-comparable
to Wave 1 wide-gemma; the uncapped think-on cell is its own baseline.

## Deficits

- The Wave 2 invalid-server-down heuristic (0 commands + errors)
  false-positived on qwen35 cap2000 three times (~2h box time);
  fixed to require non-timeout errors, attempt 1 recovered from
  quarantine with provenance in its standings file. Two identical
  quarantined attempts remain on the Thor, uncounted.
- Trace top-level `timed_out` undercounts (raw.timed_out is truth);
  metrics and runner fixed mid-wave, all cells recomputed.
- Game-rendered best frame unavailable: make_video.sh ffmpeg rejects
  `crf` here (exit 8, same as Wave 2); trace-rendered frame shipped,
  labelled. There was no LLM win to frame in any case.
- Score knee degenerate at n=6/cell with zero score variance
  everywhere; survival/validity carry the verdict.
- Monitor/watcher processes were SIGTERM'd by runtime drains
  repeatedly and relaunched; no cell lost or double-counted (runner
  state + per-cell done markers), pushes verified by readback.
- Cloudflare-plane candidates (flagged, nothing built): Pareto chart
  + verdict as a public "price of thinking time" page; best-cell
  (gemma uncapped vs hard) replay in R2; per-cap trait state if a
  public league follows.
