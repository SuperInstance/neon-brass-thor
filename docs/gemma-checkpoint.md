# The authors' Gemma checkpoint on the Thor: test, failure analysis, improvement

Checkpoint: `akshayrakheja/neon-brass-gemma4-e2b-sft-v2g-c610-gguf` (q4_0 GGUF of SFT v2g c610, the final DAgger round of the Neon Brass authors' Halo entry), served on the Thor as Ollama model `neon-brass-gemma`. Casey directed this test-and-improve pass on 2026-12-19, then amended it the same day: tested with several agents, and improved on the back end for Jetson specifically. This document is the programme record, written as the work happens; findings land here as they cross-check (two independent seats agreeing, or one seat plus primary evidence). League numbers are replay-verified before they count, and reused cells are labelled as reused.

Programme structure: five independent seats — (a) decision-eval runner, (b) latency/throughput profiler, (c) failure-trace auditor, (d) prompt red-teamer, (e) TensorRT/MLC spike — each writing signed findings in `docs/gemma-eval/findings-*.md`; the coordinator verifies and cross-checks. Shared serving evidence: `results/serving-config.md`. Shared LoRA evidence with the PM-AR lane: `results/gemma-lora-notes.md`.

## What the authors published

Lineage: `google/gemma-4-E2B-it` -> SFT v2d (scripted league wins) -> v2e c540 (DAgger round 1) -> v2f c360 (hard-bot imitation) -> **v2g c610** (DAgger round 2). Each stage a fresh LoRA (r32, alpha 64) on the merged weights of the stage before.

Judged decision eval (`eval_v2.jsonl`, 300 held-out states, 3 seeds, temperature 0.7, bf16 merged weights on one H100):

| Model | Agreement | Valid call rate | Parse rate |
| --- | --- | --- | --- |
| google/gemma-4-E2B-it | 0.080 | 0.682 | 0.743 |
| **SFT v2g c610** | **0.291** | **0.990** | **1.000** |

Games on held-out eval seeds (q4_0 GGUF in llama.cpp on one L4, 10 games per opponent): c610 won 2 vs easy, 0 vs normal, 0 vs hard; mean returns 4.02 / 1.91 / 1.06.

## League at finishing budgets (Thor)

Round 2 phase 1 (v2 Depth, 12,000 ticks, seeds 1-3, both faction orders; reused cells, recomputed from the batch manifest, 90/90 replays verified):

| Opponent | Gemma W-L-D | Mean return | Rejection rate |
| --- | --- | --- | --- |
| llama32-turtle | 5-0-1 | 4.26 | 28.5% |
| nemotron30-balanced | 6-0-0 | 4.65 | 26.0% |
| qwen35-rusher | 5-0-1 | 4.77 | 28.3% |
| scripted:normal | 0-6-0 | 2.70 | 24.4% |
| scripted:hard | 0-6-0 | 1.85 | 22.0% |

Rejection rates are per-command, recomputed from traces 2026-12-23 (the first
published column divided rejected by accepted instead of by total commands —
W-L-D and mean returns were and are exact; seat (c) pooled v2|scripted 23.2%
matches the corrected definition).

Median decision latency 978 ms (seat (b), trace-mined over 9,296 v2 decisions; p99 3,353 ms — the thinnest tail of any LLM seat; zero timeouts in 10,041 decisions). The checkpoint dominates every LLM seat on its home ruleset and loses every game to the scripted bots — the same shape as the authors' L4 results, with better mean returns at our longer tick budget (normal 2.70 vs their 1.91; hard 1.85 vs 1.06). The LLM-seat wins flatter it: the LLM opponents' economies collapse harder (llama built 0 units in 7 of 8 matches; qwen built 82 barracks on 4 workers). Scripted matches are the only real test.

v1 at 15,000 ticks: round-2 phase 3 covers seeds 1-2; this lane adds scripted:normal seeds 1-3 and seed-3 cells vs hard/qwen/llama. _(pending)_

## Failure analysis (cross-checked)

Two independent pipelines — the coordinator's `analyse_gemma.py` and seat (c)'s audit (`docs/gemma-eval/findings-audit.md`) — produced identical counters over 36 matches (12,645 commands, 3,275 rejections, every error/tool count). The findings below are the cross-checked set; seat (c)'s deeper derivations are cited where they supersede the coordinator's first pass.

1. **State-tracking failure is the core defect.** 25.5% of commands are rejected (model-attributable), and **80.7% of rejections were knowably wrong at decision time** — the deciding fact was in the observation. `cant_afford` 2,081 (staleness accounts for 0), `pop_cap` 469 (67% with no depot even under construction), `queue_full` 219/219 with the queue already 5/5 visible. Feedback is not the excuse: the rejection line was present in 2,820/2,820 post-rejection prompts, and the model repeats doomed orders anyway (313 loops of >=3 retries within 10 decisions). Rejection rate does **not** explain losses — it is lower vs scripted:hard (23.2%) than vs Qwen (27.6%).
2. **Infantry-only production.** Accepted trains across 36 matches: infantry 1,244, worker 637, tank 16, siege 7, **antiarmor 0, raider 0, drone 0**. Army value at tick 8000 in losses: 90% infantry vs scripted's 42/34/12/12 mix. Factory completes at median tick 6,540 vs scripted 4,672 (~1,900 ticks late on a completed-building basis) and never completes in 6 of 14 losses. Labs are built and then not researched (1 tech in 14 losses); barracks (21-27 vs 11-15) and sensors (10-11 vs 3) are over-built.
3. **No retreat, blind pushes — partly prompt-induced.** 66 offensive orders below 0.8x visible strength ratio (scripted: 5); median push exchange 0.40 vs scripted 2.2. In 19 field-danger episodes the model moved toward home 3 times and attacked 44 times. Correction (seat d drills, 2026-12-20): the retreat-drill failure under balanced orders is caused by the orders, not a capability gap — with no strategy text the checkpoint scores 83.3 with 3 wins on retreat_wounded v1 vs balanced orders' 7.8 and 0 wins (v2: 86.7 vs 81.8). League traces above also ran under balanced orders, so how much of the league combat-exchange failure is prompt-caused is exactly what the L2 no-prompt bracket decides.
4. **Draws are closing failures, not near-misses.** The llama draw had zero attack orders in 12,000 ticks (abandoned depot -> population pinned -> army stuck at 5 -> attack template never fires). The qwen draw: army 1,786 vs 0, one push at a hallucinated defence point.
5. **Plans are consistent but ungrounded.** 41/54 sampled PLANs are internally consistent, yet 24/54 sampled decisions contain a knowably doomed order — 20 of them exactly what the plan asked for. A consistency audit passes this checkpoint; a grounding audit fails it.
6. **Loss classes (14):** production starvation 8, composition/trades 5, mixed 1. Every loss contains the composition failure; the class marks which failure became irreversible first.
7. **Harness gap (not model fault).** 205/207 `bad_placement` rejections are information-absent: `build_spots` never offers 1x1 spots (sensors), yet the rejection text tells the model to try `build_spots["1x1"]`. Fix deferred until after the Phase-1 battery (changing it mid-measurement would shift the baseline); it will land with its own before/after delta.

Throughput tax: Gemma lands 29.9 accepted orders per 1,000 ticks vs scripted's 74.2, and spends a median 73.5% of sim ticks with a decision in flight — the game is think-bound for this seat, so latency cuts convert almost one-for-one into decision frequency.

## Thinking mode: eval route on, league off (corrected 2026-12-21)

Seat (a) found that Ollama's OpenAI route ignores `enable_thinking: false` for this model: ~300 of the 384-token eval budget burns on hidden reasoning before any tool call is emitted. The authors' published run had thinking **off**, so the llama-server arm (which honours the kwarg) is the apples-to-apples eval comparison. That finding stands on probe evidence.

The coordinator's first widening of it — that the league also played thinking-on — was **wrong**, and seat (b) corrected it on primary evidence: `tokens.reasoning` is 0 for all 25,471 league-b decisions and completions cap exactly at 384. Coordinator re-verification (12,517 Gemma decisions: 0 with reasoning > 0, max completion 384) confirms. The mechanism: `llm_controller.gd` in lite mode (the league seat config) sets `client.extra["think"] = false` and `max_tokens = 384` before the Ollama client ever sees the config, overriding the client's own think=true default. The coordinator had read the client but not the controller sitting in front of it. League Gemma was effectively thinking-off all along; `tokens.completion` is total generated tokens.

What survives: profiles genuinely could not set `think` (no parser key), so the harness fix — a `think` profile key (true/false/low/medium/high) in `bot_profiles.gd`, validated with the game's profiles tool (50 profiles, 0 errors), published on the SuperInstance game fork branch `gemma-think-key` — remains the way to override the controller default for experiments. The L0 bracket (`gemma-sft-balanced-nothink` vs scripted normal+hard) is reframed as a **null-confirmation bracket**: pre-registered prediction is no material difference from baseline; a difference would refute the controller-default reading. Seat (b) also measured thinking's cost where it does occur: think:true costs ~7x wall time on eval-style prompts (25.3 s vs 3.6 s), prompt-length-independent.

## Decision eval on the Thor (GGUF as served)

Route: the authors' `halo_task` scoring (`score.py`/`items.py` unmodified), same items (`eval_v2.jsonl`, sha256 ff26cdee... verified against the dataset SHA256SUMS), same per-item seeding, temperature 0.7, 3 seeds. Arms: Ollama q4_0 (thinking-on via the OpenAI route, as the authors' backend sends it), llama-server q4_0 (thinking off via `chat_template_kwargs`, the apples-to-apples arm vs the published 0.291), then serving variants (flash-attn, KV type, context), quant variants, and observation-trimming levels.

Verified so far (seat a): no context truncation on the Ollama route (item 0 = 5,826 tokens vs 16,384 context); per-item seeding reproducible; trim levels built validity-preserving (T1 -12%, T2 -27%, T3 -50% of state text). Throughput is bounded by inter-match gaps until round 2 ends — no 300-item run completes inside round 2 (deficit D3 in findings-eval.md); completion is gated on `round2.done`, after which routes run at full speed (~3-10 s/item). Prefix agreement on accumulated rows is an unbiased early estimate (items verified shuffled) and is reported as signal only, never as a run result.

Results (seat a, complete 2026-12-23; 39 run summaries; coordinator spot-recomputed
seed means from rows — exact match). 3-seed means unless s0:

| Arm | Agreement | Valid | Parse |
| --- | --- | --- | --- |
| authors bf16/H100 (thinking off) | 0.291 | 0.990 | 1.000 |
| gemma Ollama OpenAI route (thinking on) | 0.0399 | 0.9436 | 0.2411 |
| gemma Ollama native think:false | 0.2391 | 0.9701 | 0.9900 |
| llama-server q4_0 base | 0.2324 | 0.9649 | 0.9989 |
| llama-server fa-off | 0.2363 | 0.9497 | 1.0000 |
| llama-server KV q8_0 (s0) / ctx16384 (s0) | 0.2549 / 0.2529 | 0.9491 / 0.9699 | 1.0000 |
| trim T1/T2/T3 (s0) | 0.1506 / 0.1406 / 0.1367 | 0.962 / 0.958 / 0.916 | 1.0000 |
| quant q4_k_m | 0.2225 | 0.9803 | 1.0000 |
| quant q5_k_m | 0.2830 | 0.9740 | 1.0000 |
| quant f16 | 0.3066 | 0.9835 | 1.0000 |
| quant q8_0 | 0.3112 | 0.9828 | 1.0000 |
| llama3.2:3b / qwen3.5:9b (context) | 0.0033 / 0.0031 | 0.0488 / 1.0000* | 0.9756 / 0.0111 |

*qwen valid vacuous (10 calls in 900 replies — emission fails under thinking budget;
llama fails type discipline, 879 bad_type pooled). The SFT is worth roughly +0.92
valid rate and +0.20-0.25 agreement over generalist seats on identical conditions.

Verdicts (paired per-item comparisons; CIs in findings-eval.md):

1. **Thinking is the eval-route effect.** Thinking-on collapses to 0.0399 via
   384-token budget starvation (~230/300 zero-call replies per seed); native
   think:false recovers to 0.2391, paired vs llama-server +0.007 (CI -0.010..+0.023)
   — stack residual ≈ 0. Never serve this checkpoint through a thinking-on route
   with a tight token budget.
2. **Quantization is the checkpoint delta** (-0.059 vs authors at q4_0). Paired
   pooled recovery vs q4_0: f16 +0.074, q8_0 +0.079, q5_k_m +0.051 (about
   two-thirds), q4_k_m -0.010 (q4_0-equivalent, rejected). **Serve q8_0**
   (f16-equivalent paired +0.005 at half the footprint, 61 tok/s) or q5_k_m where
   memory binds (-0.028 vs q8_0, 3.62 GB, 74.6 tok/s). Note q8_0 agreement
   (0.3112) sits above the authors' bf16 number (0.291) — within seed noise of
   it; the claim is recovery to bf16-class quality, not superiority.
3. **Serving flags:** fa-off agreement-neutral, validity-worse, prefill-costly —
   rejected. KV q8_0 neutral. ctx16384 generation-identical (300/300 replies).
   Adopt seat (b) `-c 16384 -np 1 --flash-attn on`.
4. **Observation trims rejected:** cliff at notes history (-0.102 paired), shelf
   after (T2 -0.010, T3 -0.004 incremental). History is load-bearing; the ~15%
   latency saving seat (b) priced is not worth a 0.10 agreement loss. A
   history-preserving trim cell remains untested (bounded ~-0.014).
5. **Faction decisive test:** every v2g arm's pooled Suits-Hackers residual
   includes zero (tightest native +0.010, CI -0.033..+0.052; q8_0 +0.002) while
   Suits collapse in game — seat (d) candidate (1), the price-blind prior
   amplified by Suits prices, is supported over SFT-data imbalance. Caveat:
   v2f's pooled residual +0.047 (CI +0.003..+0.089) excludes zero — the
   intermediate checkpoint carried a faction asymmetry the shipped one does not
   detectably show. LoRA prescription: price-aware rows + workers:move rows
   (0/84 Suits workers at q4_0; reachable only at q5_k_m and above) + Suits
   train rows.

## SFT-progression comparison (v2d / v2f vs v2g)

Casey directed more candidate-model downloads on 2026-12-19; the wide-experiment
programme owns them (serial, hash-gated), including the authors earlier SFT
checkpoints v2d and v2f as GGUFs. This lane reuses those files rather than
downloading separately. When they land: decision-eval screening (llama-server,
thinking off, identical arm to v2g; full 3 seeds if within noise or better), the
fixed league bracket (v2@12000 vs scripted normal+hard, seeds 1-3), and a
rejection-taxonomy comparison. The question: did the DAgger rounds reduce
state-tracking errors on Thor conditions, or only eval agreement?

Files landed (wide-acquire/, 2026-12-19): v2d q4_0 sha256 66da8ca6... verified
against the HF etag by the coordinator after round-2 warm_models reported the
tag missing from Ollama (acquisition was complete; the Ollama import was the
missing step — imported as neon-brass-gemma-v2d, warm probe answered). v2f
(v2f-c360) was already imported as neon-brass-gemma-v2f.

Screening complete (seat a): v2d 0.2032 (s0) -> v2f 0.2371 -> v2g 0.2324
(llama-server q4_0, thinking off, identical arm). v2f-v2g paired +0.005
(CI -0.017..+0.027): the DAgger rounds bought agreement and call discipline
(v2d valid 0.9697 -> v2f 0.9781 at equal-or-better agreement); the last round
is inside noise on eval agreement. Whether v2g's extra round bought league
behaviour (rejection taxonomy, closing) is what the league brackets measure.

## Drills

v2 drill files are ruleset-flipped copies of the v1 scenarios (same maps, units and goals).

Seat (d) drill evidence (fixed-latency 40, replay-verified; balanced/variants seeds 1-5, rt- profiles seeds 1-3; full table in findings-redteam.md): **no-prompt is the strongest drill profile** — retreat_wounded v1 83.3 (3 wins, rejection 0.0) vs balanced 7.8 (0 wins); near-zero rejection in 4/8 drills; one weakness, focus_fire_v2 (11.7 vs 29.0). Discipline is drill-null (retreat 6.8/51.8 vs balanced 7.8/81.8), confirming its A/B drop. Ledger and factory show no drill signal. Drills barely punish waiting (all-wait commands in 72% of decisions still score focus_fire 30.0/30.0 via auto-engage), so drill scores alone are not compliance measures. The programme 10-seed drill table (gemma + qwen reference, v1+v2, live latency) runs separately and lands here when complete.

_(10-seed table pending)_

## Jetson back-end: quant pipeline

The authors publish q4_0 only. Local quants were converted from the merged bf16 weights (f16 -> q8_0/q5_k_m/q4_k_m) after a fetch failure worth recording: the first fetch script accepted truncated curl transfers as complete (shards landed at 35% and 70% of true size; the sha256 gate caught both, so nothing downstream was poisoned). The replacement fetch resume-loops to expected size before hashing, and conversion is gated on all shard `.ok` markers plus hash re-verification. All three shards verified 2026-12-20 00:01 UTC; conversion completed 00:05 UTC: f16 9.27 GB, q8_0 4.95 GB, q5_k_m 3.62 GB, q4_k_m 3.42 GB, authors' q4_0 3.35 GB.

Serving-stack spike verdict (seat e2, complete 2026-12-20): **neither TensorRT Edge-LLM nor MLC-LLM beats llama.cpp q4_0.** TensorRT-LLM is a vendor dead end on Jetson (no wheels; NVIDIA no-support statements). Edge-LLM (the vendor Thor route) builds and serves end-to-end, with best-in-class warm TTFT (0.07-0.08 s), but decodes at 26-28 tok/s (FP16) / 38-40 tok/s (INT4-AWQ) against llama.cpp q4_0 at 83-90 tok/s; at the league-median decision its TTFT advantage is outweighed by the decode penalty (crossover ~25 output tokens). MLC-LLM builds from source and converts the checkpoint but cannot compile Gemma-4 to CUDA (TVM codegen rejects the graph dynamic stack allocation; upstream fix required). Recommendation: stay on llama.cpp/Ollama q4_0; Edge-LLM INT4-AWQ is the proven fallback. Full record: `docs/gemma-eval/findings-trtspike.md`. One open discrepancy for seat (b): llama-server decode measured 15.9 tok/s on an eval item vs ~90 tok/s for the Ollama runner in league traces — conditions differ (contention, config); the controlled comparison is seat (b)'s to settle, and it materially affects the serving recommendation. Full trade-off table: `results/serving-config.md`.

## Improvement

Cheapest first; every variant is measured on identical conditions against the `gemma-sft-balanced` baseline, replay-verified, and dropped as a clean negative if it does not beat baseline.

0. **Thinking verification bracket** (reframed 2026-12-21): `gemma-sft-balanced-nothink` vs scripted normal+hard, pre-registered null (league already thinking-off by controller default). Normal half landed 2026-12-23 (replay-verified 6/6): nothink 0-6-0, mean return 2.57, rejection 24.6%, median latency 1,034 ms vs baseline 0-6-0, 2.70, 24.4%, 979 ms — null holds. The live thinking question is on the eval route, where Ollama's OpenAI backend burns ~300/384 tokens on reasoning — measured by seat (a)'s llama-server arm.
1. **Profile variants — largely falsified at probe horizon (seat d red-team, 2026-12-20).** Forty replay-verified probe games (4,000 ticks vs scripted:easy, both factions) show profile text is a weak lever on this checkpoint: balanced orders do not beat **no orders at all** (`rt-noprompt` control); `gemma-sft-ledger` makes its target failure **worse** (rejection 0.404/0.535 vs balanced 0.106/0.178 — the text raises order volume without any affordability check the model can perform); `gemma-sft-factory` produces no factory inside 4,000 ticks; prohibitions against trained behaviours have 0% compliance (infantry, sensors, attack timing); the opening build order is prompt-unaddressable (barracks first in 40/40 games). PLAN text copies exact numerals into template slots ("toward 14/16") without behaviour following — PLAN compliance is real and behaviourally hollow. The one hint of signal is terse imperative with numeric triggers (`rt-terse`: hs rejection 0.043, n=1/faction). League-horizon confirmation brackets replace the original A/B: `rt-noprompt` + `rt-terse` vs scripted normal+hard, ledger falsification vs normal, factory + `rt-nofactory` vs normal (all v2@12000, seeds 1-3). A faction asymmetry runs through every probe (seat (c) independently found Suits starving by not attempting infantry) — lever claims are faction-split throughout. Seat (d) closed the mechanism: not observation asymmetry (byte-identical prompts, identical starting resources), but the price-blind ordering prior amplified by Suits prices (infantry 85 brass / pop 2 / 16.5 s vs Hackers 44/1/9 s; scripted pays ~35% army tax as Suits, Gemma far more because cant_afford failures multiply at Suits prices). SFT-data faction imbalance is unproven; the decisive test is faction-split eval agreement from seat (a) battery (items are 156 Suits / 144 Hackers) — faction-equal agreement plus in-game Suits collapse would prescribe price-aware LoRA rows, not faction rebalancing. (Also corrected: Suits have no sensor building in the rules — Wiretap is Hackers-only — so zero Suits sensors was rules, not behaviour.) Full record: `docs/gemma-eval/findings-redteam.md`. Consequence: the failure classes are prior-level; improvement effort moves to decoding (thinking, caps, sampling) and weights (LoRA), with prompt text retained only for coarse posture.
2. **Think-cap sweep**: `max_think_ms` 1000 / 2000 / 4000 / uncapped vs scripted:normal. Seat (b) trace evidence predicts the knee at ~4000 (Gemma p99 3,353 ms; a 2 s cap is an ablation — decisions at cap complete 0 tokens — not a lever). The sweep measures truncation damage below the knee and confirms 4000 ≈ uncapped above it.
3. **Sampling grid**: temperature 0.2 / 0.7 / 1.0, with cap interaction at 0.7.
4. **Quant/stack brackets**: llama-server q4_0 (flash-attn on/off, KV q8_0, thinking off), q8_0, q5_k_m, q4_k_m, f16.
5. **LoRA fine-tune** — the red-team result removes prompt text as a plausible mover of the state-tracking class, so the gate is now the decoding deltas (thinking, caps, sampling) only: SFT data built from Thor traces (2,125 rows: 1,723 clean decisions + 402 affordability-corrected), fresh LoRA on the merged bf16 weights, gated authors-style (decision-eval agreement within 0.01 of baseline; rejection rate down materially; league return up). The audit strengthens the LoRA case — the dominant errors are systematic and data-correctable — but training stays gated behind the cheaper deltas. Shared evidence with the PM-AR lane: `results/gemma-lora-notes.md`.

_(deltas pending)_

## Deficits (programme-level, owned)

- Eval battery starvation under round-2 match density (seat a, D1/D3): guard behaviour verified correct; throughput is gap-bound until round 2 ends.
- An orphaned guarded eval child from an earlier battery shell (coordinator's): a serial-inference hazard, killed at seat (a)'s takeover; nothing was lost (0 rows had been produced).
- Two self-inflicted guard re-checks that abandoned caught handoff windows (seat a, fixed and recorded), plus a guard false-positive from sibling process command lines (fixed: argv0 must be the godot binary).
- The first bf16 fetch's unconditional FETCH-DONE (coordinator's script): caught before conversion could fire on corrupt weights; replaced with a strict gate. A first rewrite of the gate scripts used an unquoted heredoc and exited harmlessly; rewritten via file + scp and relaunched clean.
- Thor door outage 21:58-22:11 UTC: consistent with sshd MaxStartups exhaustion under multi-lane retry load (seat a's diagnosis; backlog 98 -> 6 on recovery). Detached runners unaffected; no state lost.
- Seat (e) errored on an infrastructure restart-drain mid-build; replaced by seat (e2), which completed the spike from the same findings file and workspace (verdict above).
- Coordinator's league thinking-on claim (interim report 3, first published version of the thinking section): wrong — read the Ollama client default without the controller default in front of it. Corrected by seat (b) on trace evidence; coordinator re-verified independently. The eval-route finding and the harness fix stand; L0 reframed as null-confirmation.
- Seat (b) D-P9 (its own worst defect, owned in findings-perf.md): the first llama flash-attn A/B was invalid (both labels ran the server default config); replaced by corrected blocks with live-verified cmdlines. Do not cite the default-config difference as an FA measurement.
