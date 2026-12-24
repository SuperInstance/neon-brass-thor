# Wave 4 verdict — rejection-filtered SFT transfer loop

Question: can rejection-filtered SFT on Thor traces teach a
non-converting base model to convert economy, measured under Wave 1
conditions? Subject base `gemma3:4b` (transfer seat; Gemma lane owns
the SFT-checkpoint correction LoRA, not duplicated). Two iterations,
max per design; both evaluation blocks 18/18 replay-verified.

| seat | valid | workers@4000 | rejection | W-D-L | survival med | lat med/p90 ms |
|---|---|---|---|---|---|---|
| base gemma3:4b | 0.0349 | 3.5 | 0.1523 | 0-0-12 | — | 1447/2070 |
| iter1 `wide4-gemma3-sft1` | **0.7965** | **10.5** | 0.1335 | 0-0-12 | 7,822 | 1335/2819 |
| iter2 `wide4-gemma3-sft2` | 0.7888 | 7.0 | 0.1541 | 0-0-12 | 8,122 | 1329/2140 |
| SFT ref v2f | 0.7607 | 18.0 | 0.2627 | 0-0-12 | — | 969/1733 |

## Verdict

**Format + economy conversion transferred; military conversion did
not. Iteration 2 regressed the primary economy gate — delta flattened,
loop stops at 2.**

- Iteration 1 (3,150 donor rows v2d/v2f/v2g + league, clean/corrected
  rejection filter, LoRA r16, 2 epochs) passes both pre-registered
  gates: valid 0.035 → 0.797 (gate ≥0.5, above SFT reference 0.761),
  workers@4000 3.5 → 10.5 (gate ≥10). Rejection 0.134, half the SFT
  rate; cant_afford only 4.8% of rejections — the SFT family's
  resource-blind ordering class did not transfer with the behaviour.
- But army conversion failed completely: barracks built, factory
  almost never attempted, infantry 12 attempts all pop_cap, **zero
  military units in 24 matches across both iterations**. Attack orders
  are issued to workers. New dominant failure classes are unit-id
  grounding (not_owner + bad_args) and gather spam.
- Iteration 2 (713 rejection-filtered self rows + 2,282 donor replay
  oversampled for military classes, 1 epoch lr 5e-5 from iter1)
  improved survival (7,822 → 8,122) and p90 latency but regressed
  workers@4000 (10.5 → 7.0) and rejection (0.134 → 0.154), and
  infantry attempts went to zero. Self-distillation on own traces
  entrenches the worker-only attractor; donor military rows do not
  fire in self-generated states (distribution shift + pop-cap timing
  is the binding constraint, not data absence — donor rows carried
  861 infantry train calls).
- No wins in either iteration (all Wave 1 seats also 0 vs scripted);
  survival is the only outcome axis that moved in iter2.

## Method note (reusable)

Full-sequence LoRA training at seq 5–6.8k memory-thrashes the Thor
(RSS ~63 GB, GPU util 0; box rebooted once). **Prefix-cache
detached-prompt training** (`wide4_train2.py`) works: cache the
identical 4,299-token system-prefix KV once, clone per row, prefill
state suffix under no_grad, fwd/bwd only target tokens. 788 steps in
4,850 s, ~11 GB, portal latency untouched. Truncated gradient
(prompt encoding detached) is the recorded deviation; results show it
suffices for format+economy behaviour.

## PM-AR / Cloudflare notes

- Iter1 adapter passes gates → noted in `gemma-lora-notes.md` as a
  PM-AR "conversion" basis candidate (on gemma3:4b base, r16).
- Cloudflare candidates (flagged, nothing built): economy-curve +
  per-iteration table as a public plane panel; adapter basis-bank
  manifest. Serving stays Thor-local.

## Deficits

Seed overlap donor/eval; no scripted-teacher DAgger rows (scripted
traces carry no user_prompt); q4_0 tuned vs q4_K_M base quant
difference; unsloth mirror weights (google gated); detached-prompt
gradient; best-frame is trace-rendered (game render route broken,
Wave 3) and shows economy peak because army stayed 0; decision-eval
agreement not run (league metrics are the gates); Thor reboot during
full-seq probe (residents recovered, no data loss).
