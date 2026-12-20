# Neon Brass Gemma checkpoint — Thor serving configuration (shared record)

Checkpoint: akshayrakheja/neon-brass-gemma4-e2b-sft-v2g-c610 (Gemma 4 E2B SFT v2g c610).
This file is the shared evidence base for serving decisions: PM-AR and wide-experiment
programmes should read latency numbers from here so cross-programme comparisons stay
honest. Owned by the gemma-test-improve lane (coordinator-verified; seat findings in
docs/gemma-eval/findings-*.md). Every row: same decision eval (eval_v2.jsonl, 300 items,
3 seeds), same drills (10 seeds), same fixed league bracket (v2@12000 vs scripted:normal +
scripted:hard, seeds 1-3, replay-verified) unless labelled otherwise.

## Trade-off table (filled as measured; blank = not yet measured)

| Variant | Eval agreement | Valid | Parse | Drills v2 mean | League W-D-L (fixed bracket) | ms/decision (median, league) | TTFT / tok-s (probe) | Memory (VRAM/RSS) | Cold load | Thermals (sustained) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Ollama q4_0, thinking ON (baseline as-run; authors' GGUF) | | | | | 0-12-0 vs scripted (round-2 cells) | 978 (p99 3,353) | decode ~90 tok/s visible (trace slope; reasoning tokens extra) | see memory note | tick-0 1,380 ms (cold prefix) | GPU ~73 C plateau, no throttling evidence in window |
| Ollama q4_0, thinking OFF (harness think key) | | | | | | | | | | |
| llama-server q4_0, flash-attn on, KV f16, ctx 8192, thinking off | | | | | | | decode 15.9 tok/s on one eval item (contended; seat b to settle) | | | |
| llama-server q4_0, flash-attn off | | | | | | | | | | |
| llama-server q4_0, KV q8_0 | | | | | | | | | | |
| llama-server q8_0 (local convert, 4.95 GB) | | | | | | | | | | |
| llama-server q5_k_m (local convert, 3.62 GB) | | | | | | | | | | |
| llama-server q4_k_m (local convert, 3.42 GB) | | | | | | | | | | |
| llama-server f16 (local convert, 9.27 GB) | | | | | | | | | | |
| Observation-trimmed prompts (T1 -12% / T2 -27% / T3 -50% state text) | | | | | | | | | | |
| TensorRT-LLM | dead end on Jetson (vendor statement; no installable package) | | | | | | | | | |
| TensorRT Edge-LLM FP16 (vendor Thor route) | | | | | | | TTFT 0.73/0.08 s cold/warm; decode 26-28 tok/s | 13.2 GB RSS | 33 s warm (2,173 s first serve) | |
| TensorRT Edge-LLM INT4-AWQ | quality unverified (output lengths diverge from FP16) | | | | | | TTFT 0.92/0.07 s; decode 38-40 tok/s | 11.5-14.3 GB RSS | 45-60 s warm (918 s first serve) | |
| MLC-LLM q4f16_1 | cannot compile Gemma-4 to CUDA (TVM DispatchAllocTensor rejects dynamic stack alloc; upstream fix required) | | | | | | | | | |

## Recommended configuration

**Stay on llama.cpp/Ollama q4_0** (seat e2 spike verdict, 2026-12-20; decode
83-90 tok/s vs Edge-LLM FP16 26-28 / INT4-AWQ 38-40). Edge-LLM warm TTFT
(0.07-0.08 s) is best-in-class, but at the league-median decision (~49 visible
tokens) its ~0.36 s TTFT advantage is outweighed by ~0.70 s of decode penalty;
crossover is ~25 output tokens, below the median, and thinking-off only
shortens outputs toward that crossover without crossing it. Edge-LLM INT4-AWQ
is the proven fallback (vendor-supported on this silicon, end-to-end working)
if decisions get shorter, seats get batched, or NVIDIA-stack features are
needed; its decision quality is unverified and would need eval scoring before
any adoption. MLC-LLM is not revisitable until upstream fixes gemma4 CUDA
codegen. All 72 spike bench reps ran under league contention (disclosed);
seat (b) isolated probes anchor the llama.cpp side, and the 2.2x decode gap
dwarfs contention effects. Full record: docs/gemma-eval/findings-trtspike.md.

The remaining serving questions are within llama.cpp/Ollama: thinking on/off,
flash-attn, KV type, quant (q4_0 vs q8_0/q5_k_m/q4_k_m/f16), and observation
trimming — rows above fill as seat (a)/(b) measurements land.

## Method notes

- Decision eval: authors' halo_task scoring unmodified (score.py/items.py), temperature
  0.7, per-item seed = seed*100003+index. Authors' bf16/H100 reference (thinking off):
  agreement 0.291, valid 0.990, parse 1.000. Ollama's OpenAI route ignores
  enable_thinking=false (~300/384 tokens on reasoning); llama-server honours it. The
  llama-server arm is the apples-to-apples comparison.
- League latency: median latency_ms from trace decision records (seat b, 29,184 decisions
  mined). Gemma v2: 978 ms median, cost share 73.5% of sim ticks thinking. Queueing:
  vs qwen, Gemma p99 more than doubles (6,708 ms) through the single Ollama runner.
  Prefix-cache reuse confirmed (uncached-tail prefill ~0.3 ms/tok vs decode ~11 ms/tok
  visible); in-league latency floor ~300 ms. Trace completion counts exclude reasoning
  tokens (recorded separately); thinking-off rows will re-price decode.
- Memory (seat b, bracket start 2026-12-19 21:07 UTC): 122 GB total, 16 GB available —
  the binding co-residency constraint. Ollama resident: nemotron-3-nano:30b 24.4 GB
  (ctx 16384) + qwen3.5:9b 5.9 GB (ctx 8192). A q8_0 Gemma (~4.6 GB weights + KV) fits
  easily; co-residency with nemotron-30b is the squeeze, not Gemma itself.
- Thermals (seat b, passive tegrastats under round-2 load): GPU median 72.8 C, plateau
  ~73 C; CPU at 2601 MHz ceiling throughout; overcurrent counters static. No throttling
  evidence in the window; SM clocks unavailable on this driver, so sustained tok/s decay
  across probe blocks is the clock proxy.
- Quants: converted locally from merged bf16 (all shards sha256-verified; see
  docs/gemma-checkpoint.md for the fetch record). Authors publish q4_0 only.
- Contention discipline: measurements taken with no league match live, or labelled
  contended. Resident services (:8001 Coder, :8002 VL, portal) never evicted.
