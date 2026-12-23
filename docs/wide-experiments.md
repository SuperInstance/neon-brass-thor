# Neon Brass wide experimentation programme — experiment matrix

Status: Wave 0 in progress 2026-12-19/20 — census finishing under
match-guarded harvesting (round-2 league live); this document is
pushed incrementally as results land, per Casey's standing
instruction to push often. Waves 1–6 designed, not yet run.
Lane: `neon-brass-wide`. Box: Thor. Repo: SuperInstance/neon-brass-thor.
Evidence: `system/docs/wide/` (census, trace mining, charts),
`system/results/batches/wide0-smoke400-*`, `system/results/serving-config.md`.

## 1. Programme overview

Rounds 1–2 of the Thor league (32 + 90 matches) answered one question —
can local models play Neon Brass at all — and produced a clear ordering
of four seats. The wide programme generalises that result: it sweeps
every seatable local model under one shared strategy, maps the strategy
space the trace evidence says matters, prices thinking time, and then
tries to close the remaining gap with training and coaching rather than
with bigger models. Each wave asks one falsifiable question, runs a
fixed design, and gates the next wave on its answer. Nothing in a later
wave is allowed to rescue a failed earlier claim by changing the
conditions: ruleset, tick budget, seeds, opponents and serving are
pinned per wave and recorded in every batch manifest.

Common conditions (all waves unless a wave states otherwise):

- Ruleset `v2`, `max_ticks` 12000, seeds 1–3, both faction orders per
  seed (the harness league does this by construction).
- Opponents: `scripted:hard` and `scripted:normal` as fixed baselines.
- Matches run serially, one at a time, on the Thor; probes and smoke
  matches run only in match-free windows (per-item `pgrep` guard on
  `cli_main.gd -- --match=`), because decision latency feeds
  `cost_ticks` and contention would silently change match outcomes.
- Every match is replay-verified (re-simulation hash check) before its
  result counts.
- Serving is pinned per seat for the whole wave and named in the batch
  manifest; resident services (`:8001` Coder, `:8002` VL, portal) are
  never evicted.
- Primary score: wins + 0.5 × draws over decisive+drawn matches
  ("score"), reported with W-D-L. Secondary metrics: rejection rate
  (rejected commands / commands), valid-decision rate (decisions with
  ≥1 accepted command), median and p90 decision latency, `cost_ticks`
  share, workers at ticks 2000/4000, first-attack tick, army size at
  first attack, tank share at end.

Process note (Wave 0): the first census agent was interrupted by a
runtime-restart drain after completing trace mining, the nine wide
profiles and two of eight census seats. The finishing agent verified
each artefact on disk before trusting it (charts re-read visually,
profile validation re-run, census rows recomputed from traces with
player-index attribution), then filled the census gaps with a guarded
runner (`system/census_gapfill_wide0.py`) rather than re-running the
original unguarded census script, because round-2 matches were live
back-to-back and unguarded probes would have contaminated both the
probes and the matches. Failures and contended measurements are
recorded as findings, not retried into silence.

## 2. Wave 0 results

### 2.1 Model census (all eight seats)

Method. Two evidence sources, labelled per row: (a) league traces from
rounds 1–2 (batches `league-20261219-a`, `playtest-20261219`,
`league-20261219-b` and its A/B sub-batches; 30k decisions, attributed
by player index from each match's `match_start` config), and (b) the
Wave 0 census itself: a fixed-state decision probe (60 items from
`eval_v2.jsonl`, seed 0, temperature 0.7, authors' scoring unmodified)
plus a 400-tick smoke match against `scripted:easy` in a match-free
window. A seat is *seatable* if its smoke match (or, for the four
round-1/2 seats, its league record) shows real decisions with at least
one accepted command; the basis is stated per row. Footprint is Ollama
`size_vram` when loaded (llama-server seats: process RSS). Cold load
is Ollama `load_duration` after unload; the two llama-server seats are
resident since 2026-12-17 and were not cold-loaded.

| Seat | Model (backend) | Footprint | Cold load | Probe60 agree/valid/parse/plan (n) | Latency med/p90 ms (source) | Rej. rate | Valid-dec. rate | Seatable? (basis) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| wide-gemma | neon-brass-gemma (Ollama) | 1.70 GiB VRAM | pending | pending | 1013 / 1920 (league traces, 10923 dec.) | 0.258 | 0.782 | **Yes** — 34 league matches |
| wide-qwen35 | qwen3.5:9b (Ollama) | 6.15 GiB VRAM | pending | pending | 5592 / 11515 (traces, 3307 dec., 5 timeouts) | 0.196 | 0.828 | **Yes** — 36 league matches |
| wide-llama32 | llama3.2:3b (Ollama) | 2.02 GB disk (VRAM pending) | pending | pending | 821 / 1205 (traces, 9208 dec.) | 0.418 | 0.429 | **Yes** — 32 league matches |
| wide-nemotron30 | nemotron-3-nano:30b (Ollama) | 24.44 GiB VRAM | pending | pending | 2169 / 3577 (traces, 6748 dec.) | 0.798 | 0.079 | **Yes, marginal** — 32 matches; issues orders, 80% rejected, never attacked |
| wide-coder30b | Qwen3-Coder-30B-A3B (llama-server :8001) | 25.24 GB RSS | resident (n/a) | 0.086 / 0.880 / 1.000 / 0.033 (60) | 14051 / 15479 (smoke200, 2 dec.); probe mean wall 7254 | 0.909 (smoke200) | 0.500 (smoke200) | **Yes** — smoke200 issued real orders (smoke400 pending) |
| wide-vl30b | Qwen3-VL-30B-A3B (llama-server :8002) | 23.32 GB RSS | resident (n/a) | 0.122 / 0.863 / 0.967 / 0.983 (60) | 15468 / 19094 (smoke200, 2 dec.); probe mean wall 13708 | 1.000 (smoke200) | 0.000 (smoke200) | **No at 200 ticks** — 6 commands all rejected, 1 timeout (smoke400 re-check pending) |
| wide-nemotron-lightning | nemotron-3.5-lightning (Ollama) | 25.43 GB disk (VRAM pending) | 681.7 s (queue-contended, see below) | 0.000 / 0.000 / 0.000 / 0.000 (20, partial) | probe item wall ~10–16 s (partial) | — (no calls issued) | 0.000 (probe) | **Unproven** — probe replies empty via OpenAI-compat path; smoke400 pending window |
| wide-qwen3-coder | qwen3-coder (Ollama) | 18.56 GB disk (VRAM pending) | pending | pending | pending | pending | pending | **Unproven** — probe60 + smoke400 in guarded harvest |

Cold-load note: the lightning figure is Ollama's `load_duration` for
a warm request that queued ~11 minutes behind resident models in the
Ollama scheduler; it freed immediately after an idle 30B model was
unloaded. It is recorded as measured, with the queue contention
stated, rather than retried into a cleaner number. Remaining cold
loads are harvested in league gaps by the census runner
(`system/census_gapfill_wide0.py`) and land in `census.json` as they
complete; this table is updated by follow-up commits.

Reading of the census. Five seats are confirmed seatable (Gemma,
Qwen3.5, Llama32, Nemotron-30B, Coder-30B); one is confirmed
unseatable at 200 ticks (VL-30B — it parses and plans well on the
fixed-state probe, 0.967/0.983, but every in-match command was
rejected, so its failure is game-state grounding, not format); two
are unproven (Lightning, Qwen3-Coder-Ollama). Lightning's probe
failure is total but specific: through Ollama's OpenAI-compatible
endpoint it returns empty content with null tool calls on every item
so far (20/20, some timed out), at ~10–16 s per item — generation
happens, usable calls do not arrive. Whether the game harness path
(native Ollama backend) behaves differently is exactly what its
smoke400 will decide; until then Lightning is excluded from Wave 1
by the seatability gate, not by assumption. Latency spans 0.8 s
(Llama32) to ~14 s (Coder-30B smoke median): at 12000 ticks the 30B
llama-server seats will decide roughly an order of magnitude less
often than Gemma, which Wave 3's think-cap design must price rather
than discover. Nemotron-30B is seatable only in the narrow sense
that it issues orders; with a 0.798 rejection rate and a 0.079
valid-decision rate it is the census's clearest "seated but not
playing" case, and Wave 1 will show whether the shared balanced
strategy changes that.

### 2.2 Trace mining: what separates winners from losers

Source: 244 match-sides from rounds 1–2 (`system/docs/wide/trace-mining.json`,
charts in the same directory; script `system/mine_traces_wide0.py`).
LLM sides: 24 wins, 84 losses, rest draws. Medians below are
winner vs loser across LLM sides.

1. **Economy is the dominant separator.** Workers at tick 2000: 11 vs
   4; at 4000: 17 vs 4; maximum: 18.5 vs 4. The loser median never
   leaves the starting count of 4 — losing sides simply never train
   workers (`economy-winner-loser.png`). Scripted baselines ramp to
   11.5 by 2000 and 20–22 maximum; Gemma, the only LLM with a winning
   record (19W-3D-14L), is the only LLM that ramps (11 at 2000, 20
   maximum). Llama32 and Qwen3.5 sit at 4 throughout; Nemotron-30B
   reaches 8 and stalls.
2. **Aggression timing matters less than army mass.** Winners attack
   *later* (median first-attack tick 4774 vs 2976) but with a real
   army (11 units at first attack vs 2; maximum army 18.5 vs 0).
   Scripted sides attack at 1932–2436 ticks with 2–3 units and win by
   never stopping. Two LLM seats never attack at all in 82 combined
   sides (llama32-turtle, nemotron30-balanced: attacked fraction 0.0);
   Qwen3.5 attacks in 15.9% of sides, late (median 7562), and its
   wins come with army 11 at first attack against 1 in losses
   (`aggression-vs-outcome.png`).
3. **Unit mix: LLMs are infantry-only.** Tank share at end is 0.0 for
   every LLM seat (median and, per the audit lane, literally zero
   anti-armour production in 36 Gemma matches) against 0.12
   (scripted:hard) and 0.18 (scripted:normal). Factories come late or
   never: first factory median tick 6230 (Gemma), 5184 (Nemotron-30B),
   never (Llama32, Qwen3.5), against 3906–4095 scripted. Infantry
   share at 4000 separates winners from losers (1.0 vs 0.0) only
   because losers have no army at all.
4. **Rejection rate separates weakly and is confounded by model.**
   Winner median 0.25 vs loser 0.37 overall; within Gemma, wins and
   losses are nearly identical (0.25 vs 0.23), so rejection does not
   explain Gemma's losses — economy and factory timing do. By phase
   (early/mid/late thirds): Nemotron-30B 0.70/0.92/0.88 (catastrophic
   everywhere), Llama32 0.44/0.38/0.58 (degrades late), Gemma
   0.28/0.22/0.24 (flat), Qwen3.5 0.07/0.17/0.29 (cleanest, rises
   late). The Gemma audit lane attributes 64% of Gemma rejections to
   `cant_afford` — an economy failure wearing a rejection costume.
5. **Latency does not buy wins by itself.** Winner median latency
   992 ms vs loser 1978 ms is a model-identity artefact: the fastest
   seat (Llama32, 780–821 ms) won nothing, and the slowest (Qwen3.5,
   ~5.0–5.6 s) won 5 sides (`latency-vs-winrate.png`, which carries
   its own confounding warning). Latency's real cost is `cost_ticks`:
   slow seats decide less often (Qwen3.5: 3307 decisions over 36
   matches vs Gemma 10923 over 34), which is why Wave 3 prices it
   directly instead of inferring from win rate.
6. **Build order speed is a tell.** First barracks: Gemma tick 29,
   Nemotron-30B 458, Qwen3.5 582, Llama32 1354, scripted 672–800.
   First depot: Gemma 50.5, scripted 1228. The winning seat builds
   immediately; the seats that delay their first building never
   recover the economy gap.

Wave-design consequences: Wave 2 varies exactly the axes that separate
(workers, attack army size, infantry/tank mix); Wave 4's SFT filter
targets accepted commands from winning traces because `cant_afford`
rejections are economy errors, not syntax errors; Wave 5's new drills
train worker-ramp and army-mass directly.

### 2.3 Wide profiles

Nine profiles in `system/profiles/wide-*.md`, all sharing one balanced
strategy text (10 workers, early barracks, depot, factory, attack at
army ≥10): `wide-balanced` (canonical, Gemma-seated) plus one seat
per census model (`wide-gemma`, `wide-qwen35`, `wide-nemotron30`,
`wide-nemotron-lightning`, `wide-qwen3-coder`, `wide-llama32`,
`wide-coder30b`, `wide-vl30b`). All nine pass
`harness/profiles.py validate` (exit 0, re-verified 2026-12-19 by the
finishing agent; the validator asks the game itself, so harness and
game agree on what each profile means). One shared strategy text is
deliberate: Wave 1 varies the model, not the prompt, so model
differences are not prompt differences.

### 2.4 Serving configuration (adopted)

`system/results/serving-config.md` (owned by the Gemma
test-and-improve lane) is the shared evidence base for serving
decisions. At Wave 0 first push it records the Ollama q4_0
thinking-ON baseline (authors' GGUF; 978 ms median league latency,
p99 3353 ms, thinking cost share 73.5% of sim ticks; GPU ~73 °C
plateau, no throttling evidence), a trade-off table whose
llama-server/quant/trim rows are still being measured, and two
findings this programme adopts directly: Ollama's OpenAI route
ignores `enable_thinking=false` (~300 of 384 tokens spent on
reasoning; llama-server honours it), and co-residency memory is the
binding constraint (16 GB available of 122 GB at bracket start).
TensorRT-LLM is a recorded dead end on Jetson. Its "Recommended
configuration" section is explicitly pending measurement. Adoption
for the wide programme, effective Wave 1:

- Gemma runs on the Ollama q4_0 baseline (the only fully measured
  row) for all of Wave 1. If the Gemma lane lands a recommendation
  mid-wave, Wave 1 does **not** switch — comparability within the
  wave outranks the improvement; the recommendation is adopted from
  Wave 3, where serving interacts with the think-cap question.
- All other seats run their census serving (Ollama for the six Ollama
  seats; llama-server `:8001`/`:8002` for the 30B seats), pinned and
  named in each batch manifest.
- The serving-config contention discipline is adopted wholesale:
  measurements only with no league match live or labelled contended;
  resident services never evicted; latency read from trace
  `latency_ms` with `cost_ticks` share alongside.
- No conflict with the Wave 1 design was found: Wave 1 needs a
  *stable* serving per seat, not an optimal one, and the pending
  recommendation only affects which stable serving Gemma uses from
  Wave 3 onward. One watch item: the Gemma lane found guarded
  evaluation yield inside round 2 is ~1 item per match gap, which is
  why Wave 1 is scheduled as its own serial block rather than
  interleaved with another league.

## 3. Wave 1 — model sweep

**Falsifiable question.** Under one shared balanced strategy, does any
seatable non-Gemma model outscore the purpose-trained Gemma seat
against the fixed scripted baselines? (Null: Gemma's score is ≥ every
other seat's; the wave falsifies the "purpose-trained wins" claim if
any other seat beats it by more than one match swing, i.e. score
difference > 1/12.)

**Design.** Every seatable model from the census plays
`scripted:hard` and `scripted:normal`, v2@12000, seeds 1–3, both
faction orders: 12 matches per model. Strategy text is the
wide-balanced text via each model's `wide-*` seat profile (identical
text; only the model differs). Serving per §2.4.

**Conditions.** Common conditions (§1). One model block at a time;
blocks ordered fastest-seat first so a box failure late in the wave
loses the slowest, least informative cells. A model whose smoke
verdict was "not seatable" is excluded and its exclusion is reported,
not silently dropped.

**Metrics.** Per model: W-D-L and score vs each baseline and pooled;
rejection rate; valid-decision rate; latency median/p90; `cost_ticks`
share; workers@2000/4000; first-attack tick; army at first attack;
tank share. All from traces, recomputed independently of the harness
standings file.

**Gating.** Wave 2 takes the two highest pooled scores among seatable
models with valid-decision rate ≥ 0.5. If Gemma is not in the top
two, Wave 4's SFT target is re-argued before any training spend (the
SFT loop exists to fix the best seat's rejections, not Gemma's by
default).

**Exact invocation** (run from `~/neon-brass-thor/neon-brass`, one
block per seatable model; `GODOT` set once):

```bash
export GODOT=~/neon-brass-thor/tools/godot
cd ~/neon-brass-thor/neon-brass
python3 harness/profiles.py league wide-gemma scripted:hard scripted:normal \
  --dir ~/neon-brass-thor/system/profiles --seeds 3 --seed-start 1 \
  --max-ticks 12000 --ruleset v2 --parallel 1 \
  --batch-id wide1-wide-gemma --out ~/neon-brass-thor/system/results/batches
```

Confirmed-seatable blocks (run in this order — fastest first):

```bash
for seat in wide-llama32 wide-gemma wide-nemotron30 wide-qwen35 wide-coder30b; do
  python3 harness/profiles.py league $seat scripted:hard scripted:normal \
    --dir ~/neon-brass-thor/system/profiles --seeds 3 --seed-start 1 \
    --max-ticks 12000 --ruleset v2 --parallel 1 \
    --batch-id wide1-$seat --out ~/neon-brass-thor/system/results/batches
done
```

Conditional blocks — run only if the seat's smoke400 verdict seats it
(Lightning and Qwen3-Coder are unproven at Wave 0 close; VL-30B must
pass its 400-tick re-check):

```bash
for seat in wide-qwen3-coder wide-nemotron-lightning wide-vl30b; do
  python3 harness/profiles.py league $seat scripted:hard scripted:normal \
    --dir ~/neon-brass-thor/system/profiles --seeds 3 --seed-start 1 \
    --max-ticks 12000 --ruleset v2 --parallel 1 \
    --batch-id wide1-$seat --out ~/neon-brass-thor/system/results/batches
done
```

After each block: replay-verify the batch (harness manifest check),
then record standings in `system/results/wide1-standings.json` before
starting the next block. Estimated wall time per block from census
latencies: Gemma/Llama32 ~15–25 min, Nemotron-30B ~30 min, Qwen3.5
~60–90 min, 30B llama-server seats ~2–3 h (decision latency 7–14 s
mean wall). Total wave ≈ 6–9 h serial; book as one `gpu` block with
heartbeats, or split per model.

## 4. Wave 2 — strategy space

**Falsifiable question.** Do the three axes that separated winners
from losers in Wave 0 (worker target, attack army size, unit mix)
move win score when varied deliberately, and does the best LLM cell
match the best scripted cell on the same axes? (Null: score is flat
across cells within noise, i.e. the Wave 0 separation was
model-identity confounding, not strategy.)

**Design.** Full factorial: workers {6, 10, 14} × attack army
{6, 10, 15} × mix {infantry-only, infantry+tanks} = 18 strategy
cells. Each cell is a profile variant generated from the wide-balanced
text with only the three numbers/mix clause changed (generation script
checked into `system/`; every generated profile validated before any
match). Cells run on the two best Wave 1 models. Three define-bot
scripted bots — parameter-defined scripted opponents (rusher:
workers 6/army 6/infantry; expander: workers 14/army 15/mixed;
turtle: workers 10/army 15/mixed, defend-first) — run the same 18
cells as a non-LLM control surface, so "the strategy is good" can be
separated from "the model can execute the strategy".

**Conditions.** Common conditions; opponents scripted:hard +
scripted:normal; seeds 1–3. Cell order randomised per model to spread
any box drift. 18 cells × 12 matches × 2 models = 432 LLM matches
plus 216 define-bot matches; at Wave 1 measured pace this is a
multi-day serial block and must be booked as such, or seeds reduced
to 1–2 by a recorded amendment before the wave starts (not mid-wave).

**Metrics.** Score per cell; main effects and two-way interactions of
the three axes (reported as cell-mean tables, no significance theatre
at n=12/cell); execution fidelity per cell (achieved workers@2000 vs
target, achieved army at first attack vs target, achieved tank share
vs mix clause) — the fidelity gap is itself a headline result.

**Gating.** Wave 3 uses the best cell per model (not the balanced
default) if any cell beats balanced by >1/12 pooled score; otherwise
balanced stands and the null result is reported as a finding about
prompt-level strategy control.


### 4.1 Wave 2 as run — deviations from §4 (recorded 2026-12-22, before first match)

Wave 1 verdict this design builds on: 11 seats × 12 matches, wide-balanced,
v2@12000, every seat 0-0-12 vs scripted:hard+normal. Economy conversion was
the only separator and only the SFT Gemmas converted (workers@4000: v2f 18,
v2d 16, v2g 13.5; everyone else ≤13, most at 4). Validity leader qwen35
(0.884) never passed 4 workers — 4.7 s/decision left 67 decisions/match.
Tank share 0.0 for all. Think-off v2d/v2f ≥ think-on v2g in-harness.

Falsifiable question as run: which strategy axes actually move win rate (or
survival/economy where wins are still out of reach) — economy floor,
aggression timing, or unit mix — and can strategy text rescue a model that
doesn't convert economy on its own?

Deviations, with reasons:

- **Subjects: wide-gemma-v2f (think:false) + wide-qwen35**, not the top-2 by
  Wave 1 score (all scores were 0.0; top-2 by survival are near-identical
  SFT checkpoints). v2f is the best economy converter ("tune the winner");
  qwen35 is the validity leader and economy failure ("rescue the
  non-converter"). Serving pinned to Wave 1: Ollama
  `neon-brass-gemma-v2f` think:false, Ollama `qwen3.5:9b` default.
- **Opponents: scripted:normal primary, scripted:easy secondary**, not
  hard+normal. Wave 1 vs hard+normal produced zero score variance — no
  signal for a strategy axis to move. Easy/normal is where wins become
  measurable. One hard cell kept (best Stage-A config vs scripted:hard) as
  a stretch check.
- **Staged factorial** instead of the full 3×3×2 × 2 models × 2 opponents ×
  3 seeds × 2 sides = 432 matches (too many serially at ~6.5 min/match
  measured in Wave 1):
  - Stage A: economy floor (workers 6/10/14) × aggression timing (attack at
    army 6/10/15), infantry-only, × 2 models × scripted:normal × seeds 1–3
    × both sides = 108 matches, v2@12000. Cell order randomised per model
    (seed 20261222), models interleaved.
  - Stage B: unit mix — tank-leaning rerun of the best and worst Stage-A
    cells per model (the infantry-heavy arm is the Stage-A cell itself),
    same conditions = 24 matches; plus best cell overall vs scripted:easy
    and vs scripted:hard = 12 matches.
  - Stage C: 3 bots authored via the game's define-bot skill
    (`.claude/skills/define-bot` in the game repo) with distinct doctrines —
    economy-max, timing-attack, harassment — on the v2f think:false seat,
    validated, vs normal+easy, seeds 1–3, both sides = 36 matches. This
    replaces §4's parameter-defined scripted control bots: the question as
    run is whether authored doctrine text moves outcomes, so the bots are
    LLM profiles like every other cell. Authoring prompts are the profile
    texts themselves, generated by `system/gen_profiles_wide2.py` (the
    generator is the record; doctrine texts are in the BOTS table there).
- **Profiles**: one file per cell, `wide2-<model>-w<workers>-a<army>[-tank].md`
  in `system/profiles/`, strategy text stating floor/timing/mix explicitly
  (worker target with stop-and-replace rule; do-not-attack-until threshold
  with attack-as-soon-as rule; infantry-only forbids factory/tanks,
  tank-leaning requires factory + ≥half of new army units tanks). All 39
  profiles (36 cells + 3 doctrines) validated with
  `harness/profiles.py validate` before any match (exit 0, 2026-12-22).
- **Execution fidelity is a headline metric**, per cell: workers@2000/4000
  vs target, army size at first attack vs threshold, tank share vs mix
  clause. A strategy axis the model cannot execute is a finding, not a null.
- **Selection rule** for Stage B best/worst (fixed before Stage A runs):
  score, then survival median, then workers@4000, then army_max, all
  descending; computed by `system/wide2_metrics.py`.
- Metrics per cell: W-D-L, survival ticks, workers@2000/4000/max, max army,
  first-attack tick+army, tank share end/max, rejection rate, valid-decision
  rate, latency median/p90, decisions/match. Main effects per axis from the
  Stage-A factorial (mean of cell means), per model and pooled — reported
  in `docs/wide/wide2-results.md`, updated per cell.
- Execution: `system/wide2_runner.py`, one match at a time, foreign-match
  overlap quarantine (Wave 1 rule), replay-verify before counting, portal
  courtesy between cells (yield to Casey interactive), dashboard Wave 2
  round via `league.py _rounds`, results pushed per cell/stage.
- Cloudflare-plane candidates flagged, nothing built Cloudflare-side:
  Wave 2 cell table + fidelity gaps as a public "can prompt strategy move a
  local model" page; best-cell replay in R2 with the plane's viewer;
  per-cell trait state if a public league follows.

## 5. Wave 3 — think-cap Pareto

**Falsifiable question.** Is there a think-cap (`max_think_ms`) at
which a seat keeps ≥90% of its uncapped score while cutting median
decision latency by ≥40%? (Null: score and latency trade off smoothly
with no knee, or score collapses before latency improves.)

**Design.** Caps {500, 1000, 2000, 4000, uncapped} × 3 models (top-3
Wave 1 by pooled score among seatable seats with rejection rate
< 0.5), best Wave 2 cell per model (or balanced if Wave 2 null),
scripted:hard + scripted:normal, seeds 1–3: 60 matches per model.
Cap is set via the profile/controller `max_think_ms` field, the same
mechanism round 2's A/B used at 2000 ms. Gemma serving switches to
the serving-config recommendation here if one has landed (§2.4), and
the switch is itself recorded as a condition change between Wave 1
and Wave 3 Gemma cells.

**Conditions.** Common conditions. Uncapped means the harness default
(20000 ms in round-2 configs), named explicitly in the manifest so
"uncapped" is a number, not a vibe.

**Metrics.** Per (model, cap): score, latency median/p90,
`cost_ticks` share, timeouts, rejection rate. Pareto frontier per
model plotted score-vs-latency; knee = smallest cap within 90% of
uncapped score.

**Gating.** The knee cap per model becomes that seat's default for
Waves 4–5. If no knee exists for a model (null holds), the model
keeps its Wave 1 latency and Wave 4/5 designs must budget for it.

### 5.1 Wave 3 as run — deviations from §5 (recorded 2026-12-23, before first match)

Wave 1/2 verdicts this design builds on: 11 seats all 0-0-12 vs
hard+normal (Wave 1); economy conversion separates and only the SFT
Gemmas convert; think-off v2d/v2f ≥ think-on v2g. Numeric strategy
targets in prompt text are not executed by either Wave 2 model (v2f
overshoots every worker target to ~18; qwen35 never leaves 4 workers);
a whole-doctrine rewrite (timing-attack) moved behaviour and produced
the programme's only LLM win (vs easy). Balanced profile stands (no
Wave 2 cell adopted), so Wave 3 runs wide-balanced text verbatim.

Falsifiable claim as run: there is a think-cap where a slower, smarter
model beats a faster, shallower one — the latency/score Pareto frontier
has an interior knee, pre-registered as ≥90% of uncapped score at ≥40%
median-latency cut. Because score was identically zero in Waves 1–2,
the knee test is reported on score (degenerate if uncapped score is 0,
flagged as such) and on survival (≥90% of uncapped median survival at
≥40% latency cut) alongside.

Deviations, with reasons:

- **Subjects**: wide-qwen35 (4.7 s/decision uncapped, validity 0.884,
  economy failure — does capping buy decision frequency that
  converts?), wide-gemma v2g think-ON (the serving contrast; think-off
  v2f Wave 1 numbers are the cap→0 reference), wide-llama32 (711 ms,
  fast/shallow frontier anchor; caps mostly non-binding is a recorded
  finding, not forced). Not §5's "top-3 Wave 1 by pooled score" — all
  pooled scores were 0.0, so seats are picked for frontier coverage.
- **Opponents: scripted:normal primary** (seeds 1–3, both sides, 6
  matches/cell; 15 cells = 90 matches), **scripted:easy secondary**
  for the best cell per model (18 matches), **scripted:hard stretch**
  for the overall best cell (6 matches). Not §5's hard+normal: Waves
  1–2 vs hard+normal produced zero score variance, so there is no
  signal for a cap to move; normal/easy is where wins and survival
  differences are measurable. Selection rank (fixed before Stage A):
  score, survival median, workers@4000, army_max, all descending
  (`system/wide3_metrics.py`).
- **Serving-config adoption**: `system/results/serving-config.md`
  "Recommended configuration" is still _(pending measurement)_ at wave
  start — no recommendation has landed, so there is nothing to switch
  to and no conflict with the cap sweep. Adopted exactly: the only
  fully measured row, Ollama q4_0 authors' GGUF
  (`ollama:neon-brass-gemma`), with `think: true` set explicitly in
  the Gemma profiles. Note the harness lite/rules seat defaults
  `think` to false when a profile does not set it (verified in Wave 1
  traces: every seat ran think:false, max_tokens 384), so Wave 3
  Gemma think-ON is a real serving change from Wave 1 wide-gemma, and
  the uncapped think-on cell is its own baseline; Wave 1 v2g/v2f
  think-off numbers are reference points, not the same serving.
  qwen35/llama32 keep Wave 1 serving (think absent = lite default
  false). Resident services never evicted; contention discipline as
  §2.4.
- **Cap mechanism (measured, not assumed)**: `max_think_ms` aborts the
  whole decision call at the cap — on timeout the controller returns
  no commands and latency = cap (`game/ai/llm_controller.gd`,
  `docs/ai.md`). It does not truncate thinking and let the model
  answer; a binding cap is an empty decision bought at cap latency.
  Achieved latency (med/p90), timeout rate, decisions/match and
  cost_ticks share are therefore measured per cell, not just the
  requested cap. A cap that does not bind, or binds into empty
  decisions, is a finding.
- **Cap 500 expression**: the profile parser floors `max_think_ms` at
  1000 (`MAX_THINK_RANGE` in `game/ai/bot_profiles.gd`), so cap-500
  profiles carry no cap field; the runner generates each batch with
  `profiles.py league --dry-run`, asserts/sets the cap in
  `batch.json` (the controller config actually read), then runs
  `run_batch.py`. Shared game code is not patched mid-wave. Uncapped =
  20000 ms explicit.
- **Profiles**: `wide3-<model>-cap<500|1000|2000|4000|uncapped>.md`
  generated by `system/gen_profiles_wide3.py`, wide-balanced text
  verbatim, all validated before any match. Model blocks run qwen35,
  gemma, llama32 (interim report after qwen35); cap order randomised
  per model (seed 20261222) to spread box drift.
- **Metrics per cell**: W-D-L + score, survival, achieved latency
  med/p90, decisions/match, workers@4000, max army, rejection rate,
  valid-decision rate, timeouts + timeout rate, cost_ticks share,
  thinking-chars median. Pareto curves (achieved latency vs score;
  latency vs survival) with all 15 cells + Wave 1 reference points.
- **Execution**: `system/wide3_runner.py`, one match at a time,
  foreign-match overlap quarantine (gemma-lane scenario drills are
  match-gated and yield once a match is live — Wave 2 rule),
  replay-verify before counting, portal courtesy between
  cells (yield to Casey interactive), dashboard Wave 3 round via
  `league.py _rounds`, results pushed per cell/model-block.
- **Cloudflare-plane candidates flagged, nothing built**: the Pareto
  chart + per-cell table as a public "price of thinking time" page;
  best-cell replay in R2 with the plane's viewer; per-cap trait state
  if a public league follows.

## 6. Wave 4 — rejection-filtered SFT loop

**Falsifiable question.** Does fine-tuning on accepted commands from
winning traces cut the target seat's rejection rate by ≥30% relative
while holding fixed-state decision agreement within 0.02 of baseline?
(Null: rejection is mostly `cant_afford` economy error, which
command-level SFT cannot fix — the Wave 0 audit predicts this null is
live, which is why the wave is gated and capped.)

**Design.** Maximum two iterations. Iteration: (1) harvest SFT pairs
(state → accepted command set) from winning traces of Waves 1–3,
excluding any decision whose command set contains a rejection;
(2) LoRA fine-tune the target seat (best Wave 1 seat; Gemma unless
Wave 1 gating re-argued it); (3) evaluate on the fixed 300-item
decision eval (3 seeds) and a Wave 1 replay block (same opponents,
seeds 1–3). The Gemma lane's existing SFT dataset (2,125 rows) and
LoRA notes (`system/results/gemma-lora-notes.md`) are inputs, not
duplicates: Wave 4's filter is rejection-based, theirs is
failure-analysis-based; both provenances are recorded per row.

**Conditions.** Training runs only in booked GPU blocks with no
league live. Eval conditions identical to census probe (temperature
0.7, per-item seeds). No iteration may change the strategy text —
training is the only variable.

**Metrics.** Rejection rate (league block), agreement / valid-call /
parse / plan rates (fixed eval), score vs baselines, latency
(regression check), `cant_afford` share of remaining rejections.

**Gating.** Enter Wave 4 only if the target seat's Wave 1–3 rejection
rate exceeds 0.20 (below that, rejection is not the binding
constraint and the wave is skipped with the reason recorded). Stop
after iteration 1 if agreement drops >0.02 or rejection falls <10%
relative; hard stop after iteration 2 regardless. A stopped loop is
a result, not a failure to hide.

## 7. Wave 5 — coaching uplift and new drills

**Falsifiable question.** Does coaching (advisor block on, plus a
pre-match strategy brief derived from Wave 2's best cell) lift a
seat's league score by >1/12 against the same seat uncoached, with
serving and strategy text otherwise identical? (Null: coaching
changes drill behaviour but not league outcomes.)

**Design.** Two new drills targeting the Wave 0 separators, built
before the league block and validated for discrimination (scripted
ceiling vs current-LLM floor must differ): (a) *economy-ramp drill* —
reach 14 workers by tick 2000 from the standard start; (b)
*army-mass drill* — field 12 units including ≥3 tanks by tick 4000.
Coaching condition: advisor on (`advisor: true`, off in all round-2
configs) + brief; control: advisor off, no brief. Both conditions on
the top-2 Wave 1 models at their Wave 3 knee caps, scripted:hard +
scripted:normal, seeds 1–3 (48 matches). Drill scores measured before
and after coaching exposure per seat.

**Conditions.** Common conditions. The brief is fixed text, checked
in; no per-match adaptation (that would be a different wave).

**Metrics.** League score delta (coached − control) per model; drill
scores pre/post; fidelity metrics (workers@2000, tank share) as the
mechanism check — if score lifts without fidelity moving, the lift
is not coaching-the-separators and must be reported as unexplained.

**Gating.** Coaching becomes the default seat configuration for any
future league only if the delta clears >1/12 on at least one model
with the fidelity mechanism moving in the same direction. Drills
enter the standing drill battery only if they discriminate
(scripted ceiling − LLM floor ≥ 20% of scale).

## 8. Wave 6 — cross-box (gated on ProArt)

**Falsifiable question.** Does the Thor league ordering survive a
change of box and serving path — specifically, does the best Thor
seat, re-seated on the ProArt (rendered client, cloud API model per
the fleet plan), hold its score against the same scripted baselines?
(Null: ordering is a Thor-serving artefact.)

**Design.** ProArt runs the rendered seat (`proart/install-proart.ps1`
in the repo) with a cloud model; Thor hosts the league server
(`ws://192.168.0.78:8799`, lockstep already proven same-box). The
ProArt seat plays scripted:hard + scripted:normal, seeds 1–3, plus a
head-to-head block against the best Thor seat. LAN dashboard
(`thor.local/neon-brass`) is the spectating surface.

**Conditions.** Wave 6 does not start until the ProArt is awake and
the install script has run — waking the box is Casey's desk act, and
the wave is recorded as blocked-on-hardware until then, not worked
around. Cloud model identity, cost per match and latency are
recorded per match; `--allow-paid` is required by the harness and is
only given under Casey's explicit direction for this wave.

**Metrics.** Score vs baselines (comparable to Wave 1 by design),
cross-box latency distribution, lockstep hash agreement rate,
cost per match.

**Gating.** Terminal wave: its output is a portability verdict, not
an input to further waves. If the ProArt remains dark, the programme
closes at Wave 5 with Wave 6 recorded as not run.

## 9. Cloudflare-plane candidates (not built here)

The Thor stays the compute engine; nothing in this programme builds
Cloudflare-side. Outputs that are public-page-worthy when the shared
Cloudflare plane (Thor tank-ladder lane) is ready to carry them:

- **Wave standings pages**: per-wave W-D-L/score tables with replay
  hashes published alongside, so public standings are verifiable by
  re-simulation (the plane's D1 + R2 pattern).
- **Census card**: the §2.1 table as a public "which local models can
  play" page — it is the most reusable artefact Wave 0 produced.
- **Trace-mining charts**: economy/aggression/latency figures with
  the separation table, as a public analysis post.
- **Replay spectating**: Wave 1+ replays in R2 with a Pages viewer;
  deterministic lockstep makes the browser a thin client.
- **Bot trait state**: per-seat strategy-cell results (Wave 2) as
  durable cross-device bot identity, if a public league follows.

Each candidate needs only Thor-posted results; no wave's design
depends on the plane existing.

## 10. Deficits and open items at Wave 0 close

- **Census completion is window-bound.** At first push, probe60 is
  complete for the two llama-server seats, partial for Lightning
  (20/60, all empty replies), and pending for Qwen3-Coder and the
  four league-proven seats (whose census rows are complete on
  latency/rejection/validity from traces); cold loads are measured
  for Lightning only. The guarded runner
  (`system/census_gapfill_wide0.py`) continues harvesting round-2
  gaps under the `neon-brass-wide` booking; results land as
  follow-up commits. Measured constraint: round-2 intra-batch match
  handoffs are sub-second (match-transition log, 0.25 s poll), so
  gap yield inside a batch is ~0; productive windows are batch
  boundaries (replay-verify + model-warming, minutes) and
  scripted-only matches (no LLM decisions to contaminate). A
  dedicated 2-hour window at a round-2 batch boundary would finish
  everything serially and has been requested on the schedule board.
- **Smoke400 verdicts outstanding** for Lightning, Qwen3-Coder and
  the VL-30B re-check (needs sustained all-clear windows; requested
  on the board). Until they land, Wave 1's roster is the five
  confirmed seats.
- **Lightning probe failure mode** (empty content via Ollama
  OpenAI-compat) now has an evidence-backed candidate cause: the
  serving-config record shows Ollama's OpenAI route ignores
  `enable_thinking=false` and spends ~300 of 384 tokens on
  reasoning, so a reasoning model can exhaust the eval's token
  budget before emitting calls. The smoke400 (game harness path,
  native Ollama backend with the harness think key) will separate
  serving-path failure from model failure. No serving change is
  made inside Wave 0 — the census measures seats as served; a
  think-off probe variant is a Wave 1 precondition if Lightning's
  smoke seats it.
- **Serving-config recommendation pending** (Gemma lane measuring);
  Wave 1 pins the Ollama q4_0 baseline per §2.4. If the
  recommendation lands before Wave 1 starts, §2.4 is amended by
  commit before any Wave 1 match runs.
- **Probe latency includes eval.py startup** (~0.3–0.5 s per item)
  and, for Lightning, possible model-reload waits between items;
  league-trace latencies remain the decision-latency source of
  record for proven seats.
- **Trace-mining separation is observational**: winner/loser medians
  confound model identity with strategy (24 LLM wins are mostly
  Gemma). Wave 2 exists to convert these correlations into causal
  cell effects; nothing in §2.2 should be quoted as causal.
