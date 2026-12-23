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

## Results

(pending training + evaluation; updated per iteration, replay-verified
matches only)
