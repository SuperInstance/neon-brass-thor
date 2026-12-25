# Wave 6 local — visiting-seat series results (no pay, Thor locals)

Run 2026-12-24 21:17 UTC – 2026-12-25 ~07:10 UTC, lane
neon-brass-wide6-local (Thor booked agent-inbox 4c3937b, heartbeats
617d574 / 49818d1 / 44112f7 / 10ff3e9 / a414f5a). Casey 2026-12-24:
local models instead of paying; HF downloads allowed; Orin OFF.
Design: docs/wide/wide6-local-design.md. Acquisition:
docs/wide/wide6-local-acquisition.md. No cloud spend, no keys,
`--allow-paid` never passed. One match at a time on the Thor,
replay-verify before counting, push per block via Oracle clone.
Wide batches are not plane-registered (exporter SEASON_REGISTRY
convention); dashboard round only.

**68 headless matches counted, 68/68 replay-verified, plus 2 cross-box
matches verified on both sides. No visiting seat beat scripted:normal.
Every full cell vs normal finished 0-0-6.** The ceiling holds at the top
of the local range: generalist scale/family still does not convert.
What changed is the shape of the null — see the r0 serving fix below.

## Bracket (v2 @12000, seeds 1–3 both faction orders = 6/cell, wide-balanced text)

| seat | opponent | W-D-L | score | surv med | workers@4000 | army_max med | mil_train_ok | valid | rej | lat med ms | dec | cmd |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| coder30b (Qwen3-Coder-30B-A3B :8001) | scripted:normal | 0-0-6 | 0.000 | 4400 | 4.0 | 0.0 | 0 | 0.757 | 0.442 | 6569 | 226 | 1514 |
| coder30b | gemma-v2f-nothink | 0-3-3 | 0.250 | 11450 | 4.0 | 0.0 | 0 | 0.812 | 0.427 | 5553 | 520 | 2909 |
| nemotron30 (nemotron-3-nano:30b Ollama) | scripted:normal | 0-0-6 | 0.000 | 8232 | 12.0 | 0.0 | 0 | 0.108 | 0.661 | 1821 | 1248 | 398 |
| nemotron30 | gemma-v2f-nothink | 0-3-3 | 0.250 | 12000 | 6.0 | 0.0 | 5 | 0.107 | 0.683 | 2052 | 1629 | 558 |
| hermes14 (Hermes-4-14B Q4_K_M) | scripted:normal | 0-0-6 | 0.000 | 8243 | 10.5 | 0.0 | 23 | 0.487 | 0.451 | 19173 | 152 | 525 |
| hermes14 | gemma-v2f-nothink | 0-5-1 | 0.417 | 12000 | 8.0 | 9.5 | 55 | 0.424 | 0.694 | 17944 | 224 | 866 |
| hermes14-r0 (reasoning off) | scripted:normal | 0-0-6 | 0.000 | 8321 | 9.5 | 2.5 | 46 | 0.519 | 0.529 | 17729 | 158 | 505 |
| glm47flash-r0 (GLM-4.7-Flash UD-Q4_K_XL) | scripted:normal | 0-0-6 | 0.000 | 8076 | 5.5 | 7.0 | 34 | 0.939 | 0.481 | 3761 | 588 | 2026 |
| gptoss20-r0 (gpt-oss-20b MXFP4) | scripted:normal | 0-0-6 | 0.000 | 8202 | 4.0 | 0.0 | 0 | 0.998 | 0.024 | 1046 | 1387 | 1456 |

Smoke400 vs scripted:easy (2 matches each, seed 1 both orders):
functiongemma valid 0.000 / 0 commands (native `<start_function_call>`
text never parsed as tool calls; looped to the 1024-token cap);
hermes14 valid 0.333 (promising, seated); gptoss20 valid 0.000 and
glm47flash valid 0.000 — both timed out at the 20 s think cap on the
first decision (reasoning despite `think: false` in the profile).

## The r0 serving fix (the one real finding)

The design said think-off serving, but the runner's llama-server line
did not enforce it. GLM-4.7-Flash and gpt-oss-20b reasoned through the
whole 20 s decision cap and emitted nothing; Hermes-4-14B decided at
~19 s median. Re-serving with `--reasoning off --reasoning-budget 0`
(wide6local_r0.py, same cells/gates, `-r0` batch ids) flipped both
smokes: glm47flash valid 0.000 → 0.909, lat 20000 → 3724 ms;
gptoss20 valid 0.000 → 1.000, lat 20000 → 1067 ms. Both then seated
vs normal and both still went 0-0-6. Hermes r0 barely moved
(lat 19173 → 17729 ms; its reasoning is in-band text, not a template
think block) and also went 0-0-6. **Serving was masking two seats;
unmasked, the outcome null is unchanged.** Any future arrival seat
must be served reasoning-off explicitly, not by profile flag alone.

## Reading per seat

- **gpt-oss-20b-r0 is the cleanest order-emitter ever seated here**
  (valid 0.998, rejection 0.024, lat 1046 ms, 1387 decisions) and it
  converted nothing: workers@4000 stayed 4.0, army 0, mil_train 0.
  Its 35 rejections are trivial (cant_afford 24, bad_args 4). Perfect
  syntax, no economy. This is the sharpest form yet of the census
  finding: validity is not conversion.
- **GLM-4.7-Flash-r0** is the most active converter of the arrivals
  (valid 0.939, army_max 7.0, mil_train 34, 2026 commands) but
  workers@4000 only 5.5 and rejection 0.481, dominated by
  cant_afford (797 of 975). It spends orders it cannot fund.
- **Hermes-4-14B** is the best visiting seat against v2f
  (0-5-1, army_max 9.5, mil_train 55, workers@4000 10.5 vs normal)
  at the worst cadence (~18–19 s/decision, 152–224 decisions/cell).
  Draws against v2f are survival, not parity — same reading as the
  Wave 6 ProArt mini-series. Against normal it still loses all six.
- **coder30b** emits fluently (valid 0.76–0.81) and dies fastest vs
  normal (surv 4400, workers 4.0, army 0, mil_train 0); vs v2f it
  draws half by surviving to near the cap. Fluency without economy.
- **nemotron30** is the inverse: valid 0.108 (most decisions empty or
  invalid) yet workers@4000 12.0 vs normal — the scripted-ish default
  economy carries it — and survives to the cap vs v2f (0-3-3).
  Economy without orders.
- **FunctionGemma-270M** never produced a parseable tool call in this
  harness. Not seated; a format adapter would be a different experiment.

No seat showed a win, so no bracket extension beyond the pre-registered
gates was run (hermes14 extended vs v2f on workers@4000 ≥ 10; glm/gptoss
r0 did not extend — score 0 and workers@4000 < 10).

## Cross-box split (ProArt plays/renders, Thor thinks)

Profile wide6-proart-thorcoder on the ProArt WSL client
(openai_compat Qwen3-Coder-30B, base_url http://192.168.0.78:8001/v1,
think false) vs Thor wide-gemma-v2f-nothink, LAN match server
ws://192.168.0.78:8799, speed 2, v2 @12000, no --allow-paid.
Both matches replay-verified on both sides, identical final hashes,
server agree:true, drops 0.

| tag | code | seed | ProArt faction | result (coder seat) | ticks | final hash | max wait ProArt/Thor |
|---|---|---|---|---|---|---|---|
| localx1 | TW65M7 | 1 | hackers | L (v2f HQ kill) | 10419 | a25a434a | 0.08 s / 0.07 s |
| localx2 | K8JSJW | 2 | suits | D (tick cap) | 12000 | eab5229f | 0.12 s / 0.10 s |

Coder seat cross-box: 20 decisions/match, valid 0.85/0.90,
latency med 7558/13430 ms (several decisions at the 20 s cap),
workers@4000 4/4, army_max 4/0, brass gathered 1233/660 vs v2f
5430/6795. v2f: 99/111 decisions, lat med 1965/2081 ms,
workers@4000 13/21, army_max 17/32, mil_train 20/32. At speed 2 the
30B coder's cadence starves it exactly as qwen2.5-coder:7b was
starved in the Wave 6 mini-series; the split machinery itself is
clean (hash-identical, sub-0.15 s lockstep waits). Frames:
wide6local-best-frame.png (trace-rendered, localx1 tick 9194, v2f
army peak 17) and wide6local-spectate-xvfb.png (rendered frame
captured on the ProArt under Xvfb/llvmpipe 1600×900 — a UI frame,
not an in-match spectate of localx1/localx2; labelled honestly).

## Verdict vs the ceiling

Clean null, now at the top of the local range and with serving fixed.
Nine full cells vs scripted:normal across six distinct local seats
(coder30b, nemotron30, hermes14 ×2 servings, glm47flash-r0,
gptoss20-r0) all finished 0-0-6. The two failure modes separate
cleanly and neither is scale: clean-but-inert (gpt-oss valid 0.998,
workers 4) and active-but-unfunded (GLM/coder cant_afford-dominated
rejection). Economy conversion remains an SFT-checkpoint property
(v2f workers@4000 13–21 cross-box), not a generalist-scale property.
The scale question for this hardware is closed; the next lever is
SFT on game traces, as Wave 5/6 already indicated.

## Deficits / honest gaps

- First-pass arrival smokes for glm47flash/gptoss20 measured a serving
  defect, not the models; both numbers are kept in the bracket record
  (smoke400-* and smoke400-*-r0) rather than overwritten.
- Hermes reasoning could not be switched off by server flags; its
  cells are effectively think-on at ~18 s/decision. A Hermes
  think-off cell would need prompt/template work, not done here.
- FunctionGemma format mismatch untested beyond the smoke; no adapter.
- Cross-box rendered frame is a UI capture, not in-match spectate;
  the Windows/RTX-4050 rendered seat remains unproven (Wave 6 deficit
  unchanged).
- Disk: Thor at 45 GB free after acquisition (96% full). The 38.92 GB
  of arrival GGUFs are the fleet-citizen candidates in the acquisition
  doc; pruning is Casey's call.
- Dashboard round carries the wide6local batches; no plane
  registration, per wide-wave convention.

Commits (SuperInstance/neon-brass-thor): design a67d1fe; coder30b-normal
8adfcba; coder30b-v2f 5d06c0a; nemotron30-normal 37125cd;
nemotron30-v2f + smokes 96a5cb3; gptoss smoke 6d6acce; hermes14-normal
6fc6c7f; hermes14-v2f 00084cb; glm smoke / runner done 0eb7e03;
r0 glm smoke 27d4cd7; r0 glm-normal + gptoss smoke 7e701be;
r0 gptoss-normal 6d3a194; r0 hermes-normal 2e0b060; final docs +
cross-box artefacts in the closing commit.
