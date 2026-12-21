# Wide census additions — newly acquired player models

Model-acquisition track of the wide experimentation programme (Casey,
2026-12-19: "Keep going strong download other models that might be
awesome for this too"). Method mirrors Wave 0: fixed-state probe60
(60 items from `eval_v2.jsonl`, seed 0, authors' `eval.py` unmodified,
run as 12 chunks of 5 so per-chunk backend seconds give a latency
median/p90; scores aggregated from per-item rows with `score.py`'s
exact math) plus a 400-tick smoke match vs `scripted:easy` (ruleset
v2) in a sustained all-clear window. Probes and smokes run under the
Wave 0 gapfill guard (fast polling, scripted-only matches exempt for
probes, 30 s sustained clear for smokes) because the round-2 league
hands off matches sub-second; contended chunks are flagged and
excluded from latency medians when enough clean chunks exist.
Serving paths are recorded per seat: probe60 is Ollama's
OpenAI-compat endpoint via eval.py (max_tokens 384); smokes use the
game harness's native Ollama /api/chat (thinking on by default when
the model supports it). A reasoning model that fails think-on is
retried with `think: false` before any negative verdict, and an
empty-reply probe signature triggers a native think-off diagnostic.
A seat is *seatable* if its smoke shows
real decisions with at least one accepted command. Footprint is
Ollama `size_vram` when loaded; cold load is Ollama `load_duration`
after unload. Downloads were serial, smallest first, digest/sha256
verified before use. Running total: **36.18 GB of the 40 GB cap**.

| Seat | Model | Size GB | Digest/sha256 | Footprint GiB | Cold load s | Probe60 agree/valid/parse/plan | Probe lat med/p90 ms | Smoke rej % | Valid-dec % | Seatable? | Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| wide-xlam3b | xlam-2-3b-fc-r | 1.93 | bd1a0480eadf | 3.06 | 432.29 | 0.000/0.000/0.000/0.483 | 17395/20560 | — | 0.0 | **No** | not seatable — see evidence |
| wide-hammer3b | hammer2.1-3b | 1.93 | 297fb88cf656 | 3.06 | 124.09 | 0.034/0.829/0.433/0.000 | 9640/10650 | 36.4 | 66.7 | **Yes** | seatable |
| wide-smollm3 | smollm3 | 1.92 | 8334b850b7bd | 3.32 | 87.65 | 0.000/0.000/0.000/0.283 | 38675/84340 | — | 0.0 | **No** | not seatable — see evidence |
| wide-phi4mini | phi4-mini | 2.49 | 78fad5d182a7 | 4.82 | 2.93 | 0.000/0.000/0.017/0.983 | 7945/15020 | — | 0.0 | **No** | not seatable — see evidence |
| wide-qwen3-4b | qwen3:4b | 2.50 | 359d7dd4bcda | 5.1 | 2.43 | 0.000/0.000/0.000/0.000 | 21465/24760 | — | 0.0 | **No** | not seatable — see evidence |
| wide-gemma-v2d | neon-brass-gemma-v2d | 3.35 | 66da8ca6579c | 1.71 | 7.86 | 0.063/0.958/0.267/0.317 | 11610/13755 | 0.0 | 100.0 | **Yes** | seatable |
| wide-gemma-v2f | neon-brass-gemma-v2f | 3.35 | 3806607465d6 | 1.71 | 5.98 | 0.087/0.931/0.317/0.317 | 27540/34640 | — | 0.0 | **Yes** | seatable with thinking-off serving only |
| wide-gemma3-4b | gemma3:4b | 3.35 | 68ceab7e468a | 3.06 | 4.44 | 0.011/0.546/0.833/0.783 | 11550/35558 | 0.0 | 33.3 | **Yes** | seatable |
| wide-llama31-8b | llama3.1:8b | 4.92 | 46e0c10c039e | 7.04 | 6.59 | 0.035/0.873/1.000/0.050 | 5225/5380 | — | 0.0 | **No** | not seatable — see evidence |
| wide-qwen3-8b | qwen3:8b | 5.23 | 500a1f067a9f | 7.54 | 40.62 | 0.000/0.000/0.000/0.000 | 24380/30770 | 42.9 | 50.0 | **Yes** | seatable |
| wide-deepseek-r1-8b | deepseek-r1:8b | 5.23 | 6995872bfe4c | 7.54 | 31.97 | 0.000/0.000/0.000/0.000 | 21960/30465 | — | 0.0 | **No** | not seatable — see evidence |

## Evidence and negatives

- **wide-xlam3b** (xlam-2-3b-fc-r): smoke400 vs scripted:easy (harness native Ollama, think default): 5 decisions, 0 commands, 0 valid decisions, 0 timeouts
  - serving: probe60 = Ollama OpenAI-compat via eval.py (max_tokens 384, enable_thinking=false requested); smoke = harness native Ollama /api/chat (think not supported); capabilities []; probe latency basis: 6 uncontended chunks
  - probe empty-reply rate: 0.033
- **wide-hammer3b** (hammer2.1-3b): smoke400 vs scripted:easy (harness native Ollama, think default): 6 decisions, 11 commands, 4 valid decisions, 0 timeouts
  - serving: probe60 = Ollama OpenAI-compat via eval.py (max_tokens 384, enable_thinking=false requested); smoke = harness native Ollama /api/chat (think not supported); capabilities []; probe latency basis: 6 uncontended chunks
  - probe empty-reply rate: 0.0
  - smoke error: `timeout`
- **wide-smollm3** (smollm3): smoke400 vs scripted:easy (harness native Ollama, think default): 2 decisions, 0 commands, 0 valid decisions, 2 timeouts
  - serving: probe60 = Ollama OpenAI-compat via eval.py (max_tokens 384, enable_thinking=false requested); smoke = harness native Ollama /api/chat (think not supported); capabilities []; probe latency basis: 6 uncontended chunks
  - probe empty-reply rate: 0.633
  - think-off diagnostic (native /api/chat, 10 items): parse 0.0, valid 0.0, agreement 0.0
  - empty-reply evidence: `{"content": "", "tool_calls": null}`
- **wide-phi4mini** (phi4-mini): smoke400 vs scripted:easy (harness native Ollama, think default): 6 decisions, 0 commands, 0 valid decisions, 0 timeouts
  - serving: probe60 = Ollama OpenAI-compat via eval.py (max_tokens 384, enable_thinking=false requested); smoke = harness native Ollama /api/chat (think not supported); capabilities ['completion', 'tools']; probe latency basis: all 6 chunks (5 contended)
  - probe empty-reply rate: 0.0
- **wide-qwen3-4b** (qwen3:4b): smoke400 vs scripted:easy (harness native Ollama, think default): 2 decisions, 0 commands, 0 valid decisions, 2 timeouts
  - serving: probe60 = Ollama OpenAI-compat via eval.py (max_tokens 384, enable_thinking=false requested); smoke = harness native Ollama /api/chat (think supported, default on); capabilities ['completion', 'tools', 'thinking']; probe latency basis: all 6 chunks (5 contended)
  - probe empty-reply rate: 1.0
  - think-off diagnostic (native /api/chat, 10 items): parse 0.0, valid 0.0, agreement 0.0
  - empty-reply evidence: `{"content": "", "tool_calls": null}`
- **wide-gemma-v2d** (neon-brass-gemma-v2d): smoke400 vs scripted:easy (harness native Ollama, think default): 15 decisions, 23 commands, 15 valid decisions, 0 timeouts
  - serving: probe60 = Ollama OpenAI-compat via eval.py (max_tokens 384, enable_thinking=false requested); smoke = harness native Ollama /api/chat (think supported, default on); capabilities ['completion', 'tools', 'thinking']; probe latency basis: all 6 chunks (6 contended)
  - probe empty-reply rate: 0.667
  - think-off diagnostic (native /api/chat, 10 items): parse 1.0, valid 1.0, agreement 0.25
  - empty-reply evidence: `{"content": "", "tool_calls": null}`
- **wide-gemma-v2f** (neon-brass-gemma-v2f): smoke400 vs scripted:easy (harness native Ollama, think default): 2 decisions, 0 commands, 0 valid decisions, 2 timeouts; think-on failed, think:false smoke seated: 7 decisions, 5 valid
  - serving: probe60 = Ollama OpenAI-compat via eval.py (max_tokens 384, enable_thinking=false requested); smoke = harness native Ollama /api/chat (think supported, default on); capabilities ['completion', 'tools', 'thinking']; probe latency basis: all 6 chunks (6 contended)
  - probe empty-reply rate: 0.667
  - think-off diagnostic (native /api/chat, 10 items): parse 1.0, valid 1.0, agreement 0.1667
  - empty-reply evidence: `{"content": "", "tool_calls": null}`
- **wide-gemma3-4b** (gemma3:4b): smoke400 vs scripted:easy (harness native Ollama, think default): 3 decisions, 6 commands, 1 valid decisions, 1 timeouts
  - serving: probe60 = Ollama OpenAI-compat via eval.py (max_tokens 384, enable_thinking=false requested); smoke = harness native Ollama /api/chat (think not supported); capabilities ['completion', 'vision']; probe latency basis: 5 uncontended chunks
  - probe empty-reply rate: 1.0
  - think-off diagnostic (native /api/chat, 10 items): parse 0.0, valid 0.0, agreement 0.0
  - empty-reply evidence: `all replies empty`
  - smoke error: `timeout`
- **wide-llama31-8b** (llama3.1:8b): smoke400 vs scripted:easy (harness native Ollama, think default): 2 decisions, 0 commands, 0 valid decisions, 2 timeouts
  - serving: probe60 = Ollama OpenAI-compat via eval.py (max_tokens 384, enable_thinking=false requested); smoke = harness native Ollama /api/chat (think not supported); capabilities ['completion', 'tools']; probe latency basis: 6 uncontended chunks
  - probe empty-reply rate: 0.0
- **wide-qwen3-8b** (qwen3:8b): smoke400 vs scripted:easy (harness native Ollama, think default): 4 decisions, 7 commands, 2 valid decisions, 1 timeouts
  - serving: probe60 = Ollama OpenAI-compat via eval.py (max_tokens 384, enable_thinking=false requested); smoke = harness native Ollama /api/chat (think supported, default on); capabilities ['completion', 'tools', 'thinking']; probe latency basis: all 6 chunks (6 contended)
  - probe empty-reply rate: 1.0
  - think-off diagnostic (native /api/chat, 10 items): parse 1.0, valid 0.913, agreement 0.0
  - empty-reply evidence: `{"content": "", "tool_calls": null}`
- **wide-deepseek-r1-8b** (deepseek-r1:8b): smoke400 vs scripted:easy (harness native Ollama, think default): 3 decisions, 0 commands, 0 valid decisions, 1 timeouts
  - serving: probe60 = Ollama OpenAI-compat via eval.py (max_tokens 384, enable_thinking=false requested); smoke = harness native Ollama /api/chat (think supported, default on); capabilities ['tools', 'thinking', 'completion']; probe latency basis: all 6 chunks (5 contended)
  - probe empty-reply rate: 1.0
  - think-off diagnostic (native /api/chat, 10 items): parse 0.0, valid 0.0, agreement 0.0
  - empty-reply evidence: `{"content": "", "tool_calls": null}`

Machine-readable record: `census-additions.json` (same schema family as
Wave 0 `census.json`). Per-item probe rows: `census-additions-<seat>-eval60.jsonl`.
Smoke batches: `system/results/batches/wide-add-smoke400-<seat>/`.
