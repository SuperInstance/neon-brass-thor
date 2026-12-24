# Neon Brass Gemma checkpoint — latency / throughput findings (seat b)

Seat (b) LATENCY/THROUGHPUT PROFILER, gemma-test-improve programme. Signed: seat-b (Muse subagent, lane `gemma-test-improve-perf`, booked on `schedule/thor.md` in SuperInstance/agent-inbox, commit c15b8f2, 2026-12-19 21:05 UTC).

Subject: authors' fine-tuned checkpoint served as Ollama `neon-brass-gemma:latest` (GGUF q4_0, 3.35 GB on disk, 4.6B params, gemma4 family, parent `neon-brass-e2b-sft-v2g-c610_q4_0.gguf`), on the Jetson AGX Thor (sm_110, 122 GB unified memory, JetPack 7.2.1, driver 595.113 / CUDA 13.2). Direct stack: `~/llama.cpp/build/bin/llama-server` version 0.7.0-dev (commit 21ec307), GGUF blob `sha256-82c8dd64…` (3.2 GB).

Every number below carries its method and conditions. "Conditions" matter unusually much on this box: during all measurements the Thor also carried the resident services that must never be evicted (Coder llama-server :8001, Qwen3-VL llama-server :8002, portal :8240), the round-2 league (Godot headless matches), the tank-arena fleet bots (Ollama seats qwen3.5:9b / nemotron-3-nano:30b / neon-brass-gemma), a bf16 checkpoint fetch (serial, sha256-gated, in `merged-bf16/`), and at least one sibling seat's TensorRT spike work. CPU was saturated throughout the first sampling window (all 14 cores at 100%, 2601 MHz — §4). Where a number was taken under contention, it says so.

Cross-check rule: findings are signed by this seat; the coordinator verifies. Trace-derived numbers (§1) are reproducible from `perf/mine_latency.py` → `perf/mine-latency.txt` and `perf/trace-rows.json` (29,184 LLM decisions, 119 matches). Probe numbers (§2, §3, §5) come from `perf/probe.py` → `perf/probe-rows.jsonl`, each row carrying its own contention snapshot (match pids, load average, `/api/ps` contents, eval-runner and fleet-bot presence).

---

## 1. Trace-mined latency (offline; no inference issued)

Method: parsed every `.jsonl` trace under `results/batches/*/` (league-20261219-a v1, playtest-20261219 v1, league-20261219-b v2 — the round-2 batch, 90 matches of which 30 involve Gemma — and league-20261219-b-ab2-qwen-hard v2, still running when mined). Per decision: `latency_ms` (harness-measured wall time of the model call), `cost_ticks` (sim ticks consumed while thinking; 20 ticks = 1 s, so 1 tick = 50 ms), `tokens.prompt`, `tokens.completion`. Percentiles are linear-interpolated. Conditions: these latencies were produced by the league itself, serially, one match at a time, with both players' calls serialised through the single Ollama runner — so a decision's latency includes any queueing behind the opponent's in-flight generation. That queueing is visible in the data (§1.3) and is part of the finding, not noise to be removed.

### 1.1 Headline distributions by seat and batch

| batch (ruleset) | seat | n | latency ms med / p90 / p99 | cost_ticks med / p90 / p99 | prompt tok med | completion tok med |
|---|---|---|---|---|---|---|
| league-b (v2) | **gemma-sft-balanced** | 9,296 | **978 / 1,706 / 3,353** | **20 / 35 / 67** | 6,566 | 49 |
| league-b (v2) | llama32-turtle | 7,772 | 826 / 1,198 / 5,879 | 17 / 24 / 118 | 5,461 | 40 |
| league-b (v2) | nemotron30-balanced | 6,139 | 2,141 / 2,957 / 6,672 | 43 / 60 / 134 | 6,905 | 90 |
| league-b (v2) | qwen35-rusher | 2,264 | 5,216 / 10,563 / 14,077 | 105 / 212 / 282 | 6,677 | 136 |
| playtest (v1) | **gemma-sft-balanced** | 745 | **1,621 / 2,807 / 7,334** | **33 / 57 / 147** | 3,366 | 47 |
| playtest (v1) | llama32-turtle | 598 | 714 / 1,559 / 3,220 | 15 / 32 / 65 | 2,876 | 31 |
| playtest (v1) | qwen35-rusher | 266 | 6,044 / 11,325 / 15,475 | 122 / 227 / 310 | 3,616 | 97 |
| league-a (v1) | llama32-turtle | 838 | 765 / 1,420 / 3,650 | 16 / 29 / 74 | 2,867 | 37 |
| league-a (v1) | nemotron30-balanced | 609 | 3,606 / 5,828 / 12,104 | 73 / 117 / 243 | 4,021 | 89 |
| league-a (v1) | qwen35-rusher | 395 | 4,535 / 10,130 / 14,175 | 91 / 203 / 284 | 3,610 | 98 |

Gemma is the second-fastest seat in v2 by median (978 ms, behind llama32's 826 ms on ~1,100 fewer prompt tokens) and has by far the thinnest tail of the four: p99 3,353 ms against llama32's 5,879, nemotron's 6,672 and qwen's 14,077. Zero Gemma timeouts in 10,041 decisions across all batches (qwen: 1 in 3,187; the 20 s `max_think_ms` cap binds qwen's p99 region, max observed 20,003 ms).

The v1→v2 comparison is counter-intuitive and worth stating plainly: Gemma's v2 prompts are nearly twice as long (median 6,566 vs 3,366 tokens — the v2 ruleset prompt) yet median latency *fell* from 1,621 ms to 978 ms. Prompt length is therefore not the dominant term in trace latency; §1.4 and the controlled probes (§2) show why (prefix-cache reuse of the constant system+tools block, and completion length). The v1 playtest also ran under different contention (both LLM seats plus a fresher box state); the two batches should not be read as a clean A/B of prompt length. The probe programme (§2, §5) measures the prompt-length effect properly.

### 1.2 Cost in sim ticks

`cost_ticks` is what latency costs the player in game time. Per player-match, total thinking ticks as a share of match ticks:

| batch | seat | matches | cost share % med (range) | decisions/match med | match ticks med |
|---|---|---|---|---|---|
| league-b v2 | gemma | 30 | 73.5 (68.2–95.6) | 320 | 9,395 |
| league-b v2 | llama32 | 30 | 68.2 (22.1–95.9) | 266 | 9,151 |
| league-b v2 | nemotron | 30 | 98.1 (97.8–99.9) | 208 | 9,425 |
| league-b v2 | qwen35 | 30 | 99.8 (97.9–102.0) | 82 | 9,360 |
| playtest v1 | gemma | 6 | 85.4 (77.5–93.5) | 122 | 5,788 |

Reading: in v2 a Gemma player spends a median 73.5% of all sim ticks with a decision in flight — the game is effectively think-bound, and Gemma still makes 320 decisions per match because its decisions are short. Qwen and nemotron sit at ~98–100% (they are *always* thinking; the share can exceed 100% because both players' thinking overlaps the same ticks). Any latency reduction for Gemma converts almost one-for-one into decision frequency, which is the lever §5 quantifies.

### 1.3 Gemma by opponent (league-b v2): the queueing signature

| opponent | n | latency ms med / mean / p90 / p99 |
|---|---|---|
| llama32-turtle | 1,946 | 965 / 1,049 / 1,548 / 2,545 |
| nemotron30-balanced | 1,870 | 966 / 1,054 / 1,502 / 2,695 |
| scripted (normal+hard) | 3,792 | 1,006 / 1,101 / 1,668 / 2,503 |
| **qwen35-rusher** | 1,688 | 966 / **1,356 / 2,278 / 6,708** |

Median is opponent-invariant (~966 ms); the tail is not. Against qwen — whose own generations run a median 5,216 ms — Gemma's p99 more than doubles (6,708 ms) and the mean rises 30%. This is serialisation through the single Ollama runner (`-np 1`): Gemma's call queues behind qwen's in-flight generation. The same effect inflates Gemma's v1 playtest tail against qwen (p99 9,804 ms vs 4,072 against llama32). Practical consequence: in LLM-vs-LLM matches, *either* player's latency is partly the other's; a parallel-slot serving change (§2 tests llama-server directly) would remove this coupling, and the trace p99 against qwen is the number to beat.

### 1.4 Prefill vs decode — settled by `first_token_ms`, with thinking-token accounting

Thinking-token accounting first, because it changes what "completion tokens" means. The league harness runs thinking-ON by default: `ollama_client.gd` sends `payload["think"]=true` when the model reports the `thinking` capability (neon-brass-gemma, qwen3.5:9b and nemotron-3-nano:30b all do; llama3.2:3b does not), and `num_predict` stays at the profile's 384 (the raise to 4096 applies only when no `max_tokens` is configured; league profiles set 384). The client records `tokens.completion = eval_count` — Ollama's count of **all** generated tokens — and `tokens.reasoning = ceil(len(thinking_text)/4)`, an estimate of the thinking-text subset. In league-b, `tokens.reasoning` is **0 for every one of the 25,471 decisions of every seat**: under `think=true`, none of the four models emitted separate thinking text (Gemma's replies are PLAN + tool calls directly; the SFT has evidently trained the thinking channel out of the reply path). So the median 49 completion tokens for Gemma *is* the total generated count, and no hidden reasoning tokens inflate league latency beyond what `eval_count` prices. The probe programme nevertheless carries explicit think-on/think-off arms on identical prompts (§2), because eval-style prompts may elicit thinking text that league prompts do not, and seat (a) reports the Ollama OpenAI eval route burns ~300/384 tokens on reasoning despite `enable_thinking=false` — a route difference the native-route arms will price exactly.

The clean split comes from `raw.first_token_ms`, recorded by the harness on every decision (time to first streamed NDJSON line). Decode window = `latency_ms − first_token_ms`; prefill-side = `first_token_ms` (prefill + queueing + overhead). League-b:

| seat | n | first_token ms med / p90 / p99 | decode window ms med | decode rate tok/s med (p10–p90) | decode fit |
|---|---|---|---|---|---|
| **gemma** | 9,296 | **428 / 582 / 1,723** | **550** | **89.0 (86.8–90.4)** | window = 10 + 11.11·ctok, R²=0.996 |
| nemotron | 6,139 | 741 / 819 / 1,166 | 1,383 | 65.0 (64.2–65.6) | 15.63 ms/tok, R²=0.966 |
| qwen35 | 2,264 | 914 / 1,089 / 9,073 | 4,148 | 32.9 (32.6–33.1) | 30.34 ms/tok, R²=0.997 |
| llama32 | 7,771 | 808 / 1,188 / 5,870 | 21 | — | first line arrives at end of generation (tool-call buffering); its first_token is not a prefill measure |

For Gemma's median v2 decision (978 ms, 6,566 prompt / 49 completion tokens): **≈428 ms prefill-side (44%) + ≈550 ms decode (56%)**, decode at a metronomic 11.1 ms/token. The decode fit's R²=0.996 and the 86.8–90.4 tok/s inter-decile band leave essentially no room for hidden tokens or variable decode cost: decode cost is completion length × 11.1 ms, full stop.

The prefill-side 428 ms is *not* cold prefill of 6,566 tokens (that would imply >15,000 tok/s). It is the cached-prefix regime: the constant system+tools block (~5.8k tokens) is reused, and only the changing observation tail is prefilled. OLS of first_token on prompt tokens gives a marginal 0.34 ms/token with R²=0.07 — the prompt-token range in traces (5,849–7,624) is mostly tail variation, and first_token variance is dominated by queueing, not prompt length. Queueing is located precisely by splitting first_token by opponent: median ~425 ms against every opponent, but p90 1,621 ms against qwen35 against ~570 ms against llama32/nemotron/scripted. The §1.3 tail is therefore queueing for the single Ollama runner, paid before the first token. §2's nonce-cold arm measures true cold prefill; the rotate arm measures this cached regime under control.

### 1.5 Structure inside the latency number

Three exact/near-exact relations, checked over all 29,184 decisions:

- `cost_ticks = ceil(latency_ms / 50)` holds for every decision (0 exceptions at ±1 tick). Cost in ticks is a pure rescaling of wall latency; nothing is hidden in the tick accounting.
- Gemma v2 latency by completion-length bucket (league-b): <32 tok → median 643 ms; 32–64 → 953 ms; 64–128 → 1,386 ms; 128–256 → 2,248 ms; 256–384 → 4,131 ms — the bucket ladder of a fixed ~430 ms prefill-side cost plus 11.1 ms/token decode. Only 5 of 9,296 v2 Gemma decisions hit the 384-token cap (median latency 4,858 ms); the cap is a tail guard, not a median factor, for this seat — unlike qwen, whose p99 sits at the cap.
- First decisions are *not* cold-prefill-bound: Gemma tick-0 first_token median is 254 ms (v2, n=30), below the all-decision median of 428 ms, because tick-0 prompts are the shortest (5,849 tokens) and `warm_models()` has already loaded the runner. Tick-0 total latency (median 1,380 ms) is high because first completions are long (~98 tokens: 254 + 98×11.1 ≈ 1,342 ms). Match-start latency is a completion-length effect, not a load effect; §3 measures pure load separately. Tick-0 against qwen reaches 6,760 ms — load/queue at the runner swap.

Two further trace facts for seat (a)'s use: prompt tokens grow with match phase (median 6,047 at ticks 0–1k → 7,124 at ticks 9k+), and latency grows with phase (median 716 ms → 1,334 ms) mostly through completion length (median 33 → 62 tokens) rather than prompt growth.


### 1.6 Phase-2 batches (re-mined 2026-12-19 ~23:15 UTC)

Re-running `mine_latency.py` over all batches (`perf/mine-latency-v2.txt`) after phase 2's first two batches completed:

- **Gemma vs qwen, phase-2 conditions** (`league-20261219-b-ab2-qwen-gemma`, 6 matches, n=1,519): latency median 1,168 ms / p90 2,334 / p99 5,191, against 966 / 2,278 / 6,708 for the same pairing in phase 1. The median rose ~200 ms while the tail shrank — phase 2 ran under heavier concurrent box load (redteam drills and matches, eval battery, fleet bots all active), which taxes every decision's prefill-side, while qwen's own collapse (below) reduced queueing variance. Cost share 80.7% median; 218 Gemma decisions per match.
- **Qwen uncapped collapsed as a decision-maker**: 23 decisions per match (median), most calls ending at the 20 s `max_think_ms` abort with no tokens recorded (batch max 20,005 ms; only 141 qwen decisions carry token counts of 1,660 total records). Against scripted:hard (`ab2-qwen-hard`, n=297): median 6,005 ms, p99 at the 20,003 ms cap.
- **The 2 s think-cap as implemented is an ablation, not a lever**: `qwen35-rusher-cap2s` first match shows every decision at 2,002 ms with completion 0 (n=211) — the abort discards the generation wholesale, so capped qwen issues no commands at all while still consuming 98.1% of ticks. Decision count rose (199/match) only because aborted decisions cycle faster. For Gemma the same cap would sit at its p90 (1,706 ms), binding rarely — the cap's effect is seat-specific and must not be read across seats. A cap that returns partial tool calls would be a different instrument; the current one prices "no decision" at 41 ticks.

## Deficits (seat b)

- **D-P1. Probe throughput is gap-bound (quantified).** Phase-3's 60-match batch yielded 6 accepted reps in ~7 h of inter-match gaps (≈1 per 70 min, all tier-2); the phase-3→4 boundary window (verify + `warm_models()`, ≈35 min) yielded the entire Ollama main arm (130 clean reps). Two compounding factors: seat (a)'s eval battery shares the same windows and the same GPU (decode inflated ~5× even in "clean" boundary reps), and runner reload churn under memory pressure (loads of 82–282 s observed) eats windows whole. §2.3/§3/§6 blocks remain exposed to the same economics in phase 4. Inter-match gaps inside a batch are effectively zero (measured: match pid changes with no match-free instant at 0.1 s polling; batches launch the next Godot immediately). Usable windows are batch boundaries (replay verify ≈30 s, courtesy + `warm_models()`), and every guarded lane (eval battery, redteam, drills, this seat) fires into the same windows. `warm_models()` alone took ~20 min under contention on 2026-12-19. Probe blocks therefore complete over hours, not minutes; §2/§3/§5 tables fill as windows allow. This mirrors seat (a)'s D1. Final quant-arm accounting: the q8_0 thinkon reps spanned 2026-12-20T19:18:01Z–2026-12-21T01:09:48Z (≈5.86 h, one rep per PM-AR-bracket match boundary); the q5_k_m block waited 01:09:51–03:46:53 UTC (≈2.6 h) for a match-free server start, then ran its main blocks in one match-free stretch (03:46:53–03:53:28 UTC) with thinkon gated 03:53:52–04:53:26 UTC (≈1 h); the q4_k_m block waited 04:53:29–05:05:28 UTC (≈12 min), ran main blocks 05:10:32–07:57:59 UTC across PM-AR-llama E2 and wide1 match boundaries (mid3k rep7 alone needed 9 attempts during scripted-vs-scripted churn), and closed `sequence4.sh` at 08:01:39 UTC. The corrected llama sequence as a whole (FA/KV/ctx variants plus three quant blocks) ran 2026-12-20T13:10:10Z–2026-12-21T08:01:39Z (≈18.9 h wall) for ≈25 min of uncontended-equivalent probe time.
- **D-P2. Thor SSH tunnel flapped repeatedly** (2026-12-19 ~22:00 and ~22:40 UTC, 2026-12-20 ~02:10 and ~00:35 AKST-equivalent UTC, 2026-12-20 23:04–23:09 UTC, 2026-12-21 02:39–02:41 UTC, and further instances): Oracle-side `thor-tunnel` sessions wedged (listener accepting, no banner; later no listener while autossh restarted on "Timeout, server 147.224.38.131 not responding"). Recovery: killing the wedged Oracle-side sessions by explicit PID so autossh re-established the forward (banner back in ~2–5 min per instance; 2026-12-21 02:39 instance: kill 02:39:38 UTC, new sessions 02:40, banner verified 02:41:13 UTC). On-box work (probe sequence, tegrastats) was unaffected; only agent access was lost. The portal via the Tailscale proxy answered throughout, confirming the Thor itself was healthy (the Tailscale fallback was not joined on the agent VM, so SSH recovery was the only route). Local exec-service restarts (2026-12-20 ~14:13/~18:10/~20:15 UTC; 2026-12-21 ~00:19/~02:18/~04:15 UTC) similarly cost agent-side minutes only; Thor-side sequence state was verified unaffected after each.
- **D-P3. bf16 shard 2 failed sha256 — resolved, cost ≈3 h.** (`merged-bf16/fetch.log`, 2026-12-19 22:00:59 UTC: got `dcf1266d…`, want `11d9b14c…`.) The robust refetch verified shard 2 at 23:46:29 UTC and shard 3 at 00:01:22 UTC (`FETCH-DONE-ROBUST`); quant GGUFs (f16/q8_0/q5_k_m/q4_k_m/q4_0) landed in `quants/` thereafter. §6 was delayed, not blocked.
- **D-P4. No GPU clock telemetry.** `nvidia-smi` reports SM/memory clocks `[N/A]` on this Thor driver, so thermal-throttling evidence rests on temperature/power plateaux, static overcurrent counters, pinned CPU frequency, and the constancy of decode ms/token — strong in aggregate, but not a direct clock reading.
- **D-P5. Guard-pattern false positives.** A bare `pgrep -f "cli_main.gd -- --match="` matches sibling agents' shell commands that merely mention the pattern; this seat's guard filters to real `tools/godot` processes. Any lane using the bare pattern (including the inherited eval runner) can be held by another agent's command line. Coordinator may wish to standardise the filtered form.
- **D-P6. Queueing hides inside `prompt_eval_duration`.** When the Ollama runner is busy (another model loading, a warm call in flight), the wait is billed to prompt-eval, not exposed as queue time: one boundary rep recorded prompt-eval 241,910 ms for 5,625 tokens (23 tok/s) with a near-zero TTFT gap. The llama-server `prompt_ms` field has the same property: c-fa-off mid3k rep2 recorded 50,067 ms, two c-fa-on-q8-ctx16k thinkon reps 32,412 ms and 87,377 ms, and c-quant-q4_k_m min1k rep4 14,879.7 ms for 731 tokens (49 tok/s), all `contam=False` — each excluded by this seat's >6 s rotate filter. Any consumer pricing prefill from `prompt_eval_duration` alone — including trace-side `first_token_ms` attribution — inherits this distortion under contention. This seat's analysis filters prefill rates <300 tok/s on nonce rows and prompt-eval >6 s on rotate rows; trace-side, the effect is bounded by the queueing analysis in §1.4.
- **D-P7. llama-server port collision with seat (a).** This seat's first llama block targeted :18080, already occupied by seat (a)'s eval server (q4_0, ctx8192, FA-on, KV-f16). The block health-checked seat (a)'s server (`start_to_ready_s=0.01`) and its first rep ran against it (prompt-eval 11,998 ms, contaminated). All pre-restart llama rows are excluded. This seat's blocks run on :18090; seat (a)'s :18080 and the xLAM :18081 servers were not touched.
- **D-P8. Duplicate probe sequences.** An early sequence script and a manual probe ran concurrently, advancing thinkon/ctx16k/decode blocks twice and wasting window time; a `pkill -f` cleanup also killed the invoking shell twice (exit 255) because the pattern matched its own command line. Mitigated by a single sequence chain thereafter and kill-by-explicit-PID. Rows from duplicate runs are retained in `probe-rows.jsonl` and distinguished by timestamp; no headline median relies on a duplicated rep (stratification check, §2.2).
- **D-P9. llama variant labels did not match the running server (found 2026-12-20; resolved by rerun).** `sequence3.sh` invoked `llama-block.sh <variant>` with no server arguments, and the block script passed only `"$@"` through — so the `fa-on-f16-ctx8k` and `fa-off-f16-ctx8k` blocks both ran the llama-server default configuration (n_ctx_slot 131,072, 4 slots, flash-attn auto, f16 KV; command lines in `llama-*-ready.txt`). The apparent FA-on/FA-off prompt-eval difference (nonce medians 2,782 vs 4,720 ms) is therefore run-to-run contention drift, **not** a flash-attention measurement, and must not be cited as one. What those blocks do validly price is llama-server-default vs Ollama on identical prompts (§2.3). `llama-block.sh` now maps each variant to explicit server args (`-c`, `-np 1`, `--flash-attn`, `--cache-type-k/v`; unknown variants exit 1), and the corrected `c-*` blocks in `sequence4.sh` replaced every §2.3 variant row (FA/KV/ctx, §2.3 corrected-variant summary); §6 quant rows use the same corrected args, with every quant server's command line verified live against its label before its numbers were accepted (q8_0 2026-12-20 20:37 UTC, q5_k_m 2026-12-21 03:47 UTC, q4_k_m 2026-12-21 05:06 UTC).

## 5. Observation-trimming latency curve (definitions shared with seat a)

Seat (a)'s trimming section was still pending when this seat defined levels, so the levels below are this seat's, offered for adoption so quality (seat a) and speed (seat b) are measured on identical variants. All levels are built from real `eval_v2.jsonl` items (messages + the 14 v2 tools), rotating 10 items spread across early/mid/late phases:

| level | construction | what it removes |
|---|---|---|
| `full` | system + user + tools, unmodified | — (baseline; ≈6.5k prompt tokens in league traces) |
| `nonotes` | user with the "Your recent notes:" history block removed | accumulated PLAN history (grows over a match) |
| `sys40` | system truncated to 4,000 chars + `nonotes` user + tools | tail of the rules text |
| `mid3k` | system 2,500 chars + `nonotes` user capped at 1,400 chars + tools | most rules text + late state lines |
| `min1k` | system 1,200 chars + user 800 chars, **no tools** | latency floor only; not quality-valid (no tool definitions) |

Two cache arms per level: `rotate` (items rotate, so the constant system+tools prefix is cache-resident — the league-realistic condition) and `nonce` (a unique reference code prepended to the system text each rep, defeating prefix reuse — the cold-prefill condition). The difference between arms prices the prefix cache; the `nonce` slope across levels prices raw prefill per token; the `rotate` slope prices what trimming actually saves in a match. Results (Ollama arm, boundary window; method and conditions in §2.2 — seat (a)'s eval shared the GPU throughout, so absolute decode figures are inflated ~5× and only prefill comparisons carry):

**Cold-cache slope (nonce): ≈540 ms saved per 1k tokens cut.** Prompt-eval medians: 3,281 ms @5,995 tok (`full`), 1,802 @3,062 (`mid3k`), 475 @752 (`min1k`) — pairwise slopes 504 and 574 ms/1k, fit ≈60 ms + 0.54 ms/tok at q4_0. Cutting a league prompt from ~6.5k to ~3k tokens saves ≈1.9 s of prefill *when the prefix cache is cold* (first decision after a runner reload, or after another lane's prompts evict the prefix).

**Cache-resident slope (rotate): ≈50 ms saved per 1k tokens cut, and only for tail trims.** Rotate medians: `full` 757 ms @5,963 tok, `mid3k` 603 @3,029, `min1k` 509 @718 — `full`→`mid3k` saves 154 ms for 2,934 tokens (53 ms/1k); `mid3k`→`min1k` saves 94 ms for 2,311 (41 ms/1k). Two trims backfire in the resident regime: `nonotes` (903 ms) and `sys40` (930 ms) both cost *more* prompt-eval than `full` despite fewer tokens, because they move or shorten the reusable prefix (§2.2). Trimming that preserves the constant prefix and cuts only the variable tail (`mid3k`'s user cap) is the only shape that reliably saves resident-regime time.

**What this means for league latency.** League decisions live mostly in the resident regime (first-token median 428 ms, §1.4), so observation trimming is a second-order latency lever there: halving the prompt saves ≈150 ms of a 978 ms median decision (≈15%), and only if the trim preserves the prefix. Its first-order value is insurance for the cold tail — the p99 decisions (3,353 ms) and post-reload first decisions, where the 540 ms/1k slope applies. The dominant lever remains completion length: at 11.1 ms/tok clean decode, 100 tokens of completion discipline ≈1.1 s, dwarfing any plausible trim. (llama-server re-pricing of both slopes under the same fleet sharing is in §2.3; the *ratio* between slopes is the transferable result, and the absolute slopes remain sharing upper bounds.)

---

## 4. Sustained thermals, power and memory

Method: `tegrastats` at 1 Hz from 2026-12-19 21:05 UTC (`perf/tegrastats-20261219.log`; final cut 2026-12-21 ~08:04 UTC at `sequence4.sh` completion: 125,471 samples ≈ 34.9 h, sampler still running at the cut) and `nvidia-smi` at 1 Hz from 21:07 UTC (`perf/nvidia-smi-20261219.log`; SM clocks report `[N/A]` on this driver, D-P4), spanning round-2 phases 2–4, redteam drills, seat (a)'s eval battery, PM-AR E2/bracket matches, wide1 matches and this seat's probes. Memory snapshots: `perf/bracket-start-mem.txt` (2026-12-19 21:07 UTC), `perf/bracket-mid-mem.txt` (21:26 UTC), the 2026-12-20 21:22 UTC snapshot below, and `perf/bracket-end-mem.txt` (2026-12-21 08:03:40 UTC); the tegrastats RAM/SWAP series covers the rest. Final-cut statistics are computed over the full 125,471-sample series (`perf/analyse-thermals.py`); the 24.2 h interim cut (87,124 samples, 2026-12-20 21:22 UTC) is quoted where the comparison matters.

**Temperatures and power (34.9 h bracket, final cut).** GPU temperature: median 65.0 °C, p90 70.6, max 76.9. CPU (tj): median 65.5, p90 71.0, max 80.8. GPU power (VDD_GPU): median 35.8 W, p90 40.1, max 73.1. Board input (VIN): median 82.8 W, p90 102.1, max 170.8. Hourly GPU-temperature medians track load, not elapsed time — 56.8, 56.4, 64.1, 62.2, 66.0, 67.2, 65.8, 58.4, 57.9, 70.2, 52.2, 65.8, 62.7, 68.2, 64.0, 61.3, 52.7, 56.4, 62.3, 62.2, 62.5, 61.4, 67.3, 68.7, 67.3, 70.4, 70.3, 62.3, 63.2, 66.9, 69.6, 69.1, 69.7, 70.0, 69.9 °C across the 35 hourly chunks — i.e. the thermal state follows the workload with no upward drift across 35 h (the 52 °C hours are scripted-seat/light-match windows; the final hours run hotter, 69–70 °C medians, under wide1/smoke matches plus seat (a)'s eval battery, and the GPU maximum rose from 75.4 °C at the 24.2 h cut to 76.9 °C in those hours). The early 20-minute cut (GPU median 71.4 °C) was taken during the phase-2 peak and overstates the bracket norm. The 8.5 h interim cut (GPU median 63.7, max 74.6), the 24.2 h cut (63.4 / 75.4) and the 34.9 h final cut (65.0 / 76.9) agree within 1.6 °C on the median: the bracket thermal verdict is stable, not a sampling artefact, and the late-bracket rise is load, not soak.

**Throttling evidence: none thermal; over-current events occur.** The OC event counters advanced over the bracket (oc2 657→697, oc3 56,949→59,804) but were unchanged between the 24.2 h cut (2026-12-20 21:22 UTC) and the final cut — no new OC events in the final ~10.7 h, despite those being the hottest hours of the bracket — so the power delivery registers over-current events under peak load early in the bracket and then stabilises. Three independent checks say performance did not throttle: (i) GPU temperature never exceeded 76.9 °C and hourly medians show no soak across 35 h; (ii) Gemma decode rate in traces is constant at 11.1 ms/tok (R²=0.996) across hours of league play (§1.4) — a clock reduction would appear there first; (iii) CPU frequency sat at the 2,601 MHz ceiling during peak phases. The OC events are therefore a power-headroom observation for the coordinator (peak VIN 170.8 W), not a latency factor in this bracket. Direct SM-clock telemetry is unavailable (D-P4), so the decode-rate constancy is the clock proxy.

**Memory is the tight resource, and it stayed tight.** Unified RAM over 34.9 h: median 104.9 GB of 125.7, p90 113.1, max 122.3. Swap: median 20.3 GB (p90 22.1, max 27.2, min 7.7 at bracket start) — the box runs with a substantial slice of its working set paged out during league play. Snapshots: start (2026-12-19 21:07 UTC) 106 GB used / 16 available; mid (21:26 UTC) 114 used / 7 available; 2026-12-20 21:22 UTC 93 used / 28 available, swap 19 GB (lighter: wide1+PM-AR-bracket matches only, nemotron runner not resident); bracket end (2026-12-21 08:03:40 UTC, `perf/bracket-end-mem.txt`) 93 used / 29 available, swap 19 GB. Residents at bracket end: Ollama qwen3.5:9b 5.72 GiB `size_vram` (ctx 16384), neon-brass-gemma 1.59 GiB (ctx 16384), deepseek-r1:8b 5.88 GiB (ctx 8192); at the 21:22 UTC snapshot: qwen3.5:9b and neon-brass-gemma 1.58 GiB (ctx 8192); at bracket start: nemotron 24.4 GB, qwen 6.1, Gemma 1.7 (runner GPU footprint 1,902 MiB); :8001 Coder ≈24 GB GPU, :8002 Qwen3-VL ≈22.6 GB throughout. Consequences measured elsewhere in this file: runner eviction/reload churn of 4–282 s when models cycle (§2.1, §3), and cold-load times inflated under pressure. Any serving change that adds resident weight (larger KV cache at ctx 16384, an extra resident model, a second llama-server) spends from a margin that is already negative against swap; §2.3 prices the ctx16384 KV increment (+34–56 MiB) and §6 the q8_0 weight increment (+982 MiB) against this baseline.

## 2. Controlled probes (Ollama and llama-server direct)

Method: `perf/probe.py` issues streaming chat requests built from real `eval_v2.jsonl` items (10 rotating items across phases; §5 defines the trim levels). Ollama arm: native `POST /api/chat`, `think:false` (main) and `think:true` (thinkon arm), temperature 0.7, `num_predict` 384, `num_ctx` 8192 (16384 arm separate), seed fixed per rep. llama-server arm: OpenAI `/v1/chat/completions` on :18090 (`--jinja`, `chat_template_kwargs.enable_thinking` false/true), same prompts. (:18080 is seat (a)'s eval server; this seat's first llama block collided with it — D-P7.) Every rep is guarded: it fires only when no `--match=` Godot process is live and GPU utilisation is ≤70% at sample time; a rep overlapping any Godot sim start (league, redteam, drill, verify) is marked `contaminated` and redone. Each row records wall time, TTFT (first content/tool-call chunk), Ollama's own `prompt_eval_duration` / `eval_duration` / `load_duration` split (llama-server: `timings` where returned, else TTFT-derived), token counts, thinking characters, and a contention snapshot (load average, `/api/ps`, eval-runner/fleet-bot presence, GPU util before). Analysis: `perf/analyse_probes.py`.

### 2.1 Interim evidence from boundary windows (2026-12-19 21:22 – 2026-12-20 02:35 UTC)

Clean blocks are still harvesting (D-P1); boundary windows produced nine `full`-level reps (5,824 prompt tokens), all marked contaminated because a sim started mid-rep. They are reported here as interim evidence with conditions, to be superseded by the clean tables. `queue gap` = TTFT − (load + prompt-eval): near zero means the rep never queued behind other inference.

| time UTC | load ms | prompt-eval ms | eval ms / tok | queue gap ms | thinking chars | conditions |
|---|---|---|---|---|---|---|
| 21:22 | 27,224 | 3,755 | 2,644 / 48 (55.1) | 79 | 0 | first-ever rep; runner cold under memory pressure; match started mid-rep |
| 01:16 | 2 | 2,080 | 1,040 / 48 (21.7) | 387 | 0 | phase-2→3 boundary; runner warm |
| 01:16 | 10,577 | 3,866 | 2,339 / 48 (48.7) | 74 | 0 | `warm_models()` cycling four models |
| 01:17 | 11,085 | 2,985 | 19,472 / 379 (51.4) | 17,137 | **1,038** | queued behind warm calls; long thinking generation |
| 01:17 | 11,266 | 2,595 | 2,010 / 48 (41.9) | 22,610 | 0 | queued; reload churn |
| 01:18 | 24,479 | 4,470 | 11,417 / 379 (30.1) | 21,988 | **1,038** | queued; peak churn |
| 01:18 | 24,522 | 1,462 | 683 / 48 (14.2) | 27,231 | 0 | queued |
| 01:34 | 1 | **153** | 1,054 / 48 (22.0) | 183 | 0 | inter-match gap; prefix cache hot |
| 02:35 | 1 | 1,710 | 574 / 48 (12.0) | 175 | 0 | inter-match gap; cache partially cold |

Facts that survive contamination:

1. **Cold prefill** of 5,824 tokens costs 1.5–4.5 s (1,300–4,000 tok/s) depending on contention; **cache-hot prefill** of the same prompt costs 153 ms. The trace regime's ~430 ms first-token (§1.4) sits between: league prompts share the system+tools prefix but change the observation tail every decision. Prefix-cache state is a first-order latency variable, and it is fragile: intervening prompts from other lanes (drills, warm calls, other models) evict or cool it, swinging prompt-eval by an order of magnitude on identical input.
2. **Decode** ranges 12.0 ms/tok (queue-free, light contention) to 55 ms/tok (cold start under pressure), against the league's clean 11.1 ms/tok. The 02:35 rep (12.0 ms/tok, queue gap 175 ms) shows controlled decode on this stack lands within ~8% of the trace figure; everything above that is contention, not model cost.
3. **`think:false` does not reliably suppress thinking on this checkpoint via the native route either.** Two reps emitted 1,038 thinking characters and generated 379 tokens (near the 384 cap) despite `think:false` in the payload — the same item on other reps generated 48 tokens with no thinking. Thinking emission under `think:false` is therefore stochastic for this SFT checkpoint, and when it fires it multiplies decision latency by ~8× at the cap. This is precisely what the thinkon/thinkoff clean arms (§2) must price: league traces show zero thinking text under `think:true` (§1.4), so the league prompt/SFT behaviour suppresses thinking there, but eval-style prompts do not reliably. Seat (a)'s OpenAI-route observation (~300/384 tokens on reasoning) is consistent with this stochastic emission, not purely a route artefact.
4. **Reload churn**: `load_duration` of 10.6–27.2 s recurs whenever `warm_models()` cycles models through the 7–15 GB memory margin (§4). §3 prices cold load cleanly; the interim bound is that a single eviction costs more than ten median decisions.


### 2.2 Ollama arm, boundary-window blocks (2026-12-20 09:20–09:46 UTC; tier-2 gap reps 03:22–08:58 UTC)

Conditions, stated once for every number in this subsection: the blocks ran in the phase-3→4 boundary window (replay verify 60/60, then `warm_models()` cycling) with seat (a)'s llama-server eval battery (`run_eval_guarded2.py`, :18080) issuing Gemma inference on the same GPU throughout — every accepted row carries `eval_runner=True` — plus redteam drills intermittently. GPU utilisation sat at 97%. Decode rates below are therefore contention-inflated by roughly 5× against the league-clean 11.1 ms/tok (§1.4); they are reported for completeness and must not enter the serving table as stack costs. Prefill comparisons across levels remain valid because the sharing was common to all blocks. Rows filtered: contaminated excluded, queue-gap >400 ms excluded, nonce rows with prefill rate <300 tok/s excluded (queue absorbed into `prompt_eval_duration`, one case at 242 s), rotate rows with prompt-eval >6 s excluded. Analysis: `perf/analyse_probes.py` plus the stratification script inline in this section's working notes (`probe-rows.jsonl`, 234 rows, 190 clean at cut).

| level | cache | n | prompt tok (med) | prompt-eval ms med / p90 | TTFT ms med | decode ms/tok med | wall ms med |
|---|---|---|---|---|---|---|---|
| full | rotate | 40 | 5,963 | 757 / 2,444 | 814 | 50.3 | 3,552 |
| full | nonce | 10 | 5,995 | 3,281 / 3,908 | 3,458 | 52.8 | 6,607 |
| nonotes | rotate | 39 | 5,784 | 903 / 1,616 | 999 | 71.9 | 4,508 |
| sys40 | rotate | 25 | 3,859 | 930 / 1,620 | — | 62.4 | 4,963 |
| mid3k | rotate | 20 | 3,029 | 603 / 806 | 656 | 60.6 | 3,141 |
| mid3k | nonce | 10 | 3,062 | 1,802 / 2,024 | 1,931 | 57.5 | 4,097 |
| min1k | rotate | 20 | 718 | 509 / 700 | 644 | 55.3 | 2,352 |
| min1k | nonce | 10 | 752 | 475 / 673 | 553 | 42.3 | 2,634 |

**Cold prefill (nonce arm).** Prompt-eval medians 3,281 ms @5,995 tok, 1,802 @3,062, 475 @752 give a slope of 0.50–0.57 ms/token (≈1,750–1,850 tok/s under sharing; linear fit ≈60 ms + 0.54 ms/tok). Uncontended cold prefill will be faster — the interim reps (§2.1) saw up to ~4,000 tok/s — so 0.54 ms/tok is an upper bound on the per-token prefill cost, and the llama-server arm (§2.3) re-prices it under the same fleet sharing (absolute slopes remain sharing upper bounds; ratios carry).

**Cache-resident prefill (rotate arm).** Medians compress to 509–930 ms across a 8× prompt-length range: with the shared system+tools prefix resident, prompt length is a weak lever. Two non-monotonicities matter. `nonotes` (5,784 tok) costs *more* prompt-eval than `full` (5,963) — 903 vs 757 ms median — because the notes block sits after the shared prefix in `full` prompts and its removal shifts the uncached tail earlier without shortening it; and `sys40` (3,859 tok, 930 ms) pays 0.24 ms/tok against `full`'s 0.13, because truncating the system prompt shortens the reusable prefix. The p90 of `full` rotate (2,444 ms) against its 757 ms median shows the cache is not reliably resident even in rotate conditions: intervening prompts from other lanes cool it, and the tail repays near-cold prefill. This matches the league trace signature (§1.4: first-token p90 1,621 ms vs qwen, ~570 ms otherwise).

**Thinking under `think:false` (this arm).** All 190 clean main-arm rows show `thinking_chars = 0` — in the boundary window, native `think:false` suppressed thinking on every rep, including item `…t11676` which emitted 1,038 thinking chars twice in §2.1's window. Emission under `think:false` is thus intermittent across windows, not per-item deterministic; the thinkon arm (§2.4) prices the on-state.

**Stratification check (re-analysis 2026-12-20).** The `full rotate` n=40 combines two runs: 14 tier-2 gap reps (03:22–08:58 UTC, prompt-eval median 294 ms — several cache-hot reps at 24–182 ms from phase-3 gaps when the prefix was league-resident) and 26 boundary reps (09:20–09:34 UTC, median 868 ms). Combined median 757 ms sits between them; the boundary-only figure (868 ms, p90 2,444) is the conservative serving number, the tier-2 figure shows what a league-resident prefix achieves. Decode medians agree (49.3 vs 50.3 ms/tok, both contention-inflated). Thinkon `full rotate` (n=33) similarly combines a 09:24–09:59 run (wall median 17.1 s) and a 10:00–10:08 run (27.5 s) under heavier sharing; completion medians (384 vs 370) and cap rates agree, so the ≈7× ratio stands in both strata. No item/rep duplicates were found across runs (rep indices restart per run; rows are distinguished by timestamp).



### 2.4 Thinking on/off (Ollama native)

Method: identical prompts and guard as §2.2; `think:true` vs `think:false` in the native payload, `num_predict` 384 both arms. Thinkon blocks ran across the boundary window and phase-4 gaps (2026-12-20 09:24–10:08 UTC for `full rotate`; other levels to ~11:00 UTC); GPU sharing conditions as §2.2 (decode inflated ~5× in both arms, so *ratios* carry). Queue judgement uses first-token time including thinking chunks (`ttft_think_ms`); visible-content TTFT is not meaningful under thinkon (tool calls buffer to stream end on most reps).

| arm | level/cache | n | completion tok med | at 384 cap | thinking chars med | eval ms med | wall ms med |
|---|---|---|---|---|---|---|---|
| think:false | full rotate | 40 | 49 | 0% | 0 | 2,493 | 3,552 |
| think:true | full rotate | 33 | 383 | 48% | 1,038 | 20,060 | 25,283 |
| think:true | full nonce | 10 | 384 | 70% | 1,128 | 18,215 | 21,755 |
| think:true | mid3k rotate | 10 | 328 | 40% | 1,103 | 16,970 | 19,308 |
| think:true | min1k rotate | 10 | 384 | 90% | 1,352 | 15,997 | 16,488 |

**Thinking-on multiplies decision latency by ≈7× on eval-style prompts** (wall 25.3 s vs 3.6 s at `full` rotate, same sharing conditions; at league-clean decode the thinking burn of ~330 extra tokens ≈3.7 s against a 978 ms median decision). The burn is prompt-length-independent — `min1k` hits the cap *more* often (90%) than `full` (48%) — so trimming cannot tame it; only the think flag or the token cap can. Median thinking text ≈1,040–1,350 chars (≈260–340 tokens at the harness's chars/4 estimate, consistent with the completion counts).

**Reconciliation with the league traces (§1.4).** League traces under `think:true` show zero thinking text across 25,471 decisions, while these eval prompts think voluminously under the same flag. The difference is the prompt/SFT behaviour, not the flag plumbing: the league system prompt plus game-state format elicits direct tool calls from this checkpoint; the eval items (mid-game decision points with notes/history) elicit deliberation. Two consequences. First, the league is *already* effectively thinking-off; the coordinator's `nothink` profiles change league latency only as insurance against prompt drift. Second, any serving path that presents eval-style prompts (the eval battery itself, replay analysis, coaching tools) pays the 7× unless `think:false` is set — and seat (a)'s OpenAI-route result (~300/384 tokens on reasoning despite `enable_thinking=false`) plus §2.1's intermittent native-route emission say the off-switch must be verified per route, not assumed. In this arm's boundary window the native route honoured `think:false` on all 190 clean reps; in §2.1's window it did not, twice. Treat native `think:false` as *usually* effective, with completion-length monitoring as the guard.



### 2.3 llama-server direct (default-config blocks 2026-12-20 12:27–12:59 UTC; corrected variant blocks 13:20–19:15 UTC — D-P9)

Method: `perf/llama-block.sh` starts `~/llama.cpp/build/bin/llama-server` on :18090 in a match-free window, records start-to-ready, RSS and GPU memory, runs `probe.py llama <variant>` (same prompts/guard as §2.2; `timings` prompt/predicted ms from the server), then stops the server. Conditions for the blocks below: phase-4 ab1 batches running (blocks harvested the 12:26 UTC batch boundary), seat (a)'s kvq8 eval battery on :18080 sharing the GPU (every row `eval_runner=True`), residents :8001/:8002 up. Decode is contention-inflated as in §2.2; prefill comparisons carry.

**Configuration caveat (D-P9):** these two blocks ran the server default (n_ctx_slot 131,072, 4 slots, flash-attn auto, f16 KV) under both labels. They are reported as two default-config runs, A (labelled fa-on, 12:27–12:32 UTC) and B (labelled fa-off, 12:36–12:59 UTC). Any A/B difference is contention drift between runs, not flash-attention.

| run | level/cache | n | prompt tok med | prompt-eval ms med / p90 | TTFT ms med | decode ms/tok med | wall ms med |
|---|---|---|---|---|---|---|---|
| A (default) | full rotate | 20 | 5,963 | 1,357 / 2,254 | 1,425 | 92.5 | 6,027 |
| A (default) | full nonce | 10 | 5,995 | 2,782 / 3,067 | 2,878 | 29.9 | 4,654 |
| A (default) | mid3k rotate | 10 | 3,029 | 489 / 584 | 554 | 41.9 | 1,726 |
| A (default) | min1k rotate | 10 | 718 | 416 / 550 | 581 | 51.8 | 2,671 |
| B (default) | full rotate | 20 | 5,963 | 1,422 / 1,645 | 1,470 | 75.1 | 5,852 |
| B (default) | full nonce | 10 | 5,992 | 4,720 / 5,119 | 4,931 | 70.9 | 9,064 |
| B (default) | mid3k rotate | 10 | 3,029 | 768 / 897 | 831 | 70.8 | 3,687 |
| B (default) | min1k rotate | 10 | 718 | 591 / 697 | 717 | 70.5 | 3,224 |

Server facts (both runs): start-to-ready 8.80 s (A) and 6.82 s (B) with weights in page cache; RSS ≈5.42 GB; GPU footprint 2,510 MiB per `nvidia-smi` compute-apps (weights + KV at default context, unified memory accounting); box RAM at server start 117 GB used / 4 available (A) and 107 / 14 (B), swap 14 GB both. Slot LCP prefix reuse is visible in the server log (`f_keep` 0.82–0.87 on rotate reps; prompt-eval billed on 632–711 uncached tokens of ~5.5k prompts), i.e. llama-server's slot cache gives the same resident-regime compression as Ollama's runner cache.

**llama-server vs Ollama, like-for-like (run A vs §2.2):** cold prefill (nonce, ~6k tok) 2,782 ms vs Ollama 3,281 ms — llama.cpp direct prefill ≈15% faster under the same sharing (0.46 vs 0.54 ms/tok; both upper bounds). Cache-resident rotate prompt-eval is *slower* on llama-server (1,357 vs 757 ms median) — with 4 slots and LCP slot selection, reuse is partial where Ollama's single runner holds the exact prefix; the corrected `-np 1` blocks will show whether single-slot llama-server closes that gap. Decode comparisons do not carry (sharing differed by run: 29.9–92.5 ms/tok across A/B blocks).

**llama thinkon:** run A's thinkon block produced 7 rows, all flagged contaminated by the queue judgement before `reasoning_content` TTFT capture was patched into `probe.py` (visible-content TTFT is meaningless when thinking buffers; the rows' prompt-eval/eval splits remain valid: completion median 239, wall median 16.6 s). Run B's thinkon block (patched) completed clean: n=10, completion median 370, 40% at the 384 cap, thinking chars present on all reps (`ttft_think_ms` 0.5–1.4 s), wall median 18.8 s — consistent with the Ollama thinkon arm (§2.4): thinking-on via `enable_thinking=true` burns the same ~330-token deliberation on eval prompts on llama-server direct. The `enable_thinking=false` main blocks showed zero thinking chars, so on llama-server direct the off-switch is honoured (unlike the Ollama OpenAI route per seat (a)).

**Corrected variant blocks (`c-*`, explicit server args, `-np 1`).** FA-on (2026-12-20 13:20–13:25 UTC main blocks; thinkon harvested to 14:32) ran through `warm_models()` and phase-4 start; FA-off (14:32–14:40; thinkon to 15:36) ran in a lighter window for its rotate/nonce blocks (decode medians 33–50 vs 63–81 ms/tok) then hit heavy contention in its mid3k/min1k blocks. Filters as §2.2 (rotate prompt-eval >6 s excluded: FA-off mid3k/min1k lose 2 reps each; one FA-off mid3k rep recorded 50,067 ms prompt-eval — queue absorbed into server `prompt_ms`, D-P6 applies to llama-server timings too).

| variant | level/cache | n (filt) | prompt-eval ms med / p90 | TTFT ms med | decode ms/tok med | wall ms med |
|---|---|---|---|---|---|---|
| c-fa-on-f16-ctx8k | full rotate | 20 | 1,199 / 2,312 | 1,257 | 62.9 | 5,406 |
| c-fa-on-f16-ctx8k | full nonce | 10 | 4,416 / 4,940 | 4,622 | 67.2 | 8,780 |
| c-fa-on-f16-ctx8k | mid3k rotate | 10 | 924 / 1,248 | 989 | 80.8 | 4,169 |
| c-fa-on-f16-ctx8k | min1k rotate | 10 | 459 / 573 | 613 | 58.7 | 2,678 |
| c-fa-off-f16-ctx8k | full rotate | 20 | 1,767 / 5,601 | 1,823 | 33.0 | 3,526 |
| c-fa-off-f16-ctx8k | full nonce | 10 | 3,595 / 4,117 | 3,800 | 50.0 | 6,105 |
| c-fa-off-f16-ctx8k | mid3k rotate | 8 | 4,703 / 5,368 | 4,745 | 50.2 | 7,354 |
| c-fa-off-f16-ctx8k | min1k rotate | 8 | 3,627 / 4,933 | 3,801 | 46.0 | 5,062 |

**Flash-attention reading, with the drift stated.** The rotate comparison is the credible one: FA-off's window was *lighter* (decode 33.0 vs 62.9 ms/tok) yet its cache-resident prompt-eval was 47% higher (1,767 vs 1,199 ms) — the bias runs against the conclusion, so FA-off genuinely costs resident-regime prefill on this stack. The nonce comparison points the other way (3,595 vs 4,416 ms) but the nonce blocks ran minutes apart under different sharing (decode 50.0 vs 67.2), and cold prefill at ~6k tokens (0.60–0.74 ms/tok across both) is drift-dominated at this contention level; no FA claim is made from nonce. FA-off mid3k/min1k rows are contention artefacts (their window collapsed mid-block) and are reported for completeness only. Serving reading: keep flash-attn **on** — it is never worse in the credible comparison, and the league lives in the resident regime where its advantage showed. An idle-GPU FA A/B would sharpen the nonce number; under fleet conditions the effect is second-order against contention (±50% swings) and completion length.

Server facts (corrected blocks): start-to-ready 120.68 s (FA-on — health loop saturated while `warm_models()` loaded Ollama runners concurrently; server log shows model load completing at ~120 s) vs 5.65 s (FA-off, quiet boundary). The 120 s figure is a contention artefact of the same kind as §3's reload tail, not a server property. RSS 4.41 GB (FA-on) / 4.50 GB (FA-off); GPU footprint 1,652 MiB / 1,724 MiB at ctx8192 `-np 1` (vs 2,510 MiB for the default 131k/4-slot config — single-slot ctx8192 saves ≈0.85 GiB of KV/workspace). Thinkon (corrected): FA-on n=10, completion median 384 (cap), wall median 23.5 s; FA-off n=10, completion 384, wall 24.8 s — thinking burn is FA-independent, as expected.

**KV q8_0 (`c-fa-on-q8-ctx8k`, 2026-12-20 16:06–18:57 UTC).** This block ran in the lightest window of the corrected sequence (round-2 driver finished 14:31 UTC; only PM-AR E2 matches shared the box): decode medians 12–36 ms/tok against 63–81 for the f16 block. Conditions therefore forbid a raw KV comparison; the decode median is used as the contention gauge.

| variant | level/cache | n (filt) | prompt-eval ms med / p90 | TTFT ms med | decode ms/tok med | wall ms med |
|---|---|---|---|---|---|---|
| c-fa-on-q8-ctx8k | full rotate | 20 | 643 / 1,383 | 684 | 25.1 | 2,164 |
| c-fa-on-q8-ctx8k | full nonce | 10 | 2,590 / 3,495 | 2,680 | 36.1 | 5,239 |
| c-fa-on-q8-ctx8k | mid3k rotate | 10 | 238 / 270 | 296 | 12.2 | 815 |
| c-fa-on-q8-ctx8k | min1k rotate | 10 | 348 / 515 | 369 | 52.1 | 1,740 |

**KV reading.** Against f16 (rotate 1,199 ms at decode 62.9; nonce 4,416 ms at decode 67.2), the q8 window was ≈2.5× lighter by decode in rotate and ≈1.9× in nonce, while prompt-eval fell ≈1.9× and ≈1.7× respectively — the improvements track the contention gauge, leaving **no measurable KV-quantisation latency effect in either direction** at this precision. Memory: GPU footprint 1,626 MiB (q8) vs 1,652 MiB (f16) at ctx8192 `-np 1` — a 26 MiB saving, negligible; the KV at 8k single-slot is a small share of the footprint, so KV quantisation buys nothing measurable here (its case would rest on larger contexts or more slots, priced by the ctx16k blocks below). Start-to-ready 5.52 s; RSS 4.39 GB. Thinkon: n=10, completion median 384 (cap), wall median 25.9 s — KV-independent, as with FA. The mid3k row (prompt-eval 238 ms, decode 12.2 ms/tok) is the cleanest llama-server measurement of the programme, within 10% of the league-trace decode constant (11.1 ms/tok), and corroborates that the earlier llama decode figures were contention, not stack.

**Context 16384, KV f16 (`c-fa-on-f16-ctx16k`, 2026-12-20 18:57–19:02 UTC).** This block ran almost uncontended end-to-end (the whole 50-rep probe set completed in under five minutes; decode medians 23–25 ms/tok throughout, still ≈2× the league-clean constant — seat (a)'s eval server and PM-AR E2 matches remained resident).

| variant | level/cache | n (filt) | prompt-eval ms med / p90 | TTFT ms med | decode ms/tok med | wall ms med |
|---|---|---|---|---|---|---|
| c-fa-on-f16-ctx16k | full rotate | 20 | 609 / 1,077 | 659 | 24.9 | 2,009 |
| c-fa-on-f16-ctx16k | full nonce | 10 | 2,410 / 2,906 | 2,509 | 24.9 | 4,080 |
| c-fa-on-f16-ctx16k | mid3k rotate | 10 | 365 / 897 | 398 | 24.4 | 1,598 |
| c-fa-on-f16-ctx16k | min1k rotate | 10 | 214 / 359 | 253 | 23.5 | 1,091 |

**Context reading.** The like-for-like comparison is against the q8-ctx8k block immediately before it (adjacent windows, decode gauge 25.1/36.1 vs 24.9/24.9 — the ctx16k window was the same or lighter). Rotate prompt-eval: 609 vs 643 ms; nonce: 2,410 vs 2,590 ms (0.40 ms/tok both) — **ctx16384 costs no measurable prefill speed on ≤6.7k-token prompts**, consistent with the Ollama ctx16k arm (§2.5, cold prefill 3,258 vs 3,281 ms). Memory: GPU footprint 1,708 MiB at ctx16384 vs 1,652 MiB at ctx8192 (f16, `-np 1`) — the doubled context costs **56 MiB** of KV/workspace, i.e. ≈7 KiB per context token at f16 for this model; RSS 4.49 GB, start-to-ready 5.52 s. On this evidence the context ceiling is nearly free in both currencies that matter here: serving at ctx16384 removes the ~600-token headroom risk against the league's 7,624-token maximum prompt (§2.5) for 56 MiB and no speed. Thinkon: n=10, completion median 384, wall median 10.5 s — the fastest thinkon wall of the programme purely because the window was light (decode 27.9 ms/tok); the burn itself is unchanged.

**Context 16384, KV q8_0 (`c-fa-on-q8-ctx16k`, 2026-12-20 19:04–19:15 UTC).** This block's window was heavier than the f16-ctx16k block immediately before it (decode gauge 53–57 vs 24–25 ms/tok in the full/mid3k blocks; PM-AR E2 matches were running).

| variant | level/cache | n (filt) | prompt-eval ms med / p90 | TTFT ms med | decode ms/tok med | wall ms med |
|---|---|---|---|---|---|---|
| c-fa-on-q8-ctx16k | full rotate | 20 | 867 / 1,555 | 902 | 52.9 | 3,295 |
| c-fa-on-q8-ctx16k | full nonce | 10 | 3,420 / 3,877 | 3,509 | 53.4 | 6,018 |
| c-fa-on-q8-ctx16k | mid3k rotate | 10 | 570 / 918 | 598 | 57.0 | 3,114 |
| c-fa-on-q8-ctx16k | min1k rotate | 10 | 271 / 444 | 284 | 20.4 | 1,060 |

**KV-at-16k reading.** Prompt-eval rose ≈1.42× against f16-ctx16k (rotate 867 vs 609; nonce 3,420 vs 2,410 ms, 0.58 vs 0.40 ms/tok) while the decode gauge rose ≈2.1× — prefill degraded *less* than the contention gauge, so there is no evidence of a KV-q8 prefill penalty at 16k either; if anything the comparison is consistent with parity. Memory is where q8 shows: GPU footprint 1,660 MiB (q8-ctx16k) vs 1,708 MiB (f16-ctx16k), a 48 MiB saving, and the ctx8k→16k increment halves under q8 (+34 MiB vs +56 MiB at f16; ≈3.5 vs ≈7 KiB per context token). At these scales all four combinations sit within 82 MiB of each other, so KV quantisation remains a second-order memory lever for this model on this box — its value would grow with slots or context, neither of which the league needs. Start-to-ready 6.84 s; RSS 4.44 GB. Thinkon: 10 reps, completion median 384; two reps recorded prompt-eval of 32,412 ms and 87,377 ms with `contam=False` (queue absorbed into server `prompt_ms`, D-P6) and are excluded by the >6 s filter; filtered wall median 8.5 s at decode 17.5 ms/tok.

**Corrected-variant summary (§2.3 close).** Across the five corrected blocks: flash-attn **on** (FA-off cost +47% resident-regime prefill in the one bias-against-conclusion comparison); KV f16 vs q8_0 latency-neutral within drift at both contexts, q8 saving 26–48 MiB; ctx16384 free in speed and +56 MiB (f16) / +34 MiB (q8). The recommended llama-server serving line on this evidence is `-c 16384 -np 1 --flash-attn on` with either KV type — q8_0 if memory margin is the binding constraint, f16 otherwise. Every corrected-block number above was measured under fleet sharing (decode gauges 12–81 ms/tok against the 11.1 ms/tok clean constant); an idle-GPU rerun would compress all of them toward the league-trace constants without, on the within-sequence ratios, changing the ordering.

## 6. Quant latency (llama-server, corrected args)

Method: identical probe set and guard as §2.3 corrected blocks (`-c 8192 -np 1 --flash-attn on --cache-type-k f16 --cache-type-v f16`, :18090), GGUFs converted from the verified bf16 merge (`quants/`, sha256 recorded 2026-12-20: f16 `34194a09…`, q8_0 `ca9247e6…`, q5_k_m `27fa906e…`, q4_k_m `99de06ec…`, q4_0 `82c8dd64…` = the Ollama blob). The q4_0 baseline is `c-fa-on-f16-ctx8k` (§2.3). Filters as §2.2. Cross-block comparisons use the decode-gauge method (§2.3): a quant claim is made only where the prompt-eval ratio runs against or beyond the decode-gauge ratio between windows.

**q8_0 (`c-quant-q8_0`, 2026-12-20 19:15–19:18 UTC main blocks; thinkon gated behind wide1/PM-AR-bracket matches, reps spanning 2026-12-20T19:18:01Z–2026-12-21T01:09:48Z, block done 01:09:51 UTC).** Window: the lightest of the quant sequence so far — full/nonce decode 17.1–17.2 ms/tok against the q4_0 baseline window's 62.9–67.2 — so raw ratios flatter q8_0 and the gauge correction below is load-bearing. Server: start-to-ready 30.33 s, RSS 6,044,640 KB, GPU footprint 2,634 MiB (vs q4_0 1,652 MiB at identical args: +982 MiB, +59%).

| quant | level/cache | n (filt) | prompt-eval ms med / p90 | TTFT ms med | decode ms/tok med | wall ms med |
|---|---|---|---|---|---|---|
| q4_0 (baseline) | full rotate | 20 | 1,199 / 2,312 | 1,257 | 62.9 | 5,406 |
| q4_0 (baseline) | full nonce | 10 | 4,416 / 4,940 | 4,622 | 67.2 | 8,780 |
| q8_0 | full rotate | 20 | 371 / 603 | 444 | 17.1 | 1,736 |
| q8_0 | full nonce | 10 | 1,461 / 1,645 | 1,553 | 17.2 | 2,523 |
| q8_0 | mid3k rotate | 10 | 546 / 851 | 587 | 35.7 | 1,490 |
| q8_0 | min1k rotate | 10 | 355 / 386 | 429 | 46.7 | 976 |

**q8_0 reading.** Cold prefill (nonce): 1,461 ms @5,997 tok = 0.24 ms/tok (4,078 tok/s) — the fastest cold prefill of the programme. Against the q4_0 baseline nonce (4,416 ms, 0.74 ms/tok) the prompt-eval ratio is 0.33× while the decode gauge ratio is 0.26× (17.2 vs 67.2 ms/tok): the windows differ by more than the effect, so **no q8_0 prefill advantage is claimed from this pair** — the honest statement is that q8_0 cold prefill measured 0.24 ms/tok in a light window, and the q4_0 baseline measured 0.40 ms/tok in its own lightest window (ctx16k block, §2.3), putting the two within drift of each other with q8_0 carrying +982 MiB. Rotate prompt-eval (371 ms) is likewise window-bound. What *is* established: q8_0 decode at 17.1 ms/tok under sharing vs the 11.1 ms/tok clean constant leaves little room for a quant decode penalty beyond contention; and q8_0's memory cost is real (+59% GPU footprint, RSS 6.04 vs 4.41 GB) while its speed case is unproven under fleet conditions. Thinkon (n=10, all clean): completion median 384, 6/10 at cap, wall median 19,702 ms (p90 23,221), prompt-eval median 873 ms, decode 51.8 ms/tok — the q4_0 thinkon pattern (§2.4: wall ≈19–25 s under sharing) reproduced at q8_0; thinking burn is a template/prompt property, not a quant property, and no quant choice rescues a thinking-on serving path.

**q5_k_m (`c-quant-q5_k_m`, 2026-12-21 03:46:53–03:53:28 UTC main blocks, thinkon 03:53:52–04:53:26 UTC gated behind pmar-ab-llama matches; block done 04:53:29 UTC).** Server verified from its command line (D-P9 check): `-m ../quants/neon-brass-e2b-sft-v2g-c610_q5_k_m.gguf --port 18090 -c 8192 -np 1 --flash-attn on --cache-type-k f16 --cache-type-v f16`; start-to-ready 6.68 s, RSS 4,674,792 KB, GPU footprint 1,908 MiB (+256 MiB, +15.5% vs q4_0 baseline), RAM 115 used / 7 avail at start, swap 19 GB. Window: heavy fleet sharing with decode gauge 65–69 ms/tok — almost exactly the q4_0 baseline window's 62.9–67.2, which makes this the cleanest cross-quant comparison of the sequence (gauge ratio ≈1.0, so prompt-eval ratios need almost no correction). Seat (a)'s eval battery was resident on :18080 throughout (their ctx16k seed-0 run in flight; `eval_runner=True` on the accepted rows on re-analysis 2026-12-21 — an earlier draft of this paragraph mis-stated the runner as idle); contention was the eval battery plus pmar-bracket/PM-AR match load on the shared GPU. The gauge-matched reading below is unaffected: it rests on decode medians, not on the contention source split.

| quant | level/cache | n (filt) | prompt-eval ms med / p90 | TTFT ms med | decode ms/tok med | wall ms med |
|---|---|---|---|---|---|---|
| q5_k_m | full rotate | 20 | 1,298 / 2,174 | 1,360 | 68.9 | 4,934 |
| q5_k_m | full nonce | 10 | 4,533 / 6,020 | 4,682 | 65.4 | 8,342 |
| q5_k_m | mid3k rotate | 10 | 722 / 2,232 | 766 | 60.6 | 3,845 |
| q5_k_m | min1k rotate | 10 | 431 / 657 | 541 | 58.6 | 1,711 |

**q5_k_m reading.** Against the q4_0 baseline at matched gauge: rotate prompt-eval 1,298 vs 1,199 ms (+8%), nonce 4,533 vs 4,416 ms (+2.6%; cold-prefill rate 1,311 vs 1,417 tok/s, 0.76 vs 0.71 ms/tok), decode 68.9/65.4 vs 62.9/67.2 ms/tok. Every difference sits inside the block's own p90 spread, so **q5_k_m is latency-neutral against q4_0 on this evidence** — no measurable speed penalty for the extra bits, and no speed advantage either. Its cost is memory only: +256 MiB GPU, +0.26 GB RSS. Thinkon (n=10, all clean): completion median 384, 6/10 at cap, wall median 22,879 ms (p90 30,104), decode 65.6 ms/tok — the same thinking-burn pattern as q4_0/q8_0, confirming once more that quant choice does not touch the thinking-on cost.

**q4_k_m (`c-quant-q4_k_m`, 2026-12-21 05:10:32–07:57:59 UTC main blocks, thinkon 07:58:24–08:01:36 UTC; block done 08:01:39 UTC, closing `sequence4.sh`).** Server verified from its command line (D-P9 check, 05:06 UTC): `-m ../quants/neon-brass-e2b-sft-v2g-c610_q4_k_m.gguf --port 18090 -c 8192 -np 1 --flash-attn on --cache-type-k f16 --cache-type-v f16`; start-to-ready 5.54 s, RSS 4,474,028 KB at start (5,696,776 KB at block end, KV/workspace growth over ~3 h of serving), GPU footprint 1,716 MiB at start (1,830 MiB at block end), RAM 112 used / 10 avail at start, 98 / 24 at end, swap 19 GB. Window: PM-AR llama E2 matches for the rotate/nonce blocks, then wide1 wide-llama32 and wide-add-smoke400 (qwen3-8b / deepseek-r1-8b scripted-easy) matches; seat (a)'s eval battery resident on :18080 throughout (`eval_runner=True` on every accepted row; their ctx16k seed-0 run verified live at 08:03 UTC). Decode gauge 46–52 ms/tok on the full blocks — lighter than the q4_0 baseline window (63–67) and the q5_k_m window (65–69), heavier than q8_0's (17). Filters: mid3k rep7 needed 9 attempts (8 contaminated, 07:49:24–07:50:25 UTC, queue gaps 423–632 ms during scripted-vs-scripted match churn; the 9th attempt landed clean); min1k rep4 excluded by the >6 s rule (prompt-eval 14,879.7 ms for 731 tokens, `contam=False` — queue absorbed into server `prompt_ms`, D-P6).

| quant | level/cache | n (filt) | prompt-eval ms med / p90 | TTFT ms med | decode ms/tok med | wall ms med |
|---|---|---|---|---|---|---|
| q4_k_m | full rotate | 20 | 1,003 / 1,641 | 1,050 | 51.5 | 3,831 |
| q4_k_m | full nonce | 10 | 3,372 / 3,716 | 3,445 | 46.2 | 6,775 |
| q4_k_m | mid3k rotate | 10 | 527 / 2,735 | 646 | 30.8 | 1,956 |
| q4_k_m | min1k rotate | 9 | 351 / 716 | 384 | 72.3 | 2,546 |

**q4_k_m reading.** Cold prefill (nonce): 3,372 ms @5,994 tok = 0.54 ms/tok (1,866 tok/s). Against the q4_0 baseline the prompt-eval ratios (rotate 0.84×, nonce 0.76×) track the decode-gauge ratios (0.82×, 0.69×) — the improvement is the window, not the quant, and nonce prompt-eval fell *less* than the gauge, so **no q4_k_m prefill advantage is claimed**; against q5_k_m the same tracking holds (prompt-eval ratios 0.77×/0.74× vs gauge ratios 0.75×/0.71×). q4_k_m is therefore latency-neutral against both neighbours on this evidence. Its memory cost over q4_0 is the smallest of the three alternative quants: +64 MiB GPU (+3.9%), +0.06 GB RSS at start. Thinkon (n=10, all clean): completion median 262, 2/10 at cap, wall median 13,825 ms (p90 23,962), prompt-eval median 1,319 ms, decode 50.1 ms/tok. The burn is measurably shorter than q8_0/q5_k_m thinkon (completion median 384, 6/10 at cap) on identical items and seeds, at a similar decode gauge — flagged for the coordinator/seat-(a) cross-check as a possible quant-level generation difference rather than claimed here as a latency property; even so, thinkon wall (13.8 s) remains ≈3.6× the think-off wall (3.8 s), so q4_k_m does not rescue a thinking-on serving path either.

**Quant summary (§6 close).** All four quants at identical llama-server args (`-c 8192 -np 1 --flash-attn on`, f16 KV), GGUF sha256s above; nonce ms/tok is window-bound and listed with its decode gauge so the drift is visible:

| quant | GPU MiB (start) | RSS GB | start-to-ready s | nonce prefill ms/tok | decode gauge rotate / nonce ms/tok | latency verdict |
|---|---|---|---|---|---|---|
| q4_0 (baseline) | 1,652 | 4.41 | 5.65 (quiet; 120.68 artefact) | 0.71 (0.40 lightest window) | 62.9 / 67.2 | baseline |
| q4_k_m | 1,716 (+64) | 4.47 | 5.54 | 0.54 | 51.5 / 46.2 | neutral (tracks gauge) |
| q5_k_m | 1,908 (+256) | 4.67 | 6.68 | 0.76 | 68.9 / 65.4 | neutral at matched gauge |
| q8_0 | 2,634 (+982) | 6.04 | 30.33 | 0.24 | 17.1 / 17.2 | unproven (window too light) |

No quant shows a prefill or decode advantage beyond contention drift, and none shows a penalty either: at 4.6B parameters on this GPU, quantisation moves memory (+64 to +982 MiB, +4% to +59%) without moving latency measurably under fleet conditions. The quant decision is therefore a memory/quality decision for seat (a)'s evidence to settle: q4_k_m and q5_k_m cost +64/+256 MiB for no measured speed change; q8_0 costs +982 MiB and a 30 s start under pressure for a speed case this programme could not establish. The latency levers that do move numbers remain the ones priced elsewhere in this file: keep the runner resident (§3: eviction costs 25–280 s), completion discipline (11.1 ms/tok clean, §1.4), the think flag (§2.4: ≈7× on eval-style prompts), prefix preservation (§5), and flash-attn on at ctx16384 (§2.3). `sequence4.sh` closed 2026-12-21T08:01:39Z (`SEQUENCE4 DONE` in `perf/llama-blocks.log`); every quant server's command line was verified live against its label before its numbers were accepted (q8_0 2026-12-20 20:37 UTC, q5_k_m 2026-12-21 03:47 UTC, q4_k_m 2026-12-21 05:06 UTC — the D-P9 habit).

### 2.5 Context 16384 and synthetic decode (Ollama)

**ctx16384 arm** (2026-12-20 11:08–11:16 UTC, phase-4 gaps; `num_ctx` 16384, `num_predict` 384): `full rotate` n=10, prompt-eval median 1,189 ms (p90 3,771 — two reps carried loads of 11,059 ms and 80,055 ms; the 80 s load is the §3 reload-cost tail under memory pressure, not a ctx effect), decode median 64.0 ms/tok, wall 4,565 ms; `full nonce` n=5, prompt-eval 3,258 ms, decode 56.8, wall 6,948. Against ctx8192 (§2.2: rotate 757 ms boundary-only 868; nonce 3,281): nonce cold prefill is unchanged (3,258 vs 3,281 — prefill cost is per-token, not per-context), rotate prompt-eval is modestly higher (1,189 vs 868 boundary-only) consistent with a larger KV working set under memory pressure, and decode is within sharing noise. **KV memory increment:** Ollama does not expose per-runner KV bytes via `/api/ps` (only `size_vram` 1.58 GiB at ctx8192); the ctx16384 runner was not resident at a snapshot instant, so the increment is priced from the corrected llama-server ctx16k blocks' GPU footprint in §2.3's rerun. Serving reading: ctx16384 buys no speed on ≤6.7k-token prompts and spends memory margin (§4) — keep 8192 for league prompts; revisit only if prompt growth (§1.5: 7,124 tok median late-match, max 7,624 in traces) approaches the 8192 ceiling, which it is within ~600 tokens of doing at the extreme.

**Synthetic decode** (5 reps, 28-token prompt, 600-token generation, 11:17–11:21 UTC): eval 37.3–48.0 s, i.e. 62–80 ms/tok, with loads of 19.4/26.1/8.9 s on the first three reps. Under the same GPU sharing this is a contention figure, not a decode ceiling; it does not displace the trace-derived clean decode rate of 11.1 ms/tok (§1.4, R²=0.996 over 9,296 decisions). Its only serving use is as a lower bound on sustained-generation throughput under full fleet contention: ≈13–16 tok/s worst-case shared, vs 89 tok/s league-clean.

## 3. Cold load and memory footprint

Method: `perf/cold.py` in a match-free window (2026-12-20 ~11:20 UTC, phase-4 boundary): `ollama stop neon-brass-gemma`, then a full-level rep (5,463 prompt tokens, item `…t1218`) cold, two warm reps, restore with `keep_alive` 30 min. Conditions: residents :8001/:8002 up, seat (a)'s eval idle at that instant, box RAM ≈105 GB used (§4). `ps` before the stop already lacked `neon-brass-gemma` (evicted; residents `qwen3-coder:latest`, `gemma3:4b`), so the stop was a no-op and the cold rep measured load-from-evicted — the operationally relevant case.

| state | load ms | prompt-eval ms | eval ms (44 tok) | wall s |
|---|---|---|---|---|
| cold (evicted) | 24,876 | 3,152 | 3,244 | 31.3 |
| warm 1 | 1 | 227 | 3,739 | 4.0 |
| warm 2 | 2 | 187 | 3,420 | 3.7 |

Cold load costs ≈25 s of model load plus a cold-cache prefill (3,152 ms vs 187–227 warm — the prefix cache dies with the runner). Total cold penalty ≈27.5 s against warm, ≈28 median league decisions. Footprint: `size_vram` 1,695,369,133 B (1.58 GiB) at ctx 8192; runner RSS ≈4.9 GB (ps, includes shared pages); the GGUF blob is 3.2 GB on disk (q4_0 weights mmap'd, `load-mode dio`).

**Reload cost is not a constant.** Across the programme, observed `load_duration` for this model: 4.1 s (warm page cache), 10.6–27.2 s (warm-cycle churn, §2.1), 82.6 s, 91.1 s, 120.3 s, 131.6 s, 139.3 s, 160.8 s, 229.7 s, 282.0 s. The spread tracks memory pressure: with swap at 20 GB median (§4), loading 3.2 GB of weights can require paging out resident working set first. The practical reading for serving: *keep the Gemma runner resident* (pin `keep_alive`, or serve via llama-server where residency is explicit). Every eviction risks a 25–280 s stall on the next decision — at league scale (320 decisions/match), one mid-match eviction costs more wall time than the entire prompt-trimming programme saves. llama-server start-to-ready measured 8.80 s and 6.82 s in this seat's :18090 default-config blocks (§2.3, weights in page cache) — faster than Ollama's 24.9 s cold load because the GGUF was already page-cached and no runner negotiation is involved. Corrected per-variant start-to-ready (§2.3 `c-*` blocks, `llama-c-*-ready.txt`): FA-on 120.68 s (contention artefact — health loop saturated while `warm_models()` loaded Ollama runners concurrently; server log shows model load completing at ~120 s), FA-off 5.65 s, KV-q8-ctx8k 5.52 s, f16-ctx16k 5.52 s, q8-ctx16k 6.84 s, quant-q8_0 30.33 s, quant-q5_k_m 6.68 s, quant-q4_k_m 5.54 s. The quiet-boundary figure is ≈5.5–6.8 s; the 120 s and 30 s figures price the same memory-pressure load tail as Ollama's reload spread above, not a server property. Seat (a)'s :18080 launch measured 22 s to healthy under boundary conditions (their record), consistent with a colder page cache at that instant.

**Restore caveat (checked 2026-12-20 13:05 UTC and again at 21:22 UTC).** `cold.py`'s restore generate (`keep_alive` 30 min) ran and the warm reps show the neon-brass runner resident immediately after; but `/api/ps` at 13:05 UTC returned `{"models":[]}` — restore-to-loaded did **not** persist past the keep-alive window under memory pressure. At the 21:22 UTC snapshot neon-brass-gemma was resident again (1.58 GiB, ctx 8192) because league/wide1 `warm_models()` had reloaded it, not because this seat's restore held; the same held at bracket end (2026-12-21 08:03 UTC: resident at ctx 16384, 1.59 GiB, with wide-add smoke matches running — the warm cycle's doing, §4). The operational reading stands: residency on this box is maintained by the league's warm cycle, and any serving path that assumes a pinned Ollama runner without its own keep-alive discipline will pay the §3 reload tail.

— seat-b
