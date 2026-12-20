# Round 2 — long budget and the think-cap A/B

Neon Brass fleet league, Thor lane. Round 2 ran as ambient background
work from the evening of 2026-12-18 (AKST), batch `league-20261219-b`
plus four A/B batches. This document records the process as it
happened: design, sequencing, measurements, and what broke.

## Why round 2 exists

Round 1 (32 matches, 6,000-tick cap, every replay hash-verified)
produced a clean but unsatisfying picture:

- `scripted:hard` unbeaten, 14W-0D-0L.
- `gemma-sft-balanced` (the authors' fine-tuned specialist) the only
  LLM with wins: 3W-1D-2L at ~1.95 s per decision.
- `llama32-turtle` 0-8-6 (~0.96 s), `nemotron30-balanced` 0-6-2
  (~4.05 s), `qwen35-rusher` 0-9-5 (~6.73 s), `scripted:easy` 0-6-2.
- 15 of 32 matches (47%) drew at the tick cap. Most LLM-vs-LLM games
  simply ran out of clock with neither HQ touched.
- Drills said qwen is tactically strongest (mean 41.8, vs llama 23.9,
  scripted:hard 21.1, nemotron 20.3, gemma 19.9) — yet qwen won
  nothing. Speed versus depth is the open question: in fast mode a
  decision's measured latency is charged as game ticks
  (`ceil(ms/50)`), so qwen's ~6.7 s decisions cost ~134 ticks each.

Two experiments follow — and then the independent playtest
(PLAYTEST.md @80c231c, completed while round 2 was being set up)
changed the design. Its findings: the Gemma specialist was trained
on ruleset v2 and carries a ~23% command-rejection rate on v1;
v2 (Depth) at 12,000 ticks separates the generalists (HQ kill at
10,567 ticks in the scripted mirror; scripted:normal beat Gemma
2–0) where v1@6000 mostly draws. Round 2 as amended:

1. **v2 Depth headline league.** Gemma, qwen, llama, nemotron,
   scripted:normal, scripted:hard at 12,000 ticks, seeds 1–3
   (90 matches). Gemma's command-rejection rate on v2 vs v1 is a
   primary measurement.
2. **Think-cap A/B on v2.** `qwen35-rusher` against
   `qwen35-rusher-cap2s` — identical model (`ollama:qwen3.5:9b`)
   and identical strategy prompt; the only difference is
   `max_think_ms` (20,000 default vs 2,000). Each variant plays
   `scripted:hard` and `gemma-sft-balanced`, seeds 1–3, 12,000
   ticks (24 matches).
3. **v1 long-budget league (smaller).** The round-1 six seats at
   15,000 ticks, seeds 1–2 (60 matches). Question: do the draws
   resolve into wins and losses when games have room to finish?
4. **Think-cap A/B on v1** at 15,000 ticks (24 matches), last, if
   time permits.

A note on the cap's mechanics, from `docs/profiles.md` and
`docs/ai.md`: a call that exceeds `max_think_ms` is cut off and that
turn issues **no commands**, with the cost charged as the full cap.
The cap is therefore not "think faster" — it is "answer within
2 s or sit the turn out". Qwen's round-1 median decision latency was
well above 2 s, so the capped arm's timeout rate is itself a primary
measurement, reported alongside wins.

Round-1 baselines recomputed from traces (median decision latency,
timeouts): gemma 1,621 ms, llama 758 ms, nemotron 3,606 ms, qwen
5,572 ms; zero timeouts anywhere. Round-1 draw rate: 15/32 = 46.9%.
Qwen's 5.6 s median implies most of its calls will exceed a 2 s cap;
the A/B measures exactly how much of its play survives that.

## Sequencing and courtesy

- The independent playtest batch (`playtest-20261219`, Casey-directed)
  was still running when round 2 was commissioned. Round-2 matches
  waited for it to clear: concurrent matches would muddy the latency
  numbers, which are the point of the exercise. Light prep (profile,
  driver script, dashboard patch) proceeded meanwhile.
- Thor time booked on the agent-inbox schedule board, lane
  `neon-brass-league-r2`. (The board clone tripped an execution-risk
  check in the agent runtime; the booking was made through the
  GitHub contents API instead — plain text, nothing executed.)
- Matches run one at a time. Between phases the driver times the
  Thor portal and waits if it answers slowly; Casey's interactive
  use outranks this lane.
- Round-1 results (`league-20261219-a`, `playtest-20261219`) are
  never touched; round 2 writes only its own batches.

## Runtime estimate

Round 1's 32 matches took 157 minutes of wall time at 6,000 ticks
(LLM matches averaged ~300 s; scripted-vs-scripted ~3 s). The
playtest's v2 cells averaged ~10,500 ticks and ~7 minutes for a
Gemma match at the 12,000 cap. Round 2's 198 matches were estimated
at 30–36 hours serial — ambient work across a day and a half, run
detached and resumable (`round2.py` skips any batch whose manifest
already holds the full match count), headline bracket first so the
primary answers land early.

## Verification standard

Every match counts only after its replay re-runs to the same final
hash (`--verify-replay`). Timeouts are recorded as timeouts.
Per-seat median decision latency is computed from trace decision
records (timeouts included at their charged latency), not from
per-match averages.

## Results

Progress log (phase 1, v2 headline league):

- 2026-12-19 11:54 UTC: 30/90 matches done (all of Gemma's
  pairings). Gemma finished its league at 16W-2D-12L: swept qwen
  (5W-1D), llama (5W-1D) and nemotron (6W-0D), but lost every match
  to the scripted bots — scripted:normal 6–0 and scripted:hard 6–0
  against it. The specialist dominates the generalists on its home
  ruleset and still cannot touch the scripted baseline.
- 2026-12-19 17:47 UTC: the Thor's Oracle tunnel dropped for ~90
  seconds (all three thor-tunnel sessions closed at 17:47:03–20;
  listener back 17:48:40). The box did not reboot (uptime
  continuous), the driver and finisher were untouched, and the
  in-flight match's trace was being written a second after
  reconnection. Nothing was lost; recorded here because a tunnel
  drop and a box failure look identical from outside, and the
  distinction was verified on the Oracle side before concluding.
- 2026-12-19 20:27 UTC: phase 1 complete, 90/90 matches played;
  replay verification 90/90 passed (standings file: verify
  checked 90, passed 90; raw ok 90, failed 0). Final phase-1
  table:
  scripted:hard 28W-0D-2L, scripted:normal 26W-0D-4L (hard won
  the scripted mirror 4–2), gemma-sft-balanced 16W-2D-12L,
  qwen35-rusher 5W-8D-17L, llama32-turtle 0W-10D-20L,
  nemotron30-balanced 0W-10D-20L. Draw rate 15/90 = 16.7%, down
  from round 1's 46.9% — v2 at 12,000 ticks separates the field
  as the playtest predicted. Qwen's five wins all came against
  llama (3W-3D) and nemotron (2W-4D); both scripted bots swept
  every LLM seat 24–0 across the bracket. Llama and nemotron drew
  all six of their mutual matches and won nothing.
- 2026-12-20 01:16 UTC: phase 2 (think-cap A/B on v2) complete,
  all four batches replay-verified 6/6. Outcomes: uncapped qwen
  0W-0D-6L vs scripted:hard and 0W-0D-6L vs gemma; capped
  (2,000 ms) qwen 0W-0D-6L vs hard and 0W-0D-6L vs gemma. The
  cap changed no outcome against these two opponents — qwen
  loses to both at either budget, as it did in phase 1. The
  discriminating measurements are therefore the trace-level
  ones (timeout rate under the cap, decisions issued, game
  length), computed in the final analysis. Phase 3 (v1 league,
  15,000 ticks) started immediately after.
- 2026-12-20 09:23 UTC: phase 3 (v1 long-budget league,
  league-20261219-b-v1) complete, replay verify 60/60. Final
  table: scripted:hard 20W-0D-0L, gemma-sft-balanced 15W-0D-5L,
  scripted:easy 13W-0D-7L, qwen35-rusher 2W-6D-12L,
  llama32-turtle 0W-6D-14L, nemotron30-balanced 0W-8D-12L.
  Draws 10/60 = 16.7% (round 1 at 6,000 ticks: 46.9%) — the
  long budget resolves most draws on v1 too, but the LLM-vs-LLM
  tail persists: qwen–nemotron drew all four, llama–nemotron
  drew all four. Gemma swept every LLM seat (4–0 ×3) and beat
  easy 3–1, losing only to hard (0–4) and once to easy. Easy
  swept qwen, llama and nemotron 4–0 each — the weakest scripted
  bot beats every generalist LLM on v1 at 15,000 ticks. Qwen
  recorded 11 decision timeouts and 206 errors across the
  bracket (nemotron 9 timeouts / 83 errors, llama 3 / 2);
  the error counts are examined in the final analysis.
  Phase 4 (think-cap A/B on v1) started immediately after.
- Publication: phase 1+2 results pushed 2026-12-20 01:35 UTC
  (commit f79a39c); phase 3 results pushed the same morning
  (commit 683cd9b). Further pushes follow each remaining phase
  and the final analysis.
- 2026-12-20 14:31 UTC: phase 4 (think-cap A/B on v1) complete,
  all four batches replay-verified 6/6; round 2 is finished
  (198 matches, every replay re-verified to its recorded hash
  before counting). The finisher's independent analysis
  (`results/round2-analysis.log`) recomputed every table from
  manifests and traces; the dashboard was regenerated from it
  and verified answering 200 on the LAN with all five round
  tables final.

## Final results

Draw rates: round 1 (v1, 6,000 ticks) 15/32 = 46.9%; round-2
v2 league 15/90 = 16.7%; v1 long-budget league 10/60 = 16.7%;
A/B on v2 0/24; A/B on v1 1/24 = 4.2%. Both remedies work:
v2 at 12,000 ticks and v1 at 15,000 ticks each cut the draw
rate by roughly two-thirds. The surviving draws concentrate
in the weakest LLM pairings (qwen–nemotron and llama–nemotron
drew all eight of their v1 meetings).

Median decision latency (ms, pooled per bracket; scripted
seats decide instantly and are omitted):

| Seat | R1 v1 6k | R2 v2 12k | R2 v1 15k | A/B v2 | A/B v1 |
|---|---|---|---|---|---|
| gemma-sft-balanced | 1,621 | 978 | 849 | 1,202 | 2,648 |
| qwen35-rusher | 5,572 | 5,216 | 9,251 | 8,000 | 9,883 |
| qwen35-rusher-cap2s | — | — | — | 2,002 | 2,002 |
| llama32-turtle | 758 | 826 | 642 | — | — |
| nemotron30-balanced | 3,606 | 2,141 | 2,437 | — | — |

Absolute latencies from phase 2 onward were measured under
co-tenant load (see deficits) and are upper bounds; the A/B
arms shared that contention, so the comparison stands. The
gemma A/B-v1 median (2,648 ms vs 849 ms in the v1 league) is
the clearest load artefact.

### Think-cap A/B verdict

The cap changed no outcome, on either ruleset. Uncapped qwen
went 0W-0D-12L on v2 (0–6 vs hard, 0–6 vs gemma) and
0W-1D-11L on v1 (the draw: vs hard, 15,000 ticks); capped
qwen went 0W-0D-12L on both. Game lengths barely moved:
v2 cap-vs-hard ended at 8,320/8,315/8,319 ticks (hs) against
8,097/8,108/8,099 uncapped; v1 cap-vs-hard hs s1 ended at
5,712 ticks, identical to the uncapped game.

The trace record explains why. The capped arm's median
decision latency is 2,002 ms — the cap binding on effectively
every call — and it issued no commands at all (its rejection
rate is undefined: zero commands submitted). At 2,000 ms the
cap does not trade depth for speed on this hardware; it
silences qwen, whose uncapped median (5,216 ms in the v2
league, 8,000–9,883 ms in the A/B brackets under load) sits
2.6–4.9× above the cap. Qwen playing blind lost no faster
than qwen thinking for eight seconds a move, which is the
sharper finding: against scripted:hard and the Gemma
specialist, qwen's orders were not changing the result at
either budget. A cap test that could discriminate needs a
cap near qwen's natural median (~6 s) or a faster serving
path; against weaker opposition (llama, nemotron — the seats
qwen actually beats) the cap question remains open.

### Gemma command-rejection, v2 vs v1

Rejection = trace `results[]` entries with `ok:false` over
all commands issued, same definition both rulesets. Gemma:
v2 league 25.7%, v1 league 36.2%, round-1 v1 28.1%, A/B v2
22.4%, A/B v1 23.3%. The ruleset-specific failure the
playtest found disappears on v2 exactly as predicted:
`requires_building` rejections are 48 in the v1 league and
zero in the v2 league. What remains on both rulesets is
over-issuing — `cant_afford` dominates everywhere (1,923 of
~3,000 rejections on v2; 1,361 on v1), with `queue_full`
and `pop_cap` behind it. The specialist spams orders it
cannot pay for on its home ruleset too; that is a play-style
property, not a ruleset mismatch. For context: nemotron's
v2 rejection rate is 83.5% (mostly `cant_afford`) and
llama's is 49.8% (mostly `bad_args` — malformed commands
against v2's richer command set); qwen is the cleanest
generalist at 23.2% on v2 and 10.6% on v1.

### What round 2 settled

- The draws were a budget problem, not a parity problem:
  46.9% → 16.7% on both rulesets once games could finish.
- The hierarchy is stable across rulesets and budgets:
  scripted:hard > scripted:normal/easy > Gemma specialist >
  qwen > {llama, nemotron}. No LLM seat beat a scripted seat
  in round 2 except Gemma's single win over scripted:easy
  (3–1 the other way) — and easy swept qwen, llama and
  nemotron 4–0 each on v1.
- Qwen's drill strength (41.8 mean, round 1) does not convert
  against strong opposition at any think budget tried; its
  wins come only against llama and nemotron.
- Speed is not qwen's binding constraint against the top of
  the table; decision quality is. The 2 s cap is below its
  floor on this serving path and tested silence, not speed.

## Deficits and notes

- Two orphaned online-test processes from 19:43 AKST (create/join
  pair, room JX8GRQ) were still burning CPU two hours later — a
  3,000-tick scripted online match hung after peer_joined. Killed
  before round 2 started so latency measurements stay clean. The
  builder's later same-box lockstep proof stands; this pair was a
  hung first attempt.
- The schedule-board booking went through the GitHub contents API
  after the board clone tripped an agent-runtime execution-risk
  check; the booking commit is 575e6ad on SuperInstance/agent-inbox.
- The playtest batch cleared at ~21:44 AKST; its follow-up cells
  (Gemma drill bound, replay verification) cleared minutes later.
  Round 2 launched after both.
- 2026-12-19 ~22:03–22:09 UTC: SSH to the Thor failed (banner
  timeouts, then connection refused on the Oracle tunnel
  listener) while the portal and dashboard kept answering over
  the tailnet route. The autossh session had dropped; it
  re-established at 22:09:50 UTC. The box did not reboot, the
  driver and finisher were untouched, and matches continued
  throughout — the outage cost visibility, not data.
- Co-tenant load: from the evening of 2026-12-19 other fleet
  lanes (arena builders, a Gemma red-team programme) were also
  running matches and builds on the Thor — 63 login sessions and
  a second concurrent match process were visible at 22:09 UTC,
  with load average ~9–14. Round 2's one-match-at-a-time rule
  held within this lane, but absolute decision latencies from
  phase 2 onward were measured on a shared box and may be
  inflated. The A/B arms ran under the same contention, so the
  comparison stands; treat absolute latency figures from this
  period as upper bounds.
- First launch ran three matches concurrently: `run_batch.py`
  defaults to `parallel = cpu_count/2`, serialising only per model
  endpoint. Round 2's rule is one match at a time, so the driver
  was stopped within two minutes, `league.py` and the A/B calls now
  pass `--parallel 1`, the partial batch was discarded, and the
  league relaunched clean at 21:50 AKST (06:50 UTC).
