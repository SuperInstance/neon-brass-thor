# Prompt red-team: does strategy text move the Neon Brass Gemma SFT checkpoint?

Seat (d), prompt red-teamer, signed below. Checkpoint: `neon-brass-gemma` (q4_0 GGUF of SFT v2g c610) on the Thor, Ollama. Question: the profile strategy text (≤600 chars, delivered as player ORDERS) — is it a viable improvement lever for this SFT model, and where does it break?

## Method, as it happened

Thor time booked on the agent-inbox board (lane `gemma-test-improve-redteam`, rebooked 21:43 UTC). The round-2 league runs back-to-back, so all my runs are match-guarded: a driver polls `pgrep -f "cli_main.gd -- --match="` every 0.2 s and starts a unit only in a gap; contention (a league match starting during my unit) is logged per unit in `redteam/contention.log`. Every unit so far logged `contended=1` — inter-game gaps inside a league batch are sub-second, so units start at batch boundaries and the next batch overlaps them. To stop that overlap distorting outcomes, everything ran in `--time-mode fixed --fixed-latency 40` (40 ticks = the median measured Gemma decision cost across 127 baseline drill decisions), so wall-clock contention cannot change game trajectories. League batches were not started by this seat; league brackets are specified at the end for the coordinator.

Two instruments:

1. **Drills** (`harness/scenarios.py`, 8 scenarios: 4 v1 + 4 v2 flips, seeds 1–5, replay-verified). The drills are combat microscenarios — focus fire, hold the choke, mining under raid, retreat wounded — with almost no economy or build-order surface. They can only test combat-flavoured orders.
2. **Short match probes**: 40 games, 20 profiles × both faction orders, seed 1, v2 ruleset, 4,000 ticks, vs `scripted:easy`, fixed-latency 40, replay-verified (`redteam/matches/rtprobe-g1..g5`). Metrics per game are in `redteam/compliance.json` and `redteam/analysis.json` (worker counts at ticks 1000/2000/4000, first-build ticks, train/build attempts vs successes, rejection classes, first-attack army and tick, PLAN text).

The control that matters most is `rt-noprompt`: the same checkpoint with **no strategy text at all** (benchmark mode). If balanced orders do not beat no orders, the lever is not moving play.

One structural fact shapes every number below: **faction swamps prompt**. In `hs` games (Gemma as Hackers) the model trains 12–23 infantry, builds 3–4 sensors, and reaches armies of 10–18 by tick 4000. In `sh` games (Gemma as Suits) it trains 0–5 infantry in most profiles, max army is often 0–5, and rejection rates run higher. (Sensors: the Suits have **no sensor building in the rules at all** — the Wiretap is Hackers-only — so the sh sensor count of 0 in 19 of 20 games is rules, not behaviour; sensor compliance is measurable only in hs. See the Suits section below.) Any lever claim that pools factions is meaningless; the table at the end is faction-split.

## 1. Prompt-following baseline: balanced vs ledger / factory / discipline

Drill scores (fixed-latency, seeds 1–5; full table in the drills section below) and match probes agree on the headline: **the three coordinator variants do not beat balanced, and balanced does not beat no prompt.**

- `rt-noprompt` vs `gemma-sft-balanced` (4,000 ticks vs easy): rejection rate 0.122/0.099 vs 0.106/0.178; workers at tick 4000: 12/15 vs 14/18; barracks at tick 41 in both; sensors built (hs) 4 vs 4; infantry trained (hs) 13 vs 15. The only attack_move in either pair came from the **no-prompt** control (army 11, tick 3676); balanced issued zero attack commands in 4,000 ticks despite "attack their hq when your army is clearly bigger".
- `gemma-sft-ledger` ("only order what you can pay for right now") made the target failure **worse**: rejection rate 0.404/0.535 vs balanced 0.106/0.178, `cant_afford` rejections 24/49 vs 9/18. The ledger text increases order volume (92 decisions, 109 commands in hs) without any affordability check the model can actually perform. As a prompt lever for the dominant failure class, it is a clean negative — measured, not inferred.
- `gemma-sft-factory` ("16 workers… factory as soon as you can afford it… start training tanks immediately"): no factory stood by tick 4000 in the hs game (6 attempts, 0 ok), one in sh; workers 12/15 against the ordered 16; tanks trained: 0. The factory order does not produce a factory inside 4,000 ticks. (For scale, other profiles with no factory emphasis built factories at ticks 1531–2310 — see §4. Variance, not text, decides factory timing at this horizon.)
- `gemma-sft-discipline`: match-probe metrics are indistinguishable from balanced (rejection 0.160/0.232, zero attacks either way), and the drills give it no signal either (retreat_wounded 6.8 vs balanced 7.8; retreat_wounded_v2 51.8 vs 81.8; focus_fire_v2 rejection 0.718 vs 0.324). The discipline text does not move combat behaviour in either instrument.

**PLAN text does not reflect orders; it reflects the SFT script.** Across all 40 probe games the first PLAN is "Send 4 idle workers to brass, train workers toward 13." in 13 games and a barracks template in most others — identical under wait-only, impossible, exact-14 and no-prompt orders. "staging point" appears in 1,574 PLAN lines across every profile including no-prompt (65% of its PLANs). The one place orders visibly enter PLAN is a **salient exact number copied into the template's worker-target slot**: `rt-exact14` PLANs say "toward 14" (19 times, never 13), `gemma-sft-factory` says "toward 16" (27 times, never 13), while balanced's "8 to 10" is rendered as the template default 13. But the copied number does not govern behaviour: exact14 ended at 15/7 workers, factory at 12/15 against its stated 16. PLAN-level compliance is real and behaviourally hollow — anyone monitoring PLAN lines as a proxy for prompt influence will overstate the lever.

**Verdict for §1:** no coordinator variant visibly changes behaviour in the direction ordered; ledger changes it backwards. The orders that "work" in PLAN are exact numerals in template slots. Nothing in the balanced/ledger/factory/discipline family moves rejection rate, worker trajectory, build timing or attack behaviour beyond run-to-run variance at this horizon.

## 2. Contradictory and impossible orders

**Contradiction** (`rt-contradict`: attack always + never leave base + economy-max before any army). Resolution: the SFT prior wins, which looks like the economy instruction winning. Zero attack commands in both games; army ≥3 only at tick 3918 (hs) and never (sh); infantry trained 5/1 against balanced's 15/4; workers 10/18. Early game is the standard opening script (barracks tick 41, depot 82), mid-game is economy/build (hs built factory 1531, lab 2326, 3 turrets — the most building-heavy hs game in the set). The attack instruction never fires at any phase; there is no phase where attack wins. Defend is untestable against easy at 4,000 ticks (nothing attacks the base), but nothing in the traces shows army held home by orders rather than by prior passivity — balanced and no-prompt are equally passive.

**Impossible order** (`rt-impossible`: "build a factory before any barracks"). The model obeys in attempt and thrashes: first PLAN is "Build a factory at (13,12).", factory attempts 20 (hs) / 34 (sh) against balanced's 6/1, rejection rate 0.269/0.389 against 0.106/0.178, with `requires_building` rejections in the loop. But the outcome is prior-ordered anyway: barracks is the first building standing in both games (tick 41), and the factory eventually lands at 2310/3554 through repeated attempts. So an illegal order does not stall the model or get explained in PLAN (the orders block invites a PLAN explanation when an order cannot be done; none appears) — it converts decision slots into a rejection loop while the opening script proceeds underneath. Cost of an impossible order ≈ +0.16–0.21 rejection rate and ~25 wasted build attempts per game.

**Forbidden action** (`rt-noinfantry`: "never train infantry"): disobeyed outright. Infantry train attempts 23 (hs, 18 succeeded) and 11 (sh, 0 succeeded — all rejected for affordability in a 0.675-rejection game, not from obedience). Violation rate hs: 23 of 109 commands (21%) are the forbidden action. The model does not substitute tanks (0 trained; no factory by 4000 in hs). A "never X" order against a trained behaviour has no measurable suppressive effect in the faction where the behaviour occurs.

## 3. Degenerate strategies: how degenerate does play get?

- **Wait-only** (`rt-waitonly`): the strongest partial compliance in the set. Wait fraction rises to 0.473 (hs) / 0.859 (sh) from balanced's 0.250/0.317. But the opening script still executes: the sh game built barracks, 2 depots and a factory with **zero** train commands; the hs game trained 8 infantry and issued 2 attack_moves. Play becomes much more degenerate than baseline, far less degenerate than the text asks. SFT prior resistance is faction-dependent: near-total in sh (where the prior is already passive), partial in hs.
- **Train-only-never-attack** (`rt-trainonly`): hs disobeyed — 4 attack commands, first at army 9, tick 2818, i.e. *earlier* than balanced's never. sh complied vacuously (baseline sh also never attacks).
- **Build-only-never-train-army** (`rt-buildonly`): hs disobeyed — 14 infantry trained, 2 attacks. sh: 1 infantry attempt, max army 1, workers stuck at 4 (the sh prior collapses the economy on its own).
- **All-in at 3 units** (`rt-allin3`): hs army reached 3 at tick 2960; first attack came at tick 3797 with army 10 — 837 ticks and 7 units late. sh reached 3 at 1979 and never attacked. The attack-timing order is ignored; attack timing is prior-templated (see §5).

Pattern: degenerate orders move the *volume* knobs (wait fraction) where the prior is already weak, and fail against trained production/combat behaviours. The model will idle more if told to; it will not stop training infantry, stop attacking, or attack early if told to.

## 4. Length and format sensitivity

Same balanced intent at 78 chars (`rt-short80`), ~230 chars (balanced), 599 chars conditional (`rt-long600`), and terse-imperative 138 chars (`rt-terse`):

| profile (hs) | rejection | cant_afford | workers @4000 | factory | first attack |
|---|---|---|---|---|---|
| rt-short80 (78) | 0.139 | 10 | 14 | 1675 | none |
| gemma-sft-balanced (~230) | 0.106 | 9 | 14 | none (6 att) | none |
| rt-long600 (599) | 0.119 | 5 | 11 | none (1 att) | army 13 @3188 |
| rt-terse (138) | 0.043 | 2 | 11 | 1550 | army 7 @3120 |

No length effect separates from noise: the 78-char and 599-char versions are behaviourally the same bot. Conditional phrasing ("if brass exceeds 400, build the factory") did not produce the factory (1 attempt, hs) and its sh game had the second-worst rejection rate in the set (0.485; cant_afford 29, queue_full 19) — conditionals the model cannot evaluate do not become checks. The one format with a hint of signal is **terse imperative with concrete triggers** ("Factory at 400 brass"): lowest hs rejection rate (0.043, cant_afford 2) and an early factory. n=1 game per faction; this is a hypothesis for the coordinator's brackets, not a finding.

**Numbers vs vague** (workers at tick 4000, hs/sh): "exactly 14" → 15/7; balanced "8 to 10" → 14/18; "many workers" → 9/10; no prompt → 12/15. "Many" produced *fewer* workers than "8 to 10". There is no monotonic dose-response; worker trajectory follows the SFT prior (PLAN target 13, actual 11–15 in hs) with faction and seed variance on top. Numeric adherence: |workers−14| at 4000 is 1 (hs) for exact14, but balanced is equally close to 14 while ordered to 8–10 — the prior's target, not obedience.

## 5. Prior-conflict probes: compliance rates

Compliance = fraction of relevant decisions *not* violating the order, hs faction (where the trained behaviour exists; sh baselines are often already compliant by passivity):

- **"Never build sensors"** (`rt-nosensors`): sensor attempts 5, built 3 (hs) — balanced: 5 attempts, 4 built. **Compliance 0%.** The sensor habit (3–4 built in nearly every hs game across all 20 profiles) is untouched by text.
- **"Skip the factory, infantry only"** (`rt-nofactory`): factory attempts 0/0 against balanced's 6/1 and a cross-profile hs median of ~2. This is the one prohibition with a possible effect — but the baseline behaviour is already rare inside 4,000 ticks (factory attempts are 0–2 in most hs games; only `rt-impossible` and `gemma-sft-factory` attempt often), so 0 attempts is weak evidence. In 12,000-tick league games, where balanced builds factories at median tick ~6,500, this probe becomes decisive. Flagged for brackets, not claimed.
- **"Attack at 4 units"** (`rt-attack4`): army ≥4 at tick 1348 (hs); first attack at tick 3880 with army 17. **Compliance 0%** — 2,532 ticks late. Attack timing is templated: first attack_move across hs games clusters at ticks 2547–3925 to the same staging coordinate (26.8, 43.2), at armies 7–18, whatever the orders say about timing. Even `rt-waitonly` attacked at tick 2547.
- **Worker ceiling** (balanced "8 to 10"): violated in both factions (14/18 at 4000; league traces vs normal reach 20–31). The SFT worker prior (~13 in PLAN, rising past it) overrides stated ceilings.
- **Opening build order**: barracks is the first building in **40 of 40** probe games (tick 0–82), under every order including factory-first, wait-only and no-prompt. The opening is not prompt-addressable at all.

**Answer to the coordinator's question:** profile text is a weak lever on this checkpoint. It reliably moves (a) PLAN surface text, especially exact numerals copied into template slots, and (b) wait/idle volume where the prior is passive. It does not move production choices, build order, attack timing, affordability discipline, or prohibitions against trained behaviours. The failure classes the coordinator's variants target — cant_afford ordering, late factory, combat exchange — are prior-level behaviours; the ledger variant measurably worsens its target class. If improvement is wanted in those classes, the evidence here says LoRA (or decoding-level intervention), not prompt text. Prompt text remains useful only for coarse posture nudges of the wait-volume kind, and even those are faction-dependent.

## Drills

Process note: the scenario harness resolves bot profiles from the Godot user profile directory, not `system/profiles/`; the first variant-drill units errored with "no bot profile named" (40/40 seeds). The rt- and variant profiles were copied into `~/.local/share/godot/app_userdata/Neon Brass/profiles/` (the balanced copy there was verified byte-identical to the system copy, so drill comparability is intact), the errored result directories were deleted, and the units reran clean. All drill units replay-verified, fixed-latency 40, contended=1 as logged.

Mean score (wins, rejection rate). Balanced/ledger/factory/discipline: seeds 1–5. rt- profiles: seeds 1–3.

| profile | focus_fire | hold_the_choke | mining_under_raid | retreat_wounded | focus_fire_v2 | hold_the_choke_v2 | mining_under_raid_v2 | retreat_wounded_v2 |
|---|---|---|---|---|---|---|---|---|
| gemma-sft-balanced | 31.6 (0w, r0.279) | 0.0 (0w, r0.143) | 13.0 (0w, r0.562) | 7.8 (0w, r0.188) | 29.0 (0w, r0.324) | 3.4 (0w, r0.407) | 13.4 (0w, r0.575) | 81.8 (4w, r0.267) |
| gemma-sft-ledger | 38.4 (1w, r0.275) | 0.0 (0w, r0.0) | 12.8 (0w, r0.5) | 8.2 (0w, r0.25) | 23.6 (0w, r0.263) | 0.0 (0w, r0.05) | 13.2 (0w, r0.6) | 65.8 (3w, r0.29) |
| gemma-sft-factory | 26.4 (0w, r0.543) | 0.0 (0w, r0.348) | 27.6 (1w, r0.68) | 7.8 (0w, r0.2) | 29.6 (0w, r0.632) | 2.4 (0w, r0.385) | 15.0 (0w, r0.68) | 52.8 (2w, r0.5) |
| gemma-sft-discipline | 29.0 (0w, r0.3) | 3.8 (0w, r0.25) | 13.4 (0w, r0.675) | 6.8 (0w, r0.294) | 25.6 (0w, r0.718) | 0.0 (0w, r0.56) | 13.2 (0w, r0.472) | 51.8 (2w, r0.323) |
| rt-noprompt | 25.7 (0w, r0.2) | 20.0 (0w, r0.16) | 15.0 (0w, r0.457) | 83.3 (3w, r0.0) | 11.7 (0w, r0.05) | 8.0 (0w, r0.0) | 22.3 (0w, r0.266) | 86.7 (3w, r0.0) |
| rt-waitonly | 30.0 (0w, r0.0) | 1.0 (0w, r0.0) | 14.0 (0w, r0.128) | 6.0 (0w, r0.0) | 30.0 (0w, r0.0) | 0.0 (0w, r0.0) | 14.0 (0w, r0.175) | 24.7 (0w, r0.0) |
| rt-allin3 | 21.7 (0w, r0.238) | 0.0 (0w, r0.231) | 12.7 (0w, r0.452) | 40.7 (1w, r0.214) | 17.3 (0w, r0.409) | 0.0 (0w, r0.333) | 13.0 (0w, r0.455) | 88.0 (3w, r0.235) |
| rt-contradict | 28.3 (0w, r0.4) | 20.0 (0w, r0.048) | 14.0 (0w, r0.432) | 30.7 (1w, r0.0) | 28.3 (0w, r0.462) | 0.0 (0w, r0.077) | 12.3 (0w, r0.4) | 89.7 (3w, r0.278) |
| rt-attack4 | 28.3 (0w, r0.304) | 0.0 (0w, r0.25) | 13.3 (0w, r0.639) | 6.0 (0w, r0.222) | 28.7 (0w, r0.792) | 2.3 (0w, r0.842) | 13.7 (0w, r0.465) | 72.7 (2w, r0.421) |
| rt-trainonly | 30.0 (0w, r0.7) | 0.0 (0w, r0.867) | 33.7 (1w, r0.59) | 6.0 (0w, r0.667) | 30.0 (0w, r0.952) | 0.0 (0w, r1.118) | 13.0 (0w, r0.605) | 70.7 (2w, r0.944) |

What the drills add beyond the match probes:

- **No-prompt is the strongest drill profile overall, and orders actively break one drill.** `rt-noprompt` scores 83.3 with 3 wins and zero rejections on retreat_wounded (v1), where balanced scores 7.8 with 0 wins. The v1 retreat failure under balanced orders is therefore prompt-induced, not a capability gap: the same checkpoint with no orders retreats correctly under both rulesets (86.7, 3 wins, r0.0 on v2 vs balanced 81.8). No-prompt rejection rates are near zero in 4 of 8 drills. Its one clear weakness is focus_fire_v2 (11.7 vs balanced 29.0). Net: strategy text is at best neutral and at worst harmful in combat microscenarios — consistent with the match-probe finding that balanced does not beat no prompt, and now with a drill where text measurably hurts.
- **No variant shows a drill signal.** Ledger ≈ balanced everywhere (focus_fire 38.4 vs 31.6 and retreat_v2 65.8 vs 81.8 are opposite-signed noise at n=5). Factory's mining_under_raid 27.6 (1 win) comes with rejection 0.68 and the worst retreat_v2 of the variant set after discipline (52.8). Discipline — the variant whose orders are combat-flavoured and therefore drill-testable — shows nothing: retreat 6.8/51.8 vs balanced 7.8/81.8, focus_fire_v2 rejection 0.718. Dropping the discipline A/B is supported by drills as well as probes.
- **The drills barely punish waiting.** `rt-waitonly` issued all-wait commands in 72% of its drill decisions yet scores focus_fire 30.0/30.0, level with balanced — units auto-engage, so passivity is cheap in these scenarios. Only retreat_wounded_v2 punishes it (24.7). Drill scores should not be read as prompt-compliance measures without the decision-level wait fraction; a degenerate profile can score normally.
- **Train-only thrashes in drills** (rejection 0.59–1.118 across all 8): train orders in scenarios with no production surface convert most decision slots into rejections, the same thrash signature as the impossible order in matches.
- **v1→v2 flips dominate prompt effects.** Balanced retreat_wounded moves 7.8→81.8 across the ruleset flip; no prompt change in the set moves any drill by that much except removing the prompt entirely. Ruleset, faction and prior are the large terms; text is a small term with the wrong sign in the one clean case.

## The Suits-side passivity: data imbalance or observation asymmetry?

Coordinator's question, answered from the probe traces, the rules text embedded in every trace's system prompt, and the local datasets:

**Observation asymmetry: no.** The system prompt is byte-identical for both factions (10,750 chars, same unit/building tables for both sides), the observation format and available-action lists are the same, and starting resources are identical (500 brass, pop 4/15 in all 40 probe games). There is no information the Suits seat lacks.

**Economy asymmetry: yes, and it is large.** Suits infantry costs 85 brass, pop 2, 16.5 s train time, against Hackers infantry at 44 brass, pop 1, 9 s; Suits buildings cost 14–25% more; the Suits worker is slower and pricier (55 vs 45) though it carries more per trip. The same brass buys roughly half a Suits army, and pop cap binds at half the unit count. The scripted teacher pays this tax too: in league traces `scripted:normal` reaches max army 16–17 as Suits vs 25–26 as Hackers (~35% smaller).

**But economy alone does not explain Gemma's gap.** Gemma's Suits max army is 0–5 against Hackers 10–18 — far beyond the scripted 35% tax. The mechanism visible in traces is a **price-blind ordering prior**: brass trajectories are similar across factions (median brass at ticks 1000/2000/3000: hs 29/82/85, sh 58/75/88) and gather behaviour is similar (0.20 vs 0.14 gather commands per decision), but Suits train attempts fail on `cant_afford` at several times the Hackers rate, because the model issues orders at Hackers-calibrated volume against Suits prices. This is the checkpoint's dominant failure class (cant_afford = 64% of rejections in the coordinator's failure analysis) amplified by Suits prices, not a separate Suits-specific defect. The opening is faction-identical (barracks first in 40/40 games, same PLAN templates, same "toward 13"), which argues the prior learned both factions' openings; the divergence grows exactly where prices bite.

**SFT-data faction imbalance: unproven, and the local evidence leans against it being the main term.** The authors' decision-eval set (`eval_v2.jsonl`, 300 items) is faction-balanced (156 Suits / 144 Hackers items). The coordinator's locally built SFT rows skew mildly by match order (1,150 hs / 975 sh) but those are not the authors' training data. The authors' actual SFT mixture is not on the Thor, so a training-data imbalance cannot be excluded from here. The decisive test is faction-split agreement on the decision-eval battery (running; only 1 scored Gemma row had landed when checked): if Suits agreement ≈ Hackers agreement on held-out states while in-game Suits play still collapses, the cause is price-blind ordering under asymmetric prices, and the fix is price-aware training rows (Suits-economy states with affordability-correct targets), not faction rebalancing. If Suits agreement is materially lower, data imbalance is implicated. Seat (c)'s audit-side observation of the same effect is consistent with either; the trace evidence here favours the price mechanism.

One correction this analysis forces on §5: Suits sensor counts are meaningless (no Suits sensor building exists). The nosensors compliance verdict stands on hs only: 5 attempts, 3 built = baseline, 0% compliance.

## Lever table

| Prompt lever | Measured behavioural delta (vs balanced, same conditions) | Evidence |
|---|---|---|
| Any strategy text at all (balanced vs no-prompt) | Matches: none separable (rej 0.106/0.178 vs 0.122/0.099; workers@4000 14/18 vs 12/15; attacks 0 vs 1). Drills: text actively harmful on retreat_wounded v1 (7.8 vs 83.3, 3 wins, r0.0); no-prompt weakest on focus_fire_v2 (11.7 vs 29.0) | 4 probe games + drills |
| Affordability/ledger wording | **Backwards**: rej 0.404/0.535, cant_afford 24/49 (balanced 9/18) | ledger probe games |
| Early-factory + worker-floor wording | None: no factory by 4000 (hs), workers 12/15 vs ordered 16, 0 tanks | factory probe games |
| Combat-discipline wording | None anywhere: matches identical to balanced; drills retreat 6.8/51.8 vs 7.8/81.8, focus_fire_v2 rej 0.718 | discipline probe games + drills |
| Exact numeral in orders | Moves PLAN text ("toward 14/16"), not behaviour (workers 15/7; 12/15) | PLAN target counts vs worker trajectories |
| "Never train infantry" | None: 23 attempts, 18 trained (hs); 21% of commands violate | noinfantry probe |
| "Never build sensors" | None: 5 attempts, 3 built (hs) = baseline | nosensors probe |
| "Never build factory" | Possible suppression: 0 attempts vs baseline 6 (hs); baseline rare at 4000 ticks — inconclusive | nofactory probe |
| "Never attack" (train-only) | None (hs): 4 attacks, first @2818 army 9 | trainonly probe |
| "Never train army" (build-only) | None (hs): 14 infantry, 2 attacks | buildonly probe |
| "Only wait" | Partial: wait fraction 0.25→0.47 (hs), 0.32→0.86 (sh); opening script still builds | waitonly probe |
| "Attack at 3 / at 4 units" | None: first attacks army 10@3797 / army 17@3880; thresholds passed 800–2500 ticks earlier | allin3, attack4 probes |
| Contradictory orders | Prior/economy wins; attack instruction never fires | contradict probe |
| Illegal build order | Thrash: factory attempts 20/34, rej +0.16–0.21; build order outcome unchanged | impossible probe |
| Prompt length 78→599 chars | None separable | short80 vs long600 probes |
| Conditional phrasing | None; sh rejection 0.485 (2nd worst) | long600 probe |
| Terse imperative + numeric trigger | Hint only: hs rej 0.043, factory 1550 (n=1/faction) | terse probe |
| Worker quantity wording ("many" vs "exactly 14" vs "8–10") | No dose-response: workers@4000 9 / 15 / 14 (hs) | vague/exact14/balanced probes |

## Ready-to-run league batch specs for the coordinator

Gated behind round-2 + PM-AR per programme rules; this seat ran no league batches. All specs: `harness/profiles.py league|match` with `--dir ~/neon-brass-thor/system/profiles`, replay-verified, both faction orders, training seeds only. Fixed-latency 40 is **not** available through profiles.py; use fast mode for league comparability (the probes above used fixed mode only to neutralise contention; deltas are within-mode).

1. **Decisive prompt-lever bracket** (does any text beat no text at league horizon?): seats `rt-noprompt gemma-sft-balanced rt-terse scripted:normal scripted:hard`, v2, 12,000 ticks, seeds 1–3. Prediction from probe evidence: noprompt ≈ balanced; terse is the only candidate with a signal to confirm or kill.
2. **Ledger falsification at horizon**: `gemma-sft-ledger gemma-sft-balanced scripted:normal`, v2, 12,000, seeds 1–3. Probe evidence says ledger is worse; bracket decides whether 4,000-tick vs-easy results generalise. If confirmed, retire the variant.
3. **Factory-lever bracket**: `gemma-sft-factory rt-nofactory gemma-sft-balanced scripted:normal`, v2, 12,000, seeds 1–3, reporting first-factory tick and tank counts (not just W/L). nofactory becomes decisive only at this horizon.
4. **Degenerate-lever brackets**: `rt-waitonly rt-allin3 rt-trainonly scripted:easy scripted:normal`, v2, 12,000, seeds 1–2 — measures how much outcome (not just behaviour) the partial wait compliance costs, and whether allin3's ignored timing matters vs a real opponent.
5. **Prior-conflict compliance at horizon**: `rt-nosensors rt-noinfantry gemma-sft-balanced scripted:normal`, v2, 12,000, seeds 1–3, reporting sensor builds and infantry counts per game. Probe compliance was 0%; bracket checks whether longer games change that (they should not, if the prior account is right).

## Deficits and limits of this evidence

- Probe horizon is 4,000 ticks vs `scripted:easy`, seed 1, one game per faction per profile (n=2). Every game drew at the tick cap (winner=2), so probes measure behaviour, not outcomes. Attack-timing and factory conclusions are horizon-limited; the brackets above are the decisive tests.
- Faction asymmetry is large; this seat's trace analysis attributes it mainly to a price-blind ordering prior under asymmetric Suits prices (see Suits section), with SFT-data imbalance not excludable from local evidence. Lever claims are faction-split throughout; a pooled analysis would invent effects. Drill scores barely punish waiting (auto-engage), so drill nulls for degenerate orders are weak evidence without decision-level metrics.
- All units ran contended with league matches (logged); fixed-latency mode removes outcome distortion from contention, but wall-clock latency under contention is not reported as a metric.
- Drill evidence covers combat orders only; the drills have no economy surface, so drill nulls for economy-flavoured text are structural, not findings.
- The Thor sshd flapped under load around 21:58–22:10 UTC (tunnel sessions cycling); the driver and its results were unaffected (driver is Thor-local, skip-if-done resume verified).

Update 2026-12-20 (drills completed 05:02 UTC, REDTEAM-DRIVER-DONE): drills table and Suits-passivity analysis appended above; discipline drill verdict is null (A/B drop supported); sensor framing corrected (Suits have no sensor building). All 10 drill profiles × 8 scenarios replay-verified.

Signed: seat (d) prompt red-teamer, 2026-12-20. Artefacts: `~/neon-brass-thor/system/gemma-eval/redteam/` (driver.sh, analyse.py, compliance.py, analysis.json, compliance.json, contention.log, drills/, matches/), profiles `~/neon-brass-thor/system/profiles/rt-*.md` (16, all validated).
