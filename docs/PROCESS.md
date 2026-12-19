# Process record — Neon Brass on the Thor (and ProArt plan)

Written as the work happens, per the documentation doctrine. Times UTC.

## 2026-12-19 03:47 — booking and clone
- Booked the Thor on the agent-inbox schedule board (lane neon-brass-thor, commit a859e01).
- Cloned statechangelabs/neon-brass to ~/neon-brass-thor/neon-brass at ec6539a
  ("release check: move the cron to minute 23..."). Read docs/setup.md,
  docs/profiles.md, docs/harness.md, docs/scenarios.md, docs/online.md.
- Key facts from the docs: harness is Python stdlib only; bot profiles are
  markdown files (model + <=600-char strategy prompt); harness/profiles.py
  already provides match/league round-robin with replay verification;
  harness/scenarios.py scores the four drills; thinking time costs game
  ticks (ceil(latency_ms/50)), so slow models are handicapped by design.

## 2026-12-19 03:51 — Godot 4.7 ARM64
- Downloaded Godot_v4.7-stable_linux.arm64.zip (74,806,024 bytes) single-stream.
- Verified against the official SHA512-SUMS.txt: OK.
  sha256 of the zip: db5aa126353a18fd664818e4f1b9cfffaa77e32d4c9af0ea87e8f028a395a1ed
- godot --version: 4.7.stable.official.5b4e0cb0f. Project import: 7.9 s.
- Drill proof: --scenario=focus_fire --seed=3 --p0=scripted -> JSON summary,
  result lose, score 30, final_hash_hex 00000000b0aea3d5, 40 ms wall.
- Replay verification of that drill: ok:true, expected == got. Determinism holds on ARM64.
- Scripted-vs-scripted default match, seed 7, 12000 ticks: tick_cap, winner 2,
  6.1 s wall.

## 2026-12-19 03:53 — purpose-trained model download started
- akshayrakheja/neon-brass-gemma4-e2b-sft-v2g-c610-gguf,
  neon-brass-e2b-sft-v2g-c610_q4_0.gguf, 3,349,510,272 bytes.
- Expected sha256 (HF LFS oid): 82c8dd64be015c1fa2a48a899bc16c13d3e89fb3bc072b0cc65f422a6149640a
- Single-stream curl with resume, running in the background (~1.4 MB/s observed).
- Serving plan: import into Ollama (ollama create) so no llama-server build is
  needed; fall back to building llama.cpp only if Ollama rejects the arch.

## 2026-12-19 04:05 — model smoke tests (measured)
- llama3.2:3b: 3.8 s per decision, but 0 valid commands on the smoke run
  (emitted an unknown tool "use"). Small-model tool calling is the weak point.
- qwen3.5:9b: first smoke timed out at 60 s (cold load); warm, 3.2 s per
  decision, 4 valid commands, clean PLAN line. Lesson baked into league.py:
  warm every model before a batch.
- nemotron-3-nano:30b: two 60 s smoke timeouts under memory pressure
  (19 GiB available; residents hold the rest). A patient warm-up then
  loaded it in 30.7 s. It is usable warm, expensive cold.
- Probe match, qwen35-rusher vs scripted:easy, seed 1, 8000 ticks:
  qwen LOST at the tick cap. 83 decisions, avg latency 4.73 s, 1 timeout,
  ~10 min wall. Replay verified (hash 00000000942bdf2a). The purpose-built
  scripted bot beats a general 9B model at this game; the fine-tuned
  Gemma is the interesting seat.

## 2026-12-19 04:13 — dashboard live
- The Thor portal is a 3,048-line FastAPI app Casey uses daily; adding a
  route would mean editing and restarting his service, which the lane
  rules forbid. Decision: standalone stdlib server on :8240
  (systemd unit neon-brass-dashboard), serving dashboard/ at / and
  results/ at /results/. Verified answering on the LAN address
  (192.168.0.78:8240) from the Thor. A second-device check via the Orin
  was not possible: its tunnel refused the connection (same state as
  2026-12-13). iPad proof is therefore still owed by a human on the Wi-Fi.

## 2026-12-19 04:15 — ProArt: dark, both routes
- Thor-hub route (192.168.0.78:2206): connection refused — the WSL
  autossh tunnel is not parked.
- Direct route (proart.config via Oracle 2222): connection refused.
- Waking the ProArt is a desk act. The ProArt leg is therefore a
  ready-to-run install script (proart/install-proart.ps1) reflecting
  Casey's design: rendered Windows build, remote-API seat, cross-box
  match against the Thor over the LAN. Not retried in a loop.

## 2026-12-19 04:40 — Gemma imported; online machinery proven; first publish
- GGUF download finished: 3,349,510,272 bytes, sha256
  82c8dd64be015c1fa2a48a899bc16c13d3e89fb3bc072b0cc65f422a6149640a — exact
  match with the Hugging Face LFS oid. Imported into Ollama as
  neon-brass-gemma (ollama create). Warm smoke: 3.09 s per decision,
  native tool call, PLAN in the trained style. No llama-server build needed.
- Drills (4 scenarios x 3 seeds, replay-verified): qwen35-rusher 41.8,
  llama32-turtle 23.9, scripted:hard 21.1, nemotron30-balanced 20.3,
  scripted:normal 13.7, scripted:easy 12.6 (mean score). The LLMs crush
  the scripted bots on retreat_wounded (91.3 / 60.7 / 39.3 vs 6.0) —
  scripted bots do not retreat.
- Online: the local match server (wrangler dev) refused the repo's
  compatibility date 2026-12-01 (binary supports 2026-10-26); starting
  it with --compatibility-date 2026-10-26 works. Server live on
  ws://192.168.0.78:8799, status endpoint answering on the LAN address.
  Two headless clients created and joined room JX8GRQ and are playing
  in lockstep (scripted:easy vs scripted:hard, v2). Note: --max-ticks
  is ignored by online create (72000 default), so this proof match runs
  until an HQ falls.
- Published: github.com/SuperInstance/neon-brass-thor (public, MIT),
  verified by a fresh clone. Publish route from the Thor: git bundle ->
  Oracle -> gh push (the Thor's own gh token is dead).
- League phase 1 (league-20261219-a) running: 5 seats, 20 matches,
  6000 ticks, v1. Early: scripted:hard beat scripted:easy twice;
  qwen35-rusher vs llama32-turtle drew twice at the tick cap.

## 2026-12-19 06:15 — League complete; final numbers
- League phase 1 (league-20261219-a, 20 matches, 6000 ticks, v1) finished.
  Every replay re-verified: 20/20 ok. The playtest lane's gemma batch
  (playtest-20261219, 12 matches) also finished; its replays verified
  12/12. The dashboard merges both batches.
- Final merged standings (32 matches):
  scripted:hard 14W 0D 0L (undefeated — the scripted bot still beats
  every local LLM at 6000 ticks); gemma-sft-balanced 3W 1D 2L
  (avg latency 1.95 s — the only LLM with wins, and the fastest thinker
  of the serious seats); llama32-turtle 0W 8D 6L (0.96 s);
  nemotron30-balanced 0W 6D 2L (4.05 s); qwen35-rusher 0W 9D 5L
  (6.73 s — pays ~135 ticks per decision); scripted:easy 0W 6D 2L.
- Reading: at 6000 ticks most LLM matches end at the cap. The trained
  Gemma wins because it decides in ~2 s and plays the trained policy;
  general models think longer and convert less. Next lever is tick
  budget and per-seat max_think_ms, not more models.
- Online proof match finished: scripted:hard beat scripted:easy by HQ
  destruction at tick 8691 (v2); both clients' replays verify to the
  identical hash 00000000f9c09294. The match server now runs as the
  neon-brass-online systemd service on ws://192.168.0.78:8799.
- Dashboard: http://thor.local/neon-brass (portal route, wired by the
  playtest lane) and the standalone http://thor.local:8240 both serve
  the same page. Second-device (iPad) proof still owed by a human on
  the Wi-Fi — the Orin tunnel was down.
- ProArt: still dark at final check (see report). Rendered-seat install
  script is in proart/.
