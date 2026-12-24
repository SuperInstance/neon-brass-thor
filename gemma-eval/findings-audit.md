# Failure-trace audit — Neon Brass Gemma checkpoint (`neon-brass-gemma`, q4_0 GGUF)

**Seat (c), FAILURE-TRACE AUDITOR.** Independent audit of the 36 Gemma traces in
`league-20261219-b` (ruleset v2, 12,000-tick cap, 30 Gemma matches) and
`playtest-20261219` (ruleset v1, 6,000-tick cap, 6 Gemma matches), profile
`gemma-sft-balanced` throughout. Thor time booked on the agent-inbox board
(lane `gemma-test-improve-audit`, commit `04ce225`); all work read-only and
offline — no inference, no match interference.

## How this audit was done (process, in the body as required)

I worked independently of the coordinator's `analyse_gemma.py`: I did not open
its outputs until §§1–5 below were written, and §6 records where we agree and
disagree. My pipeline is five scripts I wrote for this audit, all in
`~/neon-brass-thor/system/gemma-eval/` (`audit_seat_c.py`, `audit_pass2.py` …
`audit_pass5.py`), run on the Thor against the trace JSONL, the batch
manifests, and the game's own data files (`game/data/{units,buildings}.json`,
`game/data/v2/*.json`) for costs, pop and footprints. Where a definition
matters I state it inline. Three method notes the coordinator should know:

1. **Knowability is judged at observation time.** Every rejected command was
   re-evaluated against the `obs` the model actually saw (brass, pop/cap,
   queues, `available.build_spots`, entity ids and hp), including the spend of
   the model's own earlier commands in the same batch. Classes: **K1**
   ignored visible state (the deciding fact was in the obs and the order
   contradicted it); **K2** batch-budgeting (legal alone, illegal after the
   model's own earlier commands in the same decision); **K3** apply-window
   change (legal against the obs including the batch; state changed during the
   ~15–50 tick think/apply window); **K0** information absent (the deciding
   fact is not in the obs/prompt at all); **KX** harness artefact
   (`not_applied` at match end).
2. **Validation order masks causes.** In the sim, train checks run
   queue → afford → pop and build checks run prerequisite → afford →
   placement (`sim.gd` `_check_train_v2`, `_check_build_v2`), so an error code
   can hide a second violated constraint. I re-checked all three train
   constraints at obs time: masking is real but small (≈150 of 1,664 rejected
   trains violate more than one constraint), so error code ≈ root cause for
   trains.
3. **Feedback was verified, not assumed.** `prompt_meta.user_prompt` is stored
   in every trace row, so I could check the exact rejection text the model
   received (see §3). Grouped unit rows in large-army observations
   (`{type,count,ids,center,hp_pct}`) were expanded per id; hp figures from
   grouped rows are approximate and I do not lean on them.

**The record.** 36 matches: **19 W, 14 L, 3 D**. The split is absolute by
opponent class: against LLM opponents Gemma is **19 W, 3 D, 0 L**; against
scripted opponents **0 W, 14 L**. Every loss in this audit is a scripted loss,
and every win is an LLM win, so "what loses games" and "what scripted does
that LLMs do not" are the same question here. Context the coordinator must
hold alongside every Gemma strength claim: the LLM opponents barely play.
Llama gathered 0–240 brass across its 8 matches and built 0 units in 7 of
them; Nemotron gathered 0 in 4 of 6; Qwen built 0 units in 5 of 8 (batch-
qualified table in my pass-4 output). Gemma's LLM wins are wins against
near-inert opposition; the scripted matches are the only real test in this
corpus, and Gemma fails all of them.

Headline, before the detail: **Gemma's failures are not primarily
plan-versus-action failures. The model faithfully executes plans that are
themselves ungrounded in affordability, population and queue state (44% of
sampled decisions contain a knowably doomed order), produces an
infantry-only army with no counters, never retreats, and — in the draws —
never attacks at all.** The rejection taxonomy (§1) and the loss autopsies
(§5) converge on the same three mechanisms: brass/pop/queue state-tracking
failure, production-mix failure, and engagement/closing failure.

---

## 1. Rejection taxonomy (my derivation)

Across 10,041 Gemma decisions there are 12,645 commands, of which 3,275 are
rejected (25.9%). Excluding 54 `not_applied` (commands in flight when the
match ended — a harness artefact, KX), **3,221 rejections (25.5% of all
commands) are model-attributable**.

### 1.1 By error code and root cause

| error | n | % of rejections | root cause (my classification) |
|---|---|---|---|
| `cant_afford` | 2,081 | 63.5% | affordability — order priced above visible brass |
| `pop_cap` | 469 | 14.3% | population cap — train into a full cap |
| `queue_full` | 219 | 6.7% | production queue already 5/5 |
| `bad_placement` | 207 | 6.3% | placement — footprint blocked/unexplored/anchored-out |
| `dead` | 133 | 4.1% | ordered entity dead by apply time |
| `not_applied` | 54 | 1.6% | match ended in flight (KX, not a model fault) |
| `not_visible` | 42 | 1.3% | attack target fogged/dead by apply time |
| `bad_args` | 37 | 1.1% | bad reference (id is not a unit / not an enemy) |
| `not_owner` | 18 | 0.5% | ordered an enemy entity |
| `requires_building` | 10 | 0.3% | prerequisite building unfinished |
| `no_ability`/`no_such_entity`/`on_cooldown` | 5 | 0.2% | ability/entity misuse |

By tool, rejections concentrate in `train` (1,664) and `build` (1,348);
`attack` contributes 204, everything else ≤30. Parser-level rejections
(`raw.rejected`: 3 `bad_args`, 1 `bad_tool` in 36 matches) are negligible —
the model's tool calls are syntactically clean; they are semantically
ungrounded.

### 1.2 Knowability: "could not know" vs "ignored available state"

| class | n | % of 3,275 | reading |
|---|---|---|---|
| K1 ignored visible state | 2,643 | 80.7% | obs contained the deciding fact |
| K2 batch-budgeting | 211 | 6.4% | model's own batch consumed the budget/slot |
| K0 information absent | 206 | 6.3% | deciding fact not in obs/prompt |
| K3 apply-window change | 161 | 4.9% | legal at obs; state moved during think time |
| KX harness artefact | 54 | 1.6% | `not_applied` |

**Four fifths of all rejections were knowably wrong at decision time.** The
breakdown by error is where the audit value lies:

- **`cant_afford` (2,081): K1 1,913, K2 168, K3 0.** Not one affordability
  rejection was legal against the obs once the batch is accounted for — brass
  only grows between obs and apply, so there is no staleness excuse. The
  model orders against a brass figure printed in its own prompt. By item:
  infantry 478, factory 417, worker 389, turret 248, barracks 215, depot 165,
  siege 45, sensor 45, tank 42, lab 31. Shortfall distribution: gap ≤20
  brass 538 (25.9% — near-miss timing, the order would have been legal a
  decision later), gap 21–60: 711, 61–120: 603, >120: 229 (11.0% — fantasy
  orders, e.g. `league-20261219-b/gemma-sft-balanced_vs_llama32-turtle__hs__s1`
  t522: factory at brass 47). The K2 slice (168) is pure batch arithmetic:
  e.g. same match t1411, brass 104, batch spends 100 then orders a 45-brass
  worker and a 44-brass infantry against the remaining 4.
- **`pop_cap` (469): K1 426, K2 43.** `obs.resources.pop` already includes
  queued units (verified in `sim.gd` pop accounting), so headroom is exactly
  computable from the prompt. Cap context at rejection: cap 55 (119), cap 45
  (99), cap 60 (123 — the hard max, where no depot can help), cap 25/35 (112),
  cap 40 (16, v1). In 314 of 469 cases (67%) no depot was under construction:
  the model trains into a cap it is doing nothing to raise.
- **`queue_full` (219): K1 219/219.** Every queue rejection had queue 5/5
  already visible in the obs for that building. This is the purest
  ignored-state class in the corpus.
- **`bad_placement` (207): K0 205, K1 2 — but K0 needs unpacking.** The
  harness offers `build_spots` only for `3x3` (always) and `2x2` (only when
  turret is buildable, turret-anchored spots); `1x1` spots are never offered
  (`sim.gd` `_build_spots_v2`), yet the rejection detail tells the model to
  "try a spot from available.build_spots[\"1x1\"]". Breakdown: sensor
  (1x1, key absent) 62; 3x3/2x2 with an **empty** offered list 143; chose a
  non-offered spot while spots existed 2. So placement failure is mostly
  *the harness offers no valid spot and the model guesses*: late-game 3x3
  lists are empty because the ring search around the HQ (explored + 1-tile
  walkway, radius 4–12) finds nothing once the base fills, and the model's
  guesses land on unexplored expansion tiles it cannot verify (35 rejections
  are at an `available.expansions` site; the obs contains no explored-map, so
  legality of a guessed tile is genuinely unknowable — K0). The model does
  know spots are "none" (the prompt renders empty lists as "none"), so a
  stricter auditor could split K0 into "no spots exist in the suggestion
  system" vs "chose to guess anyway"; I keep K0 because a legal placement
  often exists outside the suggestion ring and the model has no way to find
  it. Two genuine K1 placements exist (e.g.
  `league-20261219-b/gemma-sft-balanced_vs_scripted-hard__hs__s2` t10508:
  depot at (26,7) with [[5,13]] offered).
- **`dead` (133) and `not_visible` (42): K3 161 of 175.** These are the
  apply-window class: the entity was alive/visible at obs and died or fogged
  during the 15–50 tick think window (e.g.
  `league-20261219-b/gemma-sft-balanced_vs_nemotron30-balanced__sh__s3`
  t7667: ordered unit 73 at 6/105 hp). Partially knowable — hp is visible,
  and ordering 6-hp units is fragile — but the death itself is not the
  model's error. Only 13 `dead` rejections reference ids absent from the obs
  (stale memory, K1), all in losses.
- **`bad_args` (37), `not_owner` (18), `requires_building` (10): all K1.**
  Includes attacking a brass-node id (see §2, sample #21) and ordering enemy
  units by id (e.g. `..._vs_scripted-hard__sh__s1` t5442: id 67 is a visible
  enemy). `requires_building` is always factory-before-barracks with factory
  absent from `available.build`.

**Build success rates** summarise the practical cost: factory **60/520
(11.5%)**, turret 56/316 (17.7%), sensor 55/163 (33.7%), lab 23/64 (35.9%),
barracks 168/449 (37.4%), depot 159/355 (44.8%). The model issues 520
factory orders to get 60 factories; 417 factory orders die on affordability
alone. Factory spam against visible brass is the single largest rejection
sink after infantry trains.

### 1.3 Rates by ruleset and opponent class

| slice | commands | rejected | rate |
|---|---|---|---|
| v2 vs LLM | 6,740 | 1,860 | 27.6% |
| v2 vs scripted | 4,986 | 1,157 | 23.2% |
| v1 vs LLM | 571 | 147 | 25.7% |
| v1 vs scripted | 348 | 111 | 31.9% |

Per opponent: qwen35-rusher 28.5%, llama32-turtle 27.8%,
nemotron30-balanced 26.0%, scripted:normal 24.4%, scripted:hard 23.2%.
Rejection rate does **not** explain losing — Gemma rejects *less* against
scripted:hard than against Qwen and wins only the latter. Rejections are a
tax on decision throughput (§4.5), not the direct cause of death; the causes
of death are in §§4–5. Phase split: `cant_afford` is heavy in every phase
(early 908, mid 582, late 591); `pop_cap` is a late-game failure (388 of 469
after t5000); `dead`/`not_visible`/`not_owner` appear almost only in losses
and late (combat density), which is expected rather than diagnostic.

**Wasted decisions.** Decisions where every non-wait command was rejected:
W 1,167/5,236 (22.3%), L 769/4,071 (18.9%), D 232/734 (31.6%). Pure
`wait`-only decisions: W 35.0%, L 30.8%, D 31.6%. Combined, roughly half of
Gemma's decisions change nothing. **Partial trims** compound this: 142 of
1,124 accepted attack/move orders in losses (12.6%, 217 unit ids) name units
already gone by the next observation (the sim silently trims them; the
`skipped` field is visible in results, e.g.
`league-20261219-b/gemma-sft-balanced_vs_scripted-normal__sh__s2` t8560
`skipped:[166]`). In wins the figure is 75/865 (8.7%).

---

## 2. PLAN-vs-action consistency (manual sample of 54)

**Sample.** 54 decisions, stratified 18 W / 18 L / 18 D, random seed 11, at
most 6 per match, restricted to decisions with at least one non-wait command.
Every sampled decision is named in the appendix table (§7). I scored each by
hand against the PLAN text, the commands, and the obs summary. Scoring:
*consistent* = orders execute the plan's stated actions (a rejection does not
break consistency — it breaks grounding, scored separately as *doomed*);
*partial* = some plan elements ordered, others missing; *mismatch* = orders
do something else or contradict the plan. "Gather the army at the staging
point" plans paired with train-only orders score consistent: staging is
maintained by rally points (one sampled decision orders `set_rally` for
exactly this), so the absence of a move order is not a mismatch.

**Result: consistent 41/54 (75.9%), partial 6 (11.1%), mismatch 7 (13.0%).**
But **24/54 (44.4%) contain at least one doomed order** — a rejection in the
knowably-impossible classes (`cant_afford`, `pop_cap`, `queue_full`,
`bad_args`, `not_owner`, `requires_building`; knowable = K1/K2 in §1.2).
In 20 of those 24 the doomed order is exactly what the plan asked for
(scored consistent or partial). That is the section's headline:
**plan-action consistency is mostly fine; the plan itself is ungrounded,
and the orders fail faithfully with it.** A consistency-only audit would
pass this checkpoint; a grounding audit fails it.

Mismatch types, by my taxonomy:

- **A. Plan mentions X, X never ordered (4):** mast-retake plans executed as
  `set_rally` only (sample #20); expansion plans executed as home-node
  gathers (#5, #46 — the same failure twice, in a win and a draw); first of
  two mast elements dropped (#22).
- **B. Orders beyond the plan (≈0):** orders essentially never exceed the
  plan; the templated plan ("…keep production running") covers everything.
  The model under-orders relative to its plans far more than it over-orders.
- **C. Contradiction / wrong reference (3):** attack ordered on brass-node id
  12 (#21); plan coordinates that contradict the order's coordinates (#2,
  #7, #16 — in each case the *order* uses an offered build spot and the
  *plan text* carries stale coordinates, so PLAN coordinates are decorative,
  not intent; building type is the reliable signal).
- **D. Doomed but plan-faithful (20 decisions):** the dominant mode. The plan states
  the very numbers that doom it — e.g. #9's plan reads "population 45 of 45"
  and the same decision orders two infantry trains into the full cap and a
  siege it cannot afford.
- **Plan-state errors (6 decisions + 8 coordinate divergences):** the plan
  text misstates the obs — wrong faction factory cost ("100 of 220" as Suits,
  #20; repeated #41), enemy counts ("12 enemy units" with 7 visible, #21;
  "1 enemy unit" with 6 visible, #31), worker targets below the current
  count ("train workers toward 19" at 21 workers, #43), and saving for a
  factory that already exists (#41).

Five representative examples (match, tick; sample # in §7):

1. **Repeat-doomed with feedback shown (#8).**
   `league-20261219-b/gemma-sft-balanced_vs_qwen35-rusher__sh__s2` t1808:
   PLAN "Build a depot at (13,13) for population", brass 40; order depot
   (13,13) → `cant_afford (depot costs 125, have 40)`. The feedback line in
   this decision's own prompt reads "REJECTED: build depot (13,13) ->
   cant_afford (depot costs 125, have 40). Do not repeat these mistakes." —
   the identical order, repeated verbatim one decision later.
2. **Plan without orders (#20).**
   `league-20261219-b/gemma-sft-balanced_vs_scripted-hard__sh__s1` t5009:
   PLAN "The enemy holds most masts, so the army retakes the mast at (26,43).
   Save brass for a factory (100 of 220)"; sole order: `set_rally`. No unit
   moves toward the mast; 6 enemy units (incl. antiarmor) are visible and
   unaddressed; the factory figure uses the Hackers price (220) for a Suits
   player (250).
3. **Wrong-target defence (#21).** Same match t5661: PLAN "12 enemy units are
   at my base, so the whole army defends at (8,15), then focus fire"; order
   `attack target 12 units [130]` → `bad_args: target must be an enemy unit
   or building` (12 is a brass node). The "whole army" is 1 infantry; 7
   enemies are visible, not 12; threats_near_hq is 7.
4. **Doomed-consistent at full pop (#9).**
   `league-20261219-b/gemma-sft-balanced_vs_nemotron30-balanced__hs__s1`
   t6280: PLAN "Gather the army at the staging point (21 units, population
   45 of 45)… keep production running"; orders: train infantry ×2 →
   `pop_cap 45/45`, train siege → `cant_afford (150, have 80)`. The plan
   narrates the full cap and orders into it anyway.
5. **The draw in one decision (#41).**
   `league-20261219-b/gemma-sft-balanced_vs_llama32-turtle__sh__s2` t11617:
   PLAN "Gather the army at the staging point (8 units, population 46 of
   55). Save brass for a factory (65 of 220)…"; obs: 14 turrets built, 26
   workers, factory already done, enemy army 0, enemy HQ untouched at
   2,200 hp, 383 ticks left. Order: one gather. The plan saves for an
   existing factory at the wrong faction's price while the won game expires.

A structural observation the coordinator should not miss: **the PLANs are
templates.** "Gather the army at the staging point (N units, population X of
Y). Keep production running." / "Save brass for a factory (B of C)" / "N
enemy units are at my base, so the whole army defends at (x,y)" / "The enemy
holds most masts, so the army retakes the mast at (x,y)" account for the
overwhelming majority of sampled plans, with state numbers usually accurate
to the obs. The SFT has taught a narration format whose slots are filled
from the obs, but whose *choice* among templates is only loosely coupled to
affordability, force ratios, or win condition. Notably, no sampled plan in
54 says "attack the enemy HQ" — pushes in wins are triggered by templates
("Attack-move 13 units to (62,62)", "Send 4 units to take the mast…") whose
firing conditions I examine in §4.4.

---

## 3. Repeated-failure loops and adaptation

**What feedback the model actually receives (verified).** The runner stores
each decision's results and the next prompt carries one line (prompt.gd
`results_text`, fed by `ctx.last_results`): "Last turn: N command(s)
accepted; REJECTED: tool {args} -> error (detail). Do not repeat these
mistakes." — capped at 4 named rejections, `wait`/`note` and still-pending
results excluded. I verified against stored `user_prompt` text: **the
feedback line is present in 2,820 of 2,820 decisions that follow a
rejection**, and the 4-item cap binds in only 22 of them. There is also a
rolling note memory (last 3 decisions' PLANs). So adaptation failure cannot
be blamed on missing feedback; the model is told, in plain text, with the
exact error and detail (e.g. "pop 45/45: finish a depot (+10, max 60)"),
and repeats anyway.

**Retry behaviour (3,217 model-attributable rejections).** The same intent
(tool + target) is retried on the very next decision in 559 cases (17.4%);
of those retries only 100 succeed (17.9%). Within 3 decisions, 1,242 (38.6%)
are retried verbatim and 169 (5.3%) are retried in adapted form (same
tool+item, different spot/building). Adaptation, when it happens, is
overwhelmingly "wait and repeat", not "change the order".

**Loops.** A loop = ≥3 rejections of the same intent within any 10-decision
window (greedy non-overlapping count): **313 loops** (W 169, L 106, D 38) —
loops are not a losing signature per se; they are a constant tax. Classified
by dominant error and whether the intent is ever accepted within 10
decisions after the loop:

| loop class | n | reading |
|---|---|---|
| afford, never resolved | 103 | retrying an unaffordable order while brass stays short (factory/turret spam) |
| afford, rational wait | 92 | retry eventually accepted as brass accumulates — persistence, at decision cost |
| pop-cap, never resolved | 41 | training into a cap with no depot completing |
| pop-cap, waited for depot | 13 | cap raised, then accepted |
| queue wait / never | 33 / 11 | training into a full queue until it drains (or not) |
| static placement | 9 | same bad tile retried (placement cannot change) |
| other (dead/not_owner/bad_args) | 11 | stale-id retries |

Worst examples: `league-20261219-b/gemma-sft-balanced_vs_qwen35-rusher__sh__s3`
t6925–7107, 8× train infantry → `pop_cap` at pop 54/55 (Suits infantry needs
2 pop; cap never raised in the window);
`league-20261219-b/gemma-sft-balanced_vs_qwen35-rusher__sh__s2` t1555–1700,
7× build turret (13,12) → `cant_afford` with brass 5→10 across the loop;
`league-20261219-b/gemma-sft-balanced_vs_scripted-hard__hs__s1` t3515–4178,
16× train infantry → `queue_full` across two loops while brass *rose*
175→335 (the model had money and a full queue, and spent 16 decisions
re-asking). The queue loops are the clearest adaptation failure: the correct
adaptation (use the other barracks, or wait) is named in the rejection
detail itself.

One fairness note: some "loops" are rational persistence in a system where
re-asking is the only way to queue work once brass arrives (92
afford-resolved + 33 queue-resolved). The cost is not the retry itself but
the decisions displaced: each loop decision typically contains *only* the
doomed order plus a wait, so production, defence and scouting all stall for
the loop's duration. Loops span ≈170 ticks on average (53,380 ticks in
loops across 313); the two queue loops above span 663 ticks of a
9,145-tick loss.

---

## 4. Decision quality by game phase

Phases: early <2,000 ticks, mid 2,000–5,000, late >5,000. Scripted behaviour
in the same matches is the reference throughout.

### 4.1 Economy: early parity, late leakage

Gemma's early economy is **not** the problem. Median workers at t2000: Gemma
11 (W and L alike) vs scripted 11.5; time to 10 workers ≈1,590 ticks both;
first barracks done: Gemma ≈560 vs scripted 1,113 (Gemma is *faster* — it
builds barracks before saturating workers); first depot done ≈510 vs 1,627
(Gemma depots early, for pop). HQ idle time early is low (23/1,091 decisions
in losses). The leakage is in allocation and conversion:

- **Gathered ratio in losses: median 0.78, mean 0.76** (range 0.52–1.02). In the two
  normal-hs losses Gemma out-gathers scripted (1.02) and still loses — those
  are combat losses (§5). Where the gap opens, it opens mid-game: gathered
  deficit −500 reached in 10 of 12 v2 losses, at t4332–8197 (exceptions:
  normal hs s1 and hs s3, economy parity throughout).
- **Worker overshoot without expansion.** Per-match maximum workers in
  losses: median 20, range 15–31 (scripted targets 13–16). In v2, `node_miners=1` caps home income at 5
  nodes; median waiting workers is only 1 (the sim's wait-switch spreads
  workers), so saturation is not the binding cost — the binding cost is
  brass and pop spent on workers beyond ~16 while infantry production starves
  (§4.2), and expansion depots are rare: 9 expansion depots vs 62 home
  (pop) depots across v2 losses. "Send a worker to the expansion site" plans
  execute as home gathers (§2, #5/#46).
- **Construction abandonment.** Of 518 Gemma buildings, 74 (14.3%) never
  complete; median duration ratio vs `build_ticks` is 1.2 (healthy), but the
  tail is decisive in one draw: depot bid 68 in
  `league-20261219-b/gemma-sft-balanced_vs_llama32-turtle__sh__s2`, placed
  t3476, never done in 8,500 ticks, while the model re-attempts depot (26,7)
  into `bad_placement` 14 times (t7778–10168) instead of resuming the
  existing site. The sim supports resume (build same type at the site tile);
  the model essentially never issues it.
- **Masts (v2).** Scripted captures first (t≈3500–5300) and ends holding ≥3
  masts in 11 of 12 v2 losses; mast income scripted 375–740 vs Gemma 0–295.
  Gemma's mast play is incidental (army passing through (26,43)/(43,26)
  templates) and its retake orders send 1–4 units (§2 #22/#30). Mast income
  is a contributor (≈400–600 brass, roughly a quarter of the typical
  gathered gap), never the primary cause — all 12 v2 losses end by HQ kill,
  not mast victory.

### 4.2 Production: the infantry-only army

This is the audit's strongest single finding. Accepted trains across all 36
matches: Gemma produces **worker 637, infantry 1,244, tank 16, siege 7,
antiarmor 0, raider 0, drone 0**. The profile says "train a mix of infantry
and tanks"; the checkpoint trains infantry and, very occasionally, a tank.
Scripted in the same 14 loss matches: infantry 338, antiarmor 101, tank 65,
siege 21. Army value composition at t8000: scripted infantry 42%, tank 34%,
antiarmor 12%, siege 12%; Gemma in losses infantry 90%, tank 4%, siege 5%.
In v2 damage terms, infantry rifles deal 50% to armoured targets while
charge weapons (antiarmor) deal 200% and cannon (tank) 100% with splash —
Gemma fields the one unit type scripted's mix is built to absorb, and never
fields the counter to scripted's tanks.

Two distinct production-starvation mechanisms, split by faction:

- **Suits Gemma (sh losses): infantry not attempted.** In
  `league-20261219-b/gemma-sft-balanced_vs_scripted-hard__sh__s2` there are
  *zero* infantry train attempts in t1000–2999; army at t4000 is 85 value
  (1 Enforcer) vs scripted 636. Suits infantry costs 85 with 330-tick train
  time; early brass goes to depot/sensor/turret/workers and the barracks
  sits idle or unaffordable (barracks-idle-early 20% in Suits losses).
  Scripted's first wave leaves at t≈1900–2400; Gemma Suits meets it with
  at most 2 infantry in 4 of 6 sh losses (army@4000: 0–340 vs 576–696).
- **Hackers Gemma (hs losses): infantry attempted, rejected.** Attempts are
  plentiful (e.g. hs s2: 12 attempts in t2000–2999) but acceptance is low
  (3) — cant_afford and queue_full against cheap 44-brass infantry, because
  brass is pre-spent on sensor attempts (≈4–5 per match), depots, extra
  barracks and worker trains. The queue loops of §3 live here.

**Factory** is the compounding failure: median first factory *done* in losses
6,540 vs scripted 4,672, and in 6 of 14 losses no factory ever completes
(14–19 attempts each in several). Without a factory there are no tanks or
siege; without tanks, no answer to scripted armour. Tank first-accepted
ticks in losses where tanks exist at all: 5,644–9,564 — after the game is
decided. Tech is nearly absent: Gemma researches in 7 of 36 matches
(weapons ×4, fortress ×2, armor ×1); labs are built (23 accepted) and left
idle.

### 4.3 Engagement: attacking blind, fighting outnumbered, never retreating

Force ratio = own total combat value ÷ *visible* enemy combat value at the
decision (fog makes the denominator a lower bound; scripted reserves are
unseen, so Gemma's true ratios are worse than these). Accepted
attack/attack_move orders (1,574 Gemma, 1,323 scripted in the same matches):

| | blind (no visible enemy) | >2.0 | 1.2–2.0 | 0.8–1.2 | 0.5–0.8 | <0.5 |
|---|---|---|---|---|---|---|
| Gemma offensive (dist>25) | 770 | 107 | 42 | 28 | 30 | 36 |
| Gemma defensive (dist≤25) | 49 | 29 | 38 | 48 | 110 | 287 |
| Scripted offensive | 543 | 491 | 29 | 7 | 5 | 0 |

Scripted attacks offensively only blind (wave threshold met, enemy unseen)
or at >2× visible advantage — 5 of 1,075 offensive orders below 0.8, none
below 0.5. Gemma issues 66 offensive orders below 0.8 (36 below 0.5), e.g.
`league-20261219-b/gemma-sft-balanced_vs_scripted-hard__hs__s1` t8231:
attack_move 132 value toward the enemy HQ against 1,190 visible (ratio
0.11). Clustered into pushes (gap ≤400 ticks): 79 Gemma pushes (W 43, L 31,
D 5); median push army value L 616 vs W 935 vs scripted 674; median push
exchange (value destroyed ÷ value lost over push + 500 ticks) **L 0.40 vs
scripted 2.2**. Gemma pushes earlier and weaker in losses (first push median
t4191 vs 4844 in wins) and trades at 40 cents on the brass.

**Retreat behaviour is absent.** In 45 danger episodes (visible enemy >
1.2× own army value, ≥600 ticks apart), Gemma's orders in the following 300
ticks are: attack 253, produce 142, move away/hold 84, move toward home 25.
Split by kind: in 19 *field* episodes (army caught away from base) Gemma
moves toward home 3 times against 44 attack orders; median value lost in
500 ticks 634 vs destroyed 85 (7.5:1 against; across all 45 episodes the
medians are 396 lost vs 85 destroyed). Scripted in its 6 danger
episodes: toward home 19, attack 0, median lost 87.5. The profile says "if
attacked, pull back to your base and fight there"; the checkpoint fights
where it stands, including at ratio 0.04
(`league-20261219-b/gemma-sft-balanced_vs_scripted-hard__hs__s1` t8723:
own 44 vs visible 1,000; orders: attack ×1, produce ×3). Base-defence
fighting (26 episodes) is more defensible, but even there the army is
frequently out of position: in
`league-20261219-b/gemma-sft-balanced_vs_scripted-normal__sh__s1` the army
centroid sits 16–20 tiles from the HQ when the scripted wave arrives
(t8283), turrets 0, and the HQ dies at t8506+ while the army trades
evenly elsewhere (match value lost 615 vs destroyed 987 — Gemma *won* the
trades and lost the HQ).

### 4.4 Closing: why wins end and draws don't

First-push forensics in the 19 wins show two trigger templates: mast takes
("Send 4 units to take the mast at (26,43)") and blind HQ pushes
("Attack-move 13 units to (62,62)", "Attack now with 15 units (about 0
enemy units seen)") firing at army value 484–1,275 (mast takes fire from as
low as 88), with zero visible enemies in 17 of 19 cases. The push trigger is army-size/population-based,
not contact-based — which is why it works against inert LLMs. The scout
template ("Scout toward (44,63)") is a red herring: (44,63) is 17.5 tiles
from the enemy HQ centre (62,62) with 6–7.5 tile vision, so a scout that
stops at the template point sees nothing; scouts only get within 8 tiles in
14 of 30 v2 matches, carried in by pushes. In the draws the trigger chain
breaks at different links (§5): pop stall keeps the army at 5 units (llama
draw), or the one attack that fires targets a hallucinated defence point
(qwen draw, t10791: "25 enemy units are at my base" — Qwen's army is 0 —
attack_move to (59,15), army ends at centroid (47,14), 47 tiles from the
enemy HQ in y).

### 4.5 Throughput: the structural tax

Gemma decides every ~30 ticks (median gap), issuing 41.7 commands/1,000
ticks of which 29.9 are accepted. Scripted issues 74.2/1,000, all accepted
— **2.5× Gemma's accepted-order throughput**. LLM opponents manage 11.6
commands/1,000, which is why Gemma's 25.5% rejection tax and 30-tick
cadence still overwhelm them. Against scripted, Gemma fights with fewer
orders, a quarter of them void, at 30-tick latency, with think time
(~23 cost-ticks/decision) baked into every apply. This tax does not appear
in any single rejection; it appears in army@4000.

---

## 5. Loss autopsies (14) and draw autopsies (3)

Primary-cause classes (mine): **A** production starvation (army never
reaches competitive size by the first scripted wave); **B** composition/trade
failure (army built, wrong mix, catastrophic exchanges); **C** economy grind
(gathered gap compounds everything). Confidence is my judgement on the
trace evidence; "would change it" names the evidence that would move the
classification. Turning points use: first sustained army-value ratio <0.6
(500-tick window), first HQ damage, worst 500-tick value-lost window,
gathered gap −500.

### v2 losses (league-20261219-b)

1. **scripted:hard hs s1** (9,145 ticks). Gathered 4,964/6,700 (0.74);
   army@4000 396/540. Ratio <0.6 at t6869 (748/1,325); pushes trade badly
   (t5382 push: lost 2,067, destroyed 725; t8231: 132 value attacks 1,190
   visible); factory 14 attempts, first
   accepted t7745, never done (scripted factory t4872); comp@8000 infantry
   12 vs tank 3/antiarmor 3/siege 1; HQ damage t8893. **B (composition/
   trades), factory failure secondary. Confidence high.** Would change it:
   replay evidence that the t6869 push met unseen reserves >2× visible —
   that would move weight to fog/engagement rather than mix.
2. **scripted:hard hs s2** (10,606). Parity at t4000 (440/370), then push
   t4554 loses 1,452 for 695; ratio <0.6 t6396; factory t6354 vs 4,725;
   first tank accepted t9092; worst 500-tick loss 1,794 at t9824; HQ damage
   t10372. **B. Confidence high.** Would change it: evidence the t4554 push
   was forced (e.g. mast-victory pressure) rather than chosen.
3. **scripted:hard hs s3** (10,432). 484/540 at t4000; push t4903 loses
   1,717 for 1,005; ratio <0.6 t6537 (396/845); factory 19 attempts, done
   t9116 vs 4,746; gathered 0.70. **B. Confidence high.**
4. **scripted:hard sh s1** (7,598). Army 340/636 at t4000; ratio 0.29 at
   t2294 (85/296); only 14 infantry accepted all match; factory accepted
   t7321, never done; gathered 0.56; HQ damage t5661. **A. Confidence
   high.** Would change it: barracks-queue evidence that infantry were
   queued but killed at rally before t4000 (army@4000 would then understate
   production).
5. **scripted:hard sh s2** (7,582). Army 85/636 at t4000 (1 Enforcer);
   **zero infantry attempts t1000–2999**; factory t5779 vs 4,515; trades
   actually favour Gemma (lost 1,485, destroyed 1,943) — there was simply
   no army to trade with. **A, purest case in the corpus. Confidence high.**
6. **scripted:hard sh s3** (7,961). Army 170/636 at t4000; ratio 0.29
   t2302; factory 5 attempts, 0 accepted; gathered 0.54; comp@8000: Gemma
   0 units vs 25 scripted. **A. Confidence high.**
7. **scripted:normal hs s1** (10,882). Gathered 1.02 — economy won. Push
   t8581 (1,553 value, visible ratio 1.66) loses **5,559 for 170**; ratio
   <0.6 t8747 (880/1,715 — fog hid half the scripted army); comp@8000 32
   infantry + 1 tank vs antiarmor 3/tank 2/siege 1; HQ damage t10722, dead
   160 ticks later. **B, purest case: a won economy thrown away in one
   infantry push into counters. Confidence high.** Would change it: proof
   the push was a deliberate HQ race that nearly worked (scripted HQ hp
   never drops in the window — checked, it does not).
8. **scripted:normal hs s2** (10,719). Factory 11 attempts, **0 accepted**,
   never built; army 308/540 at t4000; single push t5466 loses 4,034 for
   1,100; comp@8000 20 infantry, nothing else; gathered 0.84. **A (no
   factory → no counters), B secondary. Confidence medium-high** — the push
   trade is B-shaped, but with no factory the mix could not have been fixed
   by t5466 anyway.
9. **scripted:normal hs s3** (10,214). Gathered 1.02; push t7768 loses
   2,695 for 510; factory t6726 vs 4,851; siege produced (5) but first tank
   t9564; HQ damage t9928. **B. Confidence high.**
10. **scripted:normal sh s1** (8,845). Army 170/696 at t4000; ratio 0.25
    t2625; yet trades favour Gemma (lost 615, destroyed 987) and worst
    500-tick loss is only 265. The HQ dies because at t8283 the army
    centroid is 16–20 tiles away, turrets 0, and scripted tanks/siege focus
    the HQ (damage t8506, half t8733) while 11 infantry fight at distance.
    **A primary (army too small to defend), defensive positioning
    secondary. Confidence high.** Would change it: evidence the army was
    ordered home and pathing failed — orders in the window are attack/
    attack_move toward the wave, not home; positioning, not pathing.
11. **scripted:normal sh s2** (9,164). Army 255/576 at t4000; ratio 0.19
    t2981; factory t8144 vs 4,536; gathered 0.76. **A. Confidence high.**
12. **scripted:normal sh s3** (9,276). **Army 0 at t4000** (0 infantry
    accepted by t3000 from 6 attempts; 13 accepted all match, all too
    late); factory t7978; HQ damage t5538. **A. Confidence high.**

### v1 losses (playtest-20261219)

13. **scripted:hard hs s1** (4,813). Workers 7 vs 11 at t2000; gathered
    0.52 (gap −500 at t2426); army 88/1,105 at t4000; factory 10 attempts,
    0 accepted; HQ damage t4476, dead t4813. **A/C — economy and production
    collapse together. Confidence high.**
14. **scripted:hard sh s1** (5,802). Army 510/968 at t4000; worst 500-tick
    loss 1,900 at t4023 (the army wipe); factory accepted t4119, never
    done; HQ damage t4620. **A (army half-size at contact), wipe as the
    mechanism. Confidence high.**

### Draws — closing failures, not near-misses

- **llama32-turtle sh s2 (v2, 12,000).** Gathered 6,180 vs 45; enemy army 0
  all match; **zero attack orders in 12,000 ticks**; zero decisions with a
  visible enemy or known enemy building. Compound failure: depot bid 68
  abandoned unfinished from t3494 → pop pinned 35/35 t7631–9999 → army
  stuck at 5 units → size-triggered attack template never fires; scout
  template point (44,63) never sees the HQ (min distance 17.2 tiles);
  14 turrets built and up to 27 workers instead. Primary cause: **pop-cap stall
  via construction abandonment + bad_placement loop at (26,7), disabling
  the attack trigger. Confidence high.**
- **qwen35-rusher hs s2 (v2, 12,000).** Army 1,786 vs 0 at cap; 3 attack
  orders total, value destroyed 0. The one real push (t10791, 26 units)
  targets (59,15) under a hallucinated plan ("25 enemy units are at my
  base" — Qwen fielded 0 units all match); the army ends at centroid
  (47,14) having never approached (62,62). Otherwise staging waits at pop
  60/60 from t8853. Primary cause: **attack trigger fired once, at a
  phantom target; no HQ-directed push template followed. Confidence
  medium-high** (the (59,15) target's origin — coordinate confusion vs
  mast/staging template — is not determinable from the trace alone).
- **qwen35-rusher sh s1 (v1, 6,000).** Army 680 vs 0; attacks only to
  centre brass (22,31)/(29,34); at t5405 brass 1,155, pop 40/40, ordering
  tanks into the cap. Primary cause: **no HQ push before the v1 cap;
  pop-capped production loop instead. Confidence high.**

**Loss-class summary:** A (production starvation) 8, B (composition/trades)
5, A/C 1. Every loss contains the composition failure (no antiarmor ever,
tanks ≤3 produced in any loss), including the A losses — A and B are
ordered by which failure became irreversible first, not by which failures
are present. The first irreversible deficit is the army-size/composition gap
at the first scripted wave (t≈1900–3400) in A losses, and the first
catastrophic push exchange (t4554–8581) in B losses. HQ damage is a late
symptom in every loss (first damage at t4476 or later in all 14, at t8500+
in 7); no loss is a base-race or a sudden HQ snipe against a healthy army.

---

## 6. Cross-check against the coordinator's `analyse_gemma.py` output

Written last, after §§1–5, as instructed. One disclosure first: when I
booked Thor time, the schedule board displayed a coordinator heartbeat line
summarising an earlier failure pass ("cant_afford = 64% of rejections;
factory ~2,500 ticks late vs scripted; gathered 0.76× in losses"). I did not
open `gemma-failure-analysis.json` or `analyse_gemma.py` until this section,
and every number in §§1–5 was derived from the traces and game code by my
own scripts; but the exposure happened and the coordinator should weight my
independence claim accordingly. Where the heartbeat's figures and mine
differ, I report mine with method (factory lateness below).

**Where we agree — exactly.** The coordinator's per-match aggregates and my
independent recounts are identical on every shared quantity: record
19 W / 14 L / 3 D; 12,645 commands; 3,275 rejections with the same count for
every error code (`cant_afford` 2,081, `pop_cap` 469, `queue_full` 219,
`bad_placement` 207, `dead` 133, `not_applied` 54, `not_visible` 42,
`bad_args` 37, `not_owner` 18, `requires_building` 10, others 5) and every
tool (train 1,664, build 1,348, attack 204); rejection rates by
ruleset × opponent class (27.6% / 23.2% / 25.7% / 31.9%); per-loss mast
income; the draws' attack counts (llama draw 0 accepted attack orders,
`val_dest` 0; qwen hs s2 exactly 3). Two independent pipelines over the same
traces producing identical counters is the strongest verification either of
us has: the denominators in §1 are not in dispute.

**Where we measure different quantities (no contradiction, but do not mix
them).**

1. *Factory timing.* The coordinator's `first_build` is the first
   **accepted build order**; my §4–5 timings are first **completed**
   building, for both players. The coordinator's factory first-accepted
   ticks in losses match my first-accepted ticks exactly (e.g. 7,745 /
   5,665 / 8,411 / 7,321 / 4,933 / — / 4,256 …). My "≈1,900 ticks late"
   (completion medians 6,540 vs scripted 4,672) is the competitively
   relevant figure — an accepted order produces nothing until it completes,
   and in 6 of 14 losses Gemma's factory never completes at all. The
   heartbeat's "~2,500 ticks late" is larger than my completion-based
   1,868; I trust the completion-based figure because it is computed
   identically for both players from the same trace field, and I would
   retire the 2,500.
2. *Value lost "while behind".* The coordinator's `val_lost_contact` counts
   value lost in decisions where any enemy was visible; in losses that is
   93–100% of all value lost, i.e. it measures contact, not disadvantage,
   and cannot support a "loses while behind" claim. My §4.3 danger analysis
   (visible ratio >1.2× against, orders in the next 300 ticks, scripted
   reference) is the discriminating version; trust it over
   `val_lost_contact` for any retreat/engagement conclusion.
3. *Exchange ratio.* The coordinator's mean per-match `val_dest/val_lost`
   in losses is 0.606; my per-push exchange median is 0.40. Both are
   correct; the per-match ratio is flattered by base-defence trades (in
   normal sh s1 Gemma destroys 987 for 615 lost and still loses the HQ).
   For judging push decisions, the per-push figure is the right one.
4. *Think-cost share.* The coordinator's mean `cost_share` in losses
   (0.768) independently corroborates my §4.5 cadence arithmetic
   (~23 cost-ticks per decision at a ~30-tick median gap ≈ 0.77). Two
   routes, same tax.
5. *Gathered ratio.* Coordinator mean 0.761 / median 0.779 in losses; mine
   median 0.78 / mean 0.76 after recomputation (an earlier draft of §4.1
   carried 0.80 from a v2-only slice; corrected). Agreement.
6. *Research.* Coordinator counts 10 accepted `research` commands; my
   "researches in 7 of 36 matches" counts matches with a *completed* tech
   in `match_end` stats. Both stand; completed-tech is the strategic
   quantity, and either way tech is marginal (1 of 14 losses has any).

**What the coordinator's analysis does not cover.** `analyse_gemma.py`
produces per-match aggregates only: no knowability classification, no
batch-budgeting or masking analysis, no placement-harness finding, no PLAN
audit, no loop/adaptation analysis, no feedback verification, no
composition accounting (the zero-antiarmor finding is invisible to it — it
never inspects unit mix), no engagement ratios, no retreat analysis, no
loss autopsies, no draw mechanisms. Its `first_build` and
`val_lost_contact` fields are the two places a reader could be misled, for
the reasons above. Nothing in §§1–5 contradicts the coordinator's numbers;
§§1–5 explain mechanisms the aggregates cannot see. **Verdict: where we
overlap, trust both (identical); where only I measure, the evidence is
trace-cited per claim; where only the coordinator measures (`cost_share`,
`mean_banked`), I find the figures sound and consistent with my cadence
and conversion findings** — in particular `banked_end` averaging 105 brass
in losses corroborates §4's reading that Gemma dies from failed
conversion, not from hoarding.

---

## 7. Appendix — the 54 sampled PLAN-audit decisions

Sample drawn by `audit_pass2.py` (seed 11, ≤6 per match, non-wait decisions
only; full decision dumps in `plan_sample2.txt` beside my scripts). Batch
prefixes: `b` = `league-20261219-b` (v2), `p` = `playtest-20261219` (v1).
"Doomed order?" = the decision contains ≥1 rejection in the
knowably-impossible classes of §1.2. Scores are my hand audit (§2).

| # | batch/match | dec | tick | outcome | plan–action score | doomed order? | rejection errors in decision |
|---|---|---|---|---|---|---|---|
| 1 | b/gemma-sft-balanced_vs_llama32-turtle__sh__s3 | 180 | 3911 | W | consistent | — | — |
| 2 | b/gemma-sft-balanced_vs_llama32-turtle__hs__s3 | 164 | 4751 | W | mismatch | yes | cant_afford |
| 3 | b/gemma-sft-balanced_vs_qwen35-rusher__sh__s3 | 57 | 1304 | W | consistent | yes | cant_afford |
| 4 | b/gemma-sft-balanced_vs_llama32-turtle__hs__s2 | 47 | 1085 | W | consistent | — | — |
| 5 | b/gemma-sft-balanced_vs_qwen35-rusher__sh__s1 | 267 | 7551 | W | mismatch | — | — |
| 6 | b/gemma-sft-balanced_vs_nemotron30-balanced__hs__s1 | 20 | 488 | W | consistent | yes | cant_afford |
| 7 | b/gemma-sft-balanced_vs_qwen35-rusher__sh__s3 | 79 | 1650 | W | mismatch | yes | cant_afford |
| 8 | b/gemma-sft-balanced_vs_qwen35-rusher__sh__s2 | 85 | 1808 | W | consistent | yes | cant_afford |
| 9 | b/gemma-sft-balanced_vs_nemotron30-balanced__hs__s1 | 221 | 6280 | W | consistent | yes | pop_cap, pop_cap, cant_afford |
| 10 | b/gemma-sft-balanced_vs_nemotron30-balanced__hs__s3 | 64 | 1497 | W | consistent | — | — |
| 11 | b/gemma-sft-balanced_vs_llama32-turtle__sh__s1 | 269 | 7400 | W | consistent | — | — |
| 12 | b/gemma-sft-balanced_vs_nemotron30-balanced__hs__s3 | 146 | 4144 | W | consistent | yes | cant_afford |
| 13 | b/gemma-sft-balanced_vs_llama32-turtle__hs__s2 | 42 | 946 | W | consistent | — | — |
| 14 | b/gemma-sft-balanced_vs_qwen35-rusher__hs__s3 | 0 | 0 | W | consistent | — | — |
| 15 | b/gemma-sft-balanced_vs_nemotron30-balanced__hs__s2 | 219 | 6164 | W | consistent | yes | cant_afford |
| 16 | b/gemma-sft-balanced_vs_qwen35-rusher__sh__s2 | 79 | 1700 | W | mismatch | yes | cant_afford |
| 17 | b/gemma-sft-balanced_vs_qwen35-rusher__hs__s3 | 244 | 7491 | W | consistent | — | — |
| 18 | b/gemma-sft-balanced_vs_llama32-turtle__hs__s3 | 262 | 8236 | W | consistent | — | — |
| 19 | b/gemma-sft-balanced_vs_scripted-hard__hs__s1 | 38 | 870 | L | consistent | yes | cant_afford |
| 20 | b/gemma-sft-balanced_vs_scripted-hard__sh__s1 | 175 | 5009 | L | mismatch | — | — |
| 21 | b/gemma-sft-balanced_vs_scripted-hard__sh__s1 | 197 | 5661 | L | mismatch | yes | bad_args |
| 22 | b/gemma-sft-balanced_vs_scripted-hard__hs__s2 | 235 | 7089 | L | partial | — | — |
| 23 | b/gemma-sft-balanced_vs_scripted-hard__sh__s3 | 240 | 7122 | L | consistent | — | — |
| 24 | b/gemma-sft-balanced_vs_scripted-normal__hs__s3 | 302 | 9278 | L | consistent | — | — |
| 25 | b/gemma-sft-balanced_vs_scripted-hard__sh__s2 | 141 | 3917 | L | consistent | yes | cant_afford |
| 26 | b/gemma-sft-balanced_vs_scripted-hard__hs__s2 | 31 | 755 | L | consistent | yes | cant_afford |
| 27 | b/gemma-sft-balanced_vs_scripted-hard__hs__s3 | 119 | 3289 | L | consistent | — | — |
| 28 | b/gemma-sft-balanced_vs_scripted-hard__hs__s3 | 133 | 3732 | L | consistent | — | — |
| 29 | b/gemma-sft-balanced_vs_scripted-hard__sh__s2 | 221 | 6403 | L | consistent | — | — |
| 30 | b/gemma-sft-balanced_vs_scripted-hard__hs__s2 | 237 | 7152 | L | consistent | — | — |
| 31 | b/gemma-sft-balanced_vs_scripted-hard__hs__s1 | 250 | 7655 | L | consistent | — | bad_placement |
| 32 | b/gemma-sft-balanced_vs_scripted-normal__sh__s3 | 175 | 4743 | L | consistent | — | — |
| 33 | b/gemma-sft-balanced_vs_scripted-hard__hs__s3 | 347 | 10356 | L | partial | yes | cant_afford |
| 34 | b/gemma-sft-balanced_vs_scripted-normal__hs__s1 | 89 | 2176 | L | consistent | — | — |
| 35 | b/gemma-sft-balanced_vs_scripted-hard__sh__s2 | 103 | 2833 | L | partial | yes | cant_afford |
| 36 | b/gemma-sft-balanced_vs_scripted-normal__sh__s2 | 302 | 8560 | L | consistent | — | — |
| 37 | b/gemma-sft-balanced_vs_llama32-turtle__sh__s2 | 21 | 629 | D | consistent | yes | cant_afford |
| 38 | b/gemma-sft-balanced_vs_qwen35-rusher__hs__s2 | 57 | 1904 | D | partial | yes | cant_afford |
| 39 | b/gemma-sft-balanced_vs_llama32-turtle__sh__s2 | 41 | 1001 | D | consistent | yes | cant_afford |
| 40 | b/gemma-sft-balanced_vs_llama32-turtle__sh__s2 | 212 | 5090 | D | partial | — | — |
| 41 | b/gemma-sft-balanced_vs_llama32-turtle__sh__s2 | 407 | 11617 | D | consistent | — | — |
| 42 | b/gemma-sft-balanced_vs_qwen35-rusher__hs__s2 | 26 | 1064 | D | consistent | — | — |
| 43 | b/gemma-sft-balanced_vs_llama32-turtle__sh__s2 | 192 | 4468 | D | consistent | — | — |
| 44 | b/gemma-sft-balanced_vs_llama32-turtle__sh__s2 | 123 | 2776 | D | consistent | yes | queue_full |
| 45 | p/gemma-sft-balanced_vs_qwen35-rusher__sh__s1 | 18 | 865 | D | consistent | yes | cant_afford |
| 46 | b/gemma-sft-balanced_vs_qwen35-rusher__hs__s2 | 33 | 1178 | D | mismatch | — | — |
| 47 | p/gemma-sft-balanced_vs_qwen35-rusher__sh__s1 | 50 | 2150 | D | consistent | — | — |
| 48 | b/gemma-sft-balanced_vs_qwen35-rusher__hs__s2 | 105 | 4453 | D | partial | — | — |
| 49 | b/gemma-sft-balanced_vs_qwen35-rusher__hs__s2 | 25 | 943 | D | consistent | — | — |
| 50 | b/gemma-sft-balanced_vs_qwen35-rusher__hs__s2 | 15 | 679 | D | consistent | yes | cant_afford |
| 51 | p/gemma-sft-balanced_vs_qwen35-rusher__sh__s1 | 52 | 2219 | D | consistent | yes | cant_afford |
| 52 | p/gemma-sft-balanced_vs_qwen35-rusher__sh__s1 | 54 | 2282 | D | consistent | yes | cant_afford |
| 53 | p/gemma-sft-balanced_vs_qwen35-rusher__sh__s1 | 106 | 5405 | D | consistent | yes | pop_cap, pop_cap |
| 54 | p/gemma-sft-balanced_vs_qwen35-rusher__sh__s1 | 45 | 1937 | D | consistent | — | — |

---

## Deficits of this audit (what I could not establish)

- **No counterfactuals.** Every loss classification is causal inference from
  one realised trace. "Would change it" lines name the discriminating
  evidence, but only re-runs (e.g. same seed, forced tank/antiarmor mix)
  could convert these classifications into measured effects.
- **Visible ratios understate scripted strength.** Fog hides reserves; my
  engagement ratios are lower bounds on scripted advantage. Some B-class
  pushes (e.g. normal hs s1 t8581, visible ratio 1.66, lost 5,559 for 170)
  may be partly fog losses rather than pure mix losses — I classified them
  B because the mix made even a fair fight unwinnable, but a fog-aware
  re-audit could shift weight.
- **Grouped observation rows** make per-unit hp approximate in large
  armies; the `dead`-rejection hp subclass (K3 vs partly-knowable) is
  indicative only. The K3/K1 split for `dead` (120/13) rests on id
  presence, which is exact.
- **Placement K0 is a judgement call.** I classed 205/207 `bad_placement`
  rejections as information-absent because the suggestion system offered no
  usable spot and the obs has no explored-map. A stricter reading — the
  model can see "none" and chooses to guess — would move ~140 of them to
  K1-adjacent. The harness gap (no 1x1 spots ever; 2x2 only via turret;
  3x3 ring exhaustion) is primary evidence either way; the split affects
  blame allocation, not the fix list.
- **The PLAN sample under-samples attack decisions** (they are rare among
  non-wait decisions), so §2's consistency rates describe the economic/
  production decision bulk. Attack-plan claims rest on the pass-5 trigger
  extraction over all 19 wins and both v2 draws, not on the sample.
- **Construction-stall ratios include worker travel time**, inflating
  sensor ratios; I claim only the evidenced abandonment (llama draw depot
  bid 68) as a mechanism, not the ratio tail.
- **Throughput comparison is asymmetric**: scripted's zero rejection rate
  is partly structural (it reads sim state directly, no think latency).
  The 2.5× accepted-throughput gap is real as a competitive fact but
  should not be read as pure model deficit; the model's share is the
  25.5% void rate and the 30-tick cadence at ~23 cost-ticks per decision.

— Seat (c), FAILURE-TRACE AUDITOR, 2026-12-19. Findings derived
independently from the traces; scripts `audit_seat_c.py`, `audit_pass2.py`
… `audit_pass5.py` and outputs `audit_out*.json` in
`~/neon-brass-thor/system/gemma-eval/` reproduce every number above.
