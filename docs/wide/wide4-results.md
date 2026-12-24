# Wave 4 — rejection-filtered SFT transfer loop (results, in progress)

Lane `neon-brass-wide`, wave 4. Deviation from matrix §6 recorded: the
matrix target was the best Wave 1 seat (SFT Gemma); the Gemma lane owns
that correction LoRA (data built 2026-12-19, `gemma-eval/sft/`, no
`lora-out/` on disk at wave start — not duplicated). Wave 4 takes the
transfer seat: can rejection-filtered SFT on Thor traces teach a
non-converting base model to convert economy?

Subject: base `gemma3:4b` (Wave 1: valid-decision 0.0349,
workers@4000 3.5, rejection 0.1523, 0-0-12). Diagnosis from Wave 1
traces: the seat runs the text protocol (`native_tools=false`; PLAN +
`<tool_call>{...}</tool_call>` blocks) and the base model mostly emitted
unparseable ```tool fences instead — format failure first, economy
second. SFT reference (v2f, native tools): valid 0.7607,
workers@4000 18.0, rejection 0.2627.

## Iteration 1 data (built 2026-12-23, `wide4_build_data.py`)

Donors: SFT Gemma v2d/v2f/v2g Wave 1 batches (36 matches vs
scripted:hard/normal, wide-balanced text) + Gemma lane league rows
(capped 1,200, winning/competitive vs LLM seats). Filter mirrors
`gemma-eval/build_sft_data.py`: clean = zero rejected commands;
corrected = accepted subset only (dropped orders removed from target,
PLAN sanitised). System prompt = gemma3 seat's exact text-protocol
prompt; user prompt verbatim from donor traces; target PLAN +
`<tool_call>` blocks. Cap 80 rows/match, dedupe (brass band, pop, tool
tuple) ≤3.

- Rows: 3,150 (clean 2,527 / corrected 623); v2d 759, v2f 701, v2g 490,
  league-v2g 1,200.
- Calls: 4,774 — economy 2,850 (train 1,270, gather 893, build 406,
  set_rally 273, research 8) vs combat 1,924 (attack_move 974, attack
  655, move 292, use_ability 3). Economy share 60%.
- Corrected rows dropped 1,114 commands: cant_afford 502 (45%),
  queue_full 206, pop_cap 163, dead 154, not_visible 49, other 40.
- Scripted-teacher DAgger rows: not built — scripted decisions carry no
  user_prompt in traces, so labelling Gemma states needs harness
  state-text generation (not cheap); corrected rows are the DAgger-style
  component. Recorded deficit.
- Seed overlap: donor Wave 1 matches share seeds/opponents with the
  evaluation block; states diverge after the opening. Recorded deficit.

## Iteration 1 training (pre-registered)

Base weights: `unsloth/gemma-3-4b-it` bf16 (google/ gated 401),
serial single-stream fetch, sha256-gated vs HF xet hashes
(`wide4/fetch_base.sh`). LoRA r16/alpha32 (PM-AR effective rank ~8.5),
language-model modules only, lr 1e-4 cosine, 2 epochs, micro-bs 2 ×
accum 4, prompt-masked, rendering replicates the Ollama gemma3
template exactly. Merge → GGUF f16 → q4_0 → Ollama
`wide4-gemma3-sft1` (template + temperature 1/top_k 64/top_p 0.95/stop
`<end_of_turn>`, matching base). Profile `wide4-gemma3-sft1`,
wide-balanced text unchanged, think-off (Wave 1 conditions).

Gates: valid-decision ≥0.5 (from 0.035), workers@4000 ≥10 (from 3.5);
rejection, W-D-L, survival secondary. Stop rule: if valid <0.2 and
workers@4000 <6, stop after iteration 1 with diagnosis.

## Iteration 1 training (actual, 2026-12-23)

Full-sequence training at seq 5–6.8k failed on the Thor stack
(RSS 59–63 GB, GPU util 0, memory-thrash; box rebooted ~21:14Z during a
probe coinciding with ollama warm_models loading every model; residents
recovered healthy). Inference prefill of the same sequence is 1.58 s /
10 GB. Route changed to **prefix-cache detached-prompt LoRA**
(`wide4_train2.py`): system-prefix KV (4,299 tok, identical all rows)
cached once, per row clone + state-suffix prefill under no_grad, fwd/bwd
only the ~80 target tokens. LoRA gradients flow through every layer at
target positions; prompt encoding detached (truncated gradient,
recorded deviation). Token boundary at second `<start_of_turn>user`
verified exact. 788 steps (micro 1 × accum 8), 2 epochs, lr 1e-4
cosine, loss 1.48 (step 10) → ~0.10, wall 4,850 s, no pauses,
portal 0.002 s throughout. Merge → f16 GGUF → q4_0 → Ollama
`wide4-gemma3-sft1` (59 s). Smoke: exact PLAN + `<tool_call>` format,
warm latency 1.75–2.3 s.

## Iteration 1 results (batch `wide4-iter1`, 18/18 replay-verified)

Wave 1 conditions exactly (wide-balanced, v2@12000, scripted:hard +
normal, seeds 1–3, both faction orders, think-off).

| seat | valid | workers@4000 | rejection | W-D-L | survival med | lat med/p90 ms |
|---|---|---|---|---|---|---|
| base gemma3:4b | 0.0349 | 3.5 | 0.1523 | 0-0-12 | — | 1447/2070 |
| **iter1 wide4-gemma3-sft1** | **0.7965** | **10.5** | **0.1335** | 0-0-12 | 7,822 | 1335/2819 |
| SFT ref v2f | 0.7607 | 18.0 | 0.2627 | 0-0-12 | — | 969/1733 |

Both primary gates pass (valid ≥0.5, workers@4000 ≥10); valid rate
exceeds the SFT reference, rejection is half the SFT rate.
cant_afford is only 29/601 rejections (4.8%) — the SFT family's
resource-blind ordering class (64%) did **not** transfer. New failure
classes: bad_args 171 + not_owner 163 (unit-id grounding), gather spam
3,448 calls. Military production did not transfer: barracks built
(18 ok), factory 1 attempt (rejected), infantry 12 attempts all
pop_cap, **zero military units trained** (army max 0); attack calls
issued with workers. Economy+format transferred; army conversion did
not. First attack tick median 3,102 (≈ SFT 3,120).

## Iteration 2 (running)

Signal present → iteration 2 per loop design. Data
(`wide4_build_data2.py`): rejection-filtered self traces from
`wide4-iter1` (713 rows, cap 60/match, gather-only downweighted 1/3 —
1,085 dropped) + donor replay oversampled for failed classes
(1,682 rows containing train non-worker / build factory·barracks·lab /
attack_move·research·use_ability + 600 other donor rows) = 2,995 rows
(clean 2,553 / corrected 442; train calls: infantry 861, worker 298,
tank 40). Continue LoRA from iter1 adapter, 1 epoch, lr 5e-5, same
prefix-cache route; serve `wide4-gemma3-sft2`; same evaluation block.

## Results

(iteration 2 pending; verdict in `wide4-verdict.md`)

## Iteration 2 results (batch `wide4-iter2`, 18/18 replay-verified)

Valid 0.7888, workers@4000 7.0 (down from 10.5), rejection 0.1541
(up from 0.1335), 0-0-12, survival median 8,122 (up from 7,822),
latency 1329/2140 ms. Army still 0; infantry attempts zero;
not_owner 406 dominant rejection. Delta flattened/regressed on the
primary gate — loop stops at 2 iterations. Verdict: `wide4-verdict.md`.
