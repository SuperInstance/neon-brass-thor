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

## Deficits (seat b, running)

- **D-P1. Probe throughput is gap-bound.** Inter-match gaps inside a batch are effectively zero (measured: match pid changes with no match-free instant at 0.1 s polling; batches launch the next Godot immediately). Usable windows are batch boundaries (replay verify ≈30 s, courtesy + `warm_models()`), and every guarded lane (eval battery, redteam, drills, this seat) fires into the same windows. `warm_models()` alone took ~20 min under contention on 2026-12-19. Probe blocks therefore complete over hours, not minutes; §2/§3/§5 tables fill as windows allow. This mirrors seat (a)'s D1.
- **D-P2. Thor SSH tunnel flapped twice** (2026-12-19 ~22:00 and ~22:40 UTC): Oracle-side `thor-tunnel` sessions wedged (listener accepting, no banner; later no listener while autossh restarted on "Timeout, server 147.224.38.131 not responding"). Recovery: killing the wedged Oracle-side sessions so autossh re-established the forward. On-box work (probe sequence, tegrastats) was unaffected; only agent access was lost. The portal via the Tailscale proxy answered throughout, confirming the Thor itself was healthy.
- **D-P3. bf16 shard 2 failed sha256** (`merged-bf16/fetch.log`, 2026-12-19 22:00:59 UTC: got `dcf1266d…`, want `11d9b14c…`); shard 3 fetching at last check. §6 quant latency is gated on the coordinator's GGUF conversions from a complete, verified bf16 — timeline slips by the shard-2 refetch.
- **D-P4. No GPU clock telemetry.** `nvidia-smi` reports SM/memory clocks `[N/A]` on this Thor driver, so thermal-throttling evidence rests on temperature/power plateaux, static overcurrent counters, pinned CPU frequency, and the constancy of decode ms/token — strong in aggregate, but not a direct clock reading.
- **D-P5. Guard-pattern false positives.** A bare `pgrep -f "cli_main.gd -- --match="` matches sibling agents' shell commands that merely mention the pattern; this seat's guard filters to real `tools/godot` processes. Any lane using the bare pattern (including the inherited eval runner) can be held by another agent's command line. Coordinator may wish to standardise the filtered form.

## 5. Observation-trimming latency curve (definitions shared with seat a)

Seat (a)'s trimming section was still pending when this seat defined levels, so the levels below are this seat's, offered for adoption so quality (seat a) and speed (seat b) are measured on identical variants. All levels are built from real `eval_v2.jsonl` items (messages + the 14 v2 tools), rotating 10 items spread across early/mid/late phases:

| level | construction | what it removes |
|---|---|---|
| `full` | system + user + tools, unmodified | — (baseline; ≈6.5k prompt tokens in league traces) |
| `nonotes` | user with the "Your recent notes:" history block removed | accumulated PLAN history (grows over a match) |
| `sys40` | system truncated to 4,000 chars + `nonotes` user + tools | tail of the rules text |
| `mid3k` | system 2,500 chars + `nonotes` user capped at 1,400 chars + tools | most rules text + late state lines |
| `min1k` | system 1,200 chars + user 800 chars, **no tools** | latency floor only; not quality-valid (no tool definitions) |

Two cache arms per level: `rotate` (items rotate, so the constant system+tools prefix is cache-resident — the league-realistic condition) and `nonce` (a unique reference code prepended to the system text each rep, defeating prefix reuse — the cold-prefill condition). The difference between arms prices the prefix cache; the `nonce` slope across levels prices raw prefill per token; the `rotate` slope prices what trimming actually saves in a match. Results in §2/§5 tables below as blocks complete.

---

## 4. Sustained thermals / power / memory (passive; attached to round-2)

Method: `tegrastats --interval 1000` from 2026-12-19 21:05 UTC (log `perf/tegrastats-20261219.log`, still running), plus `nvidia-smi` 1 Hz query loop from 21:07 UTC (`perf/nvidia-smi-20261219.log`; SM/memory clocks report `[N/A]` on this Thor driver, so clock-based throttling evidence is unavailable — see deficits). Passive only; no inference issued by this seat during the bracket window. Conditions: round-2 match `qwen35-rusher_vs_scripted-hard__sh__s3` live, fleet bots active, bf16 fetch running, residents :8001/:8002 up.

Twenty-minute cut (21:05–21:26 UTC, 1,232 tegrastats samples + 1,096 nvidia-smi samples, spanning qwen-hard and qwen-gemma league matches, drills, and inter-batch verify windows):

| signal | min | median | p95 | max |
|---|---|---|---|---|
| GPU temp | 51.0 °C | 71.4 °C | 74.1 °C | 74.6 °C |
| CPU / Tj temp | 51.8 °C | 73.5 °C | 77.9 °C | 78.5 °C |
| GPU power (VDD_GPU) | 4.7 W | 37.0 W | 43.6 W | 48.0 W |
| Board input (VIN) | 28.9 W | 92.6 W | 120.4 W | 128.6 W |
| RAM (tegrastats) | 104.6 GB | 109.0 GB | 117.7 GB | 122.3 GB of 125.7 GB |
| Swap used | 7.70 GB | 7.76 GB | 8.33 GB | 8.34 GB of 49.2 GB |
| GPU util (nvidia-smi) | 0% | 96% | — | 98% |
| CPU freq (min across cores) | 2601 MHz | 2601 MHz | 2601 MHz | 2601 MHz |

Five-minute medians show temperature tracking load, not drifting upward: GPU 73.6 °C (21:05) → 72.4 → 69.4 → 59.5 °C (21:20, verify/warm window) at GPU power 35–39 W throughout. Throttling evidence: none. CPU frequency never left 2601 MHz, GPU temperature plateaued in the low 70s under sustained 96–98% utilisation and fell when load fell, and both overcurrent counters were static across the full window (`oc2` 657, `oc3` 56,949 at both ends; the large absolute values are historical). The honest caveat stands: without SM clocks (reported `[N/A]`), a GPU clock reduction at constant temperature cannot be excluded from sensors alone; the probe programme's repeated identical reps act as the clock proxy — sustained decode tok/s is the throttling test that matters, and §1.4 already shows league decode at a constant 11.1 ms/token across 9,296 decisions spanning hours of league play, which is itself strong evidence against progressive thermal throttling of inference.

Memory is the tight resource, not thermals. Bracket start (21:07 UTC, `perf/bracket-start-mem.txt`): 106 GB used, 16 GB available. Mid-bracket (21:26 UTC, `perf/bracket-mid-mem.txt`): **114 GB used, 7 GB available**, swap creeping 7.7 → 8.3 GB, tegrastats RAM peaking at 122.3 of 125.7 GB. Ollama residents at mid-bracket: nemotron-3-nano:30b 24.4 GB `size_vram` (ctx 16384), qwen3.5:9b 6.1 GB (ctx 16384), neon-brass-gemma 1.7 GB `size_vram` (ctx 8192; runner process GPU memory 1,902 MiB — the E2B's per-layer-embedding weights evidently do not all sit in the runner's GPU allocation). GPU process memory: :8001 Coder 24.0 GB, :8002 Qwen3-VL 22.6 GB, Ollama runners 23.6 + 6.9 + 1.9 GB, `ml/.venv` python 6.9 + 2.7 GB, plus a sibling seat's llama-server at 1.8 GB. Consequence already observed: a Gemma cold load under this pressure took 27.2 s (`load_duration`, §3) against a 3.3 GB model — page-reclaim-bound, not bandwidth-bound. Any serving change that adds residency (parallel slots, larger KV, q8_0 weights) spends from a 7 GB margin while nemotron-30b is resident; §6 prices each quant against this margin.


## 2. Controlled probes (Ollama and llama-server direct)

Method: `perf/probe.py` issues streaming chat requests built from real `eval_v2.jsonl` items (10 rotating items across phases; §5 defines the trim levels). Ollama arm: native `POST /api/chat`, `think:false` (main) and `think:true` (thinkon arm), temperature 0.7, `num_predict` 384, `num_ctx` 8192 (16384 arm separate), seed fixed per rep. llama-server arm: OpenAI `/v1/chat/completions` on :18080 (`--jinja`, `chat_template_kwargs.enable_thinking` false/true), same prompts. Every rep is guarded: it fires only when no `--match=` Godot process is live and GPU utilisation is ≤70% at sample time; a rep overlapping any Godot sim start (league, redteam, drill, verify) is marked `contaminated` and redone. Each row records wall time, TTFT (first content/tool-call chunk), Ollama's own `prompt_eval_duration` / `eval_duration` / `load_duration` split (llama-server: `timings` where returned, else TTFT-derived), token counts, thinking characters, and a contention snapshot (load average, `/api/ps`, eval-runner/fleet-bot presence, GPU util before). Analysis: `perf/analyse_probes.py`.

### 2.1 Interim evidence from the phase-2→3 boundary window (2026-12-20 ~01:16 UTC)

Clean blocks are still harvesting (D-P1); the first window produced four reps on the `full` level (5,824 prompt tokens, 48 completion) that were all marked contaminated because phase-3 setup and redteam drills started sims mid-rep. They are reported here as interim evidence with their conditions, to be superseded by the clean tables:

| rep | load_ms | prompt_eval_ms | eval_ms (48 tok) | wall_ms | conditions |
|---|---|---|---|---|---|
| 1 | 2 | 2,080 | 1,040 (21.7 ms/tok) | 3,504 | runner warm; league verify ending |
| 2 | 10,577 | 3,866 | 2,339 (48.7 ms/tok) | 16,856 | runner reloaded; `warm_models()` cycling models |
| 3 | 11,266 | 2,595 | 2,010 (41.9 ms/tok) | 38,481 | reload again; phase-3 warm + drills starting |
| 4 | 24,522 | 1,462 | 683 (14.2 ms/tok) | 53,898 | reload under peak churn |

Three facts survive the contamination: (i) cold prefill of 5,824 tokens costs 1.5–3.9 s (1,500–4,000 tok/s) depending on contention — the trace regime's ~430 ms first-token (§1.4) is therefore overwhelmingly prefix-cache effect, as suspected; (ii) decode under contention degrades from the league's clean 11.1 ms/tok to 14–49 ms/tok — GPU sharing with concurrent sims/warm calls, not a model property; (iii) runner reloads during `warm_models()` churn cost 10.6–24.5 s each (§3 prices this properly), and they recur because four models cycle through a memory margin of 7–15 GB (§4). None of these numbers enters the serving table; they bound what the clean blocks must beat.

*(Clean §2 tables, §3 cold-load, §5 trimming curve and §6 quant rows follow as blocks complete.)*

*(§4 will be re-cut over the full bracket at the end.)*

— seat-b
