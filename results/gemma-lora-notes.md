# Gemma checkpoint — shared LoRA evidence notes (gemma-test-improve lane, for PM-AR coordination)

Checkpoint: akshayrakheja/neon-brass-gemma4-e2b-sft-v2g-c610-gguf (q4_0), served as Ollama `neon-brass-gemma`.
Authors lineage: google/gemma-4-E2B-it -> SFT v2d -> v2e c540 (DAgger 1) -> v2f c360 (hard-bot imitation) -> v2g c610 (DAgger 2). Each stage a fresh LoRA r32/alpha64 on merged weights of the previous.
Authors judged decision eval (bf16 merged, H100, 3 seeds, temp 0.7): agreement 0.291, valid 0.990, parse 1.000 (base E2B-it: 0.080/0.682/0.743).
Authors games (q4_0 GGUF, L4, held-out seeds, 10/opponent): easy 2W, normal 0W, hard 0W.

## Thor league evidence (round-2 v2@12000, recomputed from manifest; 30 Gemma matches)
- vs LLM seats: llama 5W-0L-1D, nemotron 6W-0L-0D, qwen35 5W-0L-1D.
- vs scripted: hard 0W-6L, normal 0W-6L. Mean returns vs scripted (1.85 hard / 2.70 normal) beat the authors L4 numbers (1.06 / 1.91) at our longer tick budget.

## Failure classes (36 matches analysed, traces; script: system/gemma-eval/analyse_gemma.py)
1. Resource-blind ordering — 64% of 3,275 rejections are cant_afford; train+build = 92% of rejected tools. Plus pop_cap 469, queue_full 219, bad_placement 207, dead 133. Systematic and state-conditioned: the model issues production orders without tracking brass/pop/queue. NOTE: the decision eval does not check brass, so eval agreement will not see this class; league rejection rate is the metric.
2. Economy throughput — gathered 0.76x scripted in losses; first factory median tick ~6,100-7,300 vs scripted ~4,000-4,200; builds lab but ~never researches; over-builds barracks (21-27 vs 11-15) and sensors (10-11 vs 3).
3. Combat exchange — value_destroyed/value_lost 0.61 in losses; retreat drill 6.0 corroborates weak pull-back discipline.
4. Latency — median ~1.0s/decision on v2, cost_ticks share 0.77 of match ticks; orders apply ~15-30 ticks stale, feeding dead/not_visible rejections.

## LoRA justification + plan (Phase 2 step 7, gated on profile/think-cap deltas first)
Class 1 is the LoRA target: systematic, state-conditioned, unlikely to yield to profile text on an SFT model (profile variants ledger/factory/discipline A/B will test that cheaply first).
Data routes, cheapest first:
 (a) Rejection-filtered self-distillation: Gemma decisions from Thor traces with zero rejections in winning/competitive matches, formatted as SFT rows (rules system prompt + state -> PLAN + tool calls). Thousands of rows already on disk.
 (b) DAgger-style correction: replay Gemma states from loss traces; label with scripted-teacher continuations via the harness training-data route (docs/harness.md) — mirrors the authors own v2g recipe.
Base weights: download merged bf16 (akshayrakheja/neon-brass-gemma4-e2b-sft-v2g-c610-merged), fresh LoRA r32 on top; or base E2B-it + authors public SFT data (akshayrakheja/neon-brass-sft-v1) + our correction rows. Downloads serial + hash-gated.
Gates (authors style): decision-eval agreement no more than 0.01 below the c610 GGUF Thor baseline; league rejection rate down materially (target: cant_afford share halved); W-D-L vs scripted:normal/hard at v2@12000 improved or return improved. A variant that fails gates is a clean negative, dropped.
PM-AR overlap: this LoRA is a single-model correction, not a basis bank. If PM-AR wants strategy bases, candidate bases from this lane: c610 (balanced SFT) and any gated correction LoRA that passes. Shared evidence: this file + system/gemma-eval/ outputs.

Status 2026-12-19 20:45Z: decision-eval battery running (guarded); drills10 queued; profile variants + think-cap profiles written+validated; LoRA data build starts only after profile/think-cap deltas are measured.

## PM-AR basis-bank spike evidence (pm-ar-rd lane, 2026-12-19 ~21:00Z)

Measured on the published adapters (v2f-c360, v2g-c610 safetensors, sha256-verified vs HF LFS oids; streamed per-module, script + results in SuperInstance/pm-ar experiments/lora_spike.py):
- cos(deltaW_v2f, deltaW_v2g) = 0.075 — successive SFT rounds near-orthogonal in weight space (v2g relative to v2f-merged). Parallel strategy bases have every chance of clearing a |cos| <= 0.3 orthogonality gate.
- ||deltaW||2: v2f 5.11, v2g 4.98. Energy MLP-dominated (gate+up ~64% of squared norm); k/v small.
- Effective rank of largest module ~8.2-8.7 of r=32 — r8-16 bases likely suffice for strategy variants (2-4x smaller/faster than r32).
- Bank storage: 5 adapters = 483 MB. Divergence-guard L2 factorises through the 5x5 Gram matrix (precompute streamed ~22s CPU); implemented + tested in pm_ar/adaptation/peft_backend.py.
- PM-AR needs PARALLEL strategy bases on a common base (rusher/turtle/balanced/harasser/sieger), trained on strategy-filtered trace data. This lane's correction LoRA (class-1 resource-blindness) is a natural extra basis ("discipline") if it passes its gates — mixture can then trade strategy vs discipline weight per opponent.
- Cross-validation note: failure class 1 above is exactly what PM-AR's prompt-level build_rejections trait + weakness clause targets; E2 H2 (rejection-rate decline across the series) tests the prompt route on qwen while this lane tests the weight route on Gemma. Same metric (league rejection rate, cant_afford share), comparable verdicts.
- Serving coordination: PM-AR A/B adopts system/results/serving-config.md when published (from the next series boundary if it lands mid-series; recorded in each batch config).

## Wave 4 transfer seat evidence (neon-brass-wide, 2026-12-24)

Rejection-filtered SFT distilled into base gemma3:4b (text protocol),
LoRA r16/alpha32, prefix-cache detached-prompt training
(system/wide4_train2.py; full-seq training memory-thrashes the Thor).
Iter1 (3150 donor rows v2d/v2f/v2g+league, 2 epochs lr1e-4, 4850s):
valid 0.0349->0.7965, workers@4000 3.5->10.5, rejection 0.1335,
0-0-12, 18/18 replay-verified (batch wide4-iter1). cant_afford only
4.8% of rejections - class-1 resource-blind ordering did NOT transfer.
Army conversion failed: zero military units trained in 24 matches
(infantry pop_cap; iter2 self+replay-military regressed workers@4000
to 7.0, survival up 7822->8122). Iter1 adapter (wide4/lora-iter1/final,
served wide4-gemma3-sft1 q4_0) passes gates: PM-AR "conversion" basis
candidate on gemma3:4b base. Detail: docs/wide/wide4-verdict.md.
