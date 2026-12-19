# Playtest — Neon Brass fleet system, 2026-12-18

Cold-user playtest directed by Casey ("Thoroughly play test everything",
2026-12-18 19:41 AKST). The playtester is not the builder: every cell
below carries evidence (a file, a hash, a number, an HTTP status), and
deficits lead. Times AKST unless marked UTC. Playtest scratch lives on
the Thor at `~/neon-brass-playtest/`; playtest batches use their own ids
(`playtest-*`) so the builder's batch is never touched.

## Headline deficits (found, then fixed where small)

1. **The promised dashboard address 404ed.** `thor.local/neon-brass`
   redirected to the portal, which had no such route; the dashboard
   lived only on `:8240`. The builder's PROCESS.md records a deliberate
   decision not to edit Casey's live portal. The playtest judged the
   promised address the stronger claim: added a proxy route
   (`/neon-brass/` → `127.0.0.1:8240`, 307 from the bare path) plus a
   nav entry, verified every other portal page still answers, and
   pushed it (SI-Thor/thor-portal @ eed2598). Both addresses now work.
2. **Standings collapsed every model seat into one row.**
   `parse_batch` took seat identity from `players[].controller`, which
   is only the kind (`"llm"`). Fixed to use the manifest `labels`
   (`profile:qwen35-rusher` etc.).
3. **Replay verification was claimed but never ran.** The dashboard
   footer and README said every counted result re-ran its replay;
   `profiles.py league` has no verify step (batch summary reports
   `verify: {checked: 0}`) and manifest entries carried
   `verified: null`. `league.py` now re-runs every finished match's
   replay (`--verify-replay`) and records the result per match before
   writing standings. Batch `league-20261219-a` was started before
   this fix; its replays are verified by the playtest separately
   (below).
4. **The dashboard showed empty tables while data sat on disk.**
   Drills produced by `run-drills.sh` were never aggregated (the
   dashboard read only `results/drills/summary.json`, which that path
   never writes), the drill render expected counts where the files
   hold run lists, and mid-batch standings were blank. Fixed:
   per-seat aggregation + normalisation, live-batch partial table
   labelled "batch in progress".
5. **A dead model seat looked like a playing seat.** A profile
   pointing at a nonexistent Ollama model completed its drill as an
   ordinary loss; the match summary does record `errors: 2,
   commands: 0`, but standings hid it. Standings now track
   errors/commands and the dashboard shows an Errors column.
6. **The stranger path died with a traceback.** A fresh clone running
   `league.py drills` hit `FileNotFoundError` for the missing game
   clone; the README documented no setup at all. Added a preflight
   that names the missing piece and a "Setup from scratch" section,
   then re-ran it verbatim in a scratch tree (below).
7. **The ProArt install script would have thrown on first run.**
   `latest.json` nests builds under `files.windows` with a relative
   URL; the script read `$latest.windows`. Fixed.
8. **Playtest backup swept into the publish.** `league.py.bak-playtest`
   (created by the playtest) was committed to the public repo by the
   builder's publish. Removed; `*.bak*` gitignored. Owned here because
   the playtest created the file.
9. **Two agents patched the same file in parallel.** At 19:57 the
   builder independently fixed the seat-label and replay-verification
   bugs in their copy of `league.py`, overwriting the playtest's
   already-published fixes on the Thor (the repo kept them). The
   builder's versions were weaker (raw drill shape the page cannot
   render, exit-code-only verification). The playtest restored the
   repo version to the Thor and re-verified the dashboard. Lesson
   recorded for the lane: one writer per file, or coordinate the
   merge — convergent fixes still collide.

## Protocol cells

### 1. Game core — PASS
- Four drills headless vs scripted, seed 3: all return sane JSON
  (focus_fire lose/30, hold_the_choke lose/0, mining_under_raid
  lose/17, retreat_wounded lose/5; hashes recorded in
  `~/neon-brass-playtest/`). The default scripted seat loses all four.
- Scripted-vs-scripted full matches complete with HQ kills
  (batch a: hard beats easy twice, 5021/5850 ticks).
- Determinism: replay of `scripted-easy_vs_scripted-hard__hs__s1`
  re-ran to the identical hash `0000000099164696`, winner 1, 1.2 s.
  Playtest mirror replay likewise identical (`0000000029b75f27`).

### 2. Model seats — PASS with a quality caveat
- All four Thor profiles + the ProArt `sonnet-showcase` profile
  validate (rc=0). Malformed profiles are rejected rc=1 with plain
  errors ("must match the file name", "must start with a '---' line").
- Traces show real tool-call orders (gather/move/build/train/
  set_rally), near-zero rejections, zero errors for the three Ollama
  seats in batch a so far. Median decision latency: qwen3.5:9b
  ~4.6–6.4 s, llama3.2:3b ~0.6–0.7 s, nemotron-3-nano:30b ~2.9 s
  (warm; cold loads are the expensive part, hence league.py's warm-up).
- Failure honesty: nonexistent-model seat fails visibly in the match
  summary (errors counted, zero commands) and does not hang the
  match; unknown profile names error in ~1 s. The league-level
  visibility gap is deficit 5, fixed.
- Quality caveat (not a system bug): in batch a every LLM-vs-LLM
  match drew or stalled; qwen35-rusher gathered 216 brass and built
  nothing in 6000 ticks against nemotron despite a rush prompt, and
  drew twice with scripted:easy. The playtest league (below) gives
  the fuller picture: the generalists still cannot finish games,
  while the specialist can.
- The Gemma specialist: GGUF landed 19:38 (3,349,510,272 bytes,
  sha256 `82c8dd64…9640a`, exact HF LFS match), imported as
  `neon-brass-gemma`. It missed batch a because the download finished
  ten minutes after the batch started. In the playtest league it
  was the only model seat to win matches: beat qwen35-rusher
  (1W-1D, the win on returns at the cap), beat llama32-turtle
  twice (4869-tick HQ kill, 5774), lost twice to scripted:hard.
  Median decision latency across both batches (from raw traces):
  gemma 1611 ms, llama3.2:3b 761 ms, nemotron-3-nano:30b 3596 ms,
  qwen3.5:9b 5554 ms. Gemma also carries the highest command
  rejection rate (~23% in its qwen match) — the SFT emits some
  invalid v1 tool calls; the game rejects them cleanly and play
  continues.

### 3. League integrity — PASS
- Tick-cap semantics, measured: at the cap the game decides on
  returns — winner 0/1 when a side leads, winner 2 (draw) only when
  returns are level. Every cap winner's returns favour them
  (checked across all 32 matches). Forced-cap probe (max-ticks 400):
  2 draws at exactly 400 ticks.
- Independent recomputation (playtest's own script over raw
  manifests, no league.py code) vs the published dashboard table:
  **ALL-MATCH** across both batches, 32 matches, every seat's
  played/W/L/D/timeouts/errors/win-rate identical, latencies within
  rounding. The builder's original standings file for batch a had
  collapsed seats (`['scripted', 'llm']` — deficit 2 in production);
  regenerated with verification: **32/32 replays hash-verified**
  across both batches.
- Final merged standings (32 matches): scripted:hard 14-0-0;
  gemma-sft-balanced 3W-2L-1D (win rate 0.5, the only model with
  wins); llama32-turtle 0-6-8; nemotron30-balanced 0-2-6;
  qwen35-rusher 0-5-9 (2 errors); scripted:easy 0-2-6.

### 4. Drill scorecard (4 drills × 3 seeds, replay-verified)
Mean score: qwen35-rusher 41.8, llama32-turtle 23.9,
scripted:hard 21.1, nemotron30-balanced 20.3,
**gemma-sft-balanced 19.9**, scripted:normal 13.7,
scripted:easy 12.6. Per-drill detail is on the dashboard. The LLMs
dominate retreat_wounded (scripted bots do not retreat).

The falsifiable question — does the purpose-trained Gemma
out-drill the generalists? **No.** Gemma per-drill (wins, avg
score): focus_fire 0/3, 30.7; hold_the_choke 0/3, 11.7;
mining_under_raid 1/3, 31.3; retreat_wounded 0/3, 6.0. Its
retreat score (6.0) is scripted-bot level while qwen scores 91.3
there. Caveats, stated plainly: Gemma's drills ran while batch a
held the GPU (avg decision latency 1.5–8.3 s vs a 3.09 s warm
smoke), and thinking time costs ticks, so contention taxed its
scores; one seed is re-run after batch a to bound that effect.
But the retreat gap is too wide for contention alone — the SFT
was trained on full v2 matches, and these v1 microscenarios are
off-distribution for it. The bound was measured: re-running
retreat_wounded and hold_the_choke seed 1 with no batch running
cut latency 3–17× (863 ms, 613 ms) and changed the scores not at
all (6.0, 0.0). Contention is exonerated; the drill verdict
stands. Full matches are its real test — and there it leads the
models (cell 2/3). All 12 Gemma drill replays verified hash-true.

### 5. Dashboard (the iPad surface) — PASS after fix 1/4
- `http://192.168.0.78:8240/` answers 200 on the LAN address;
  `http://thor.local/neon-brass` now resolves through the portal to
  the same page (302 → 307 → 200, verified from the Thor; a second
  LAN device could not be used — the Orin's tunnel refuses
  connections, same state the builder recorded).
- Every link on the page resolves except the repo footer link, which
  404ed until the publish landed and answers now.
- Numbers on the page match the results files after fix 4 (partial
  table shows exactly the finished matches, labelled in-progress,
  with the generation time in the header).
- Rendered at iPad viewports (1024×768 and 768×1024) via Firefox
  under Xvfb on the Thor: tables readable in both orientations,
  screenshots in `~/neon-brass-playtest/ipad-*.png`.
- The "How to watch a match" instructions were tested, not trusted:
  rendered replay playback (`godot --path game -- --replay=…`) plays
  on the Thor with thinking panels and live economy (screenshot
  `~/neon-brass-playtest/replay-playback.png`). Two text defects
  fixed: the page pointed at `neon-brass/recordings/` while league
  replays live in `system/results/batches/…/replays/`, and match
  rows now link to their replay files (served through both
  addresses, verified 200).
- Loaded while batch a runs: no errors; partial state is labelled,
  unverified matches read "unchecked" rather than claiming a check
  that has not run.
- The address Casey opens on the iPad: **http://thor.local/neon-brass**
  (fallback http://192.168.0.78:8240).

### 6. Cold-user path — FAIL, then fixed and re-run
First pass, fresh clone of the published repo: `league.py drills`
died with a raw traceback (no game clone, no Godot, no setup docs);
`league.py dashboard` worked standalone. After fix 6, the README
setup was run verbatim in `~/neon-brass-playtest/cold2/`: upstream
clone, Godot 4.7 ARM64 download with `sha512sum -c` against the
official sums (OK), project import, profile copy, then a drill on
the cold tree's own Godot — `focus_fire` seed 3 reproduced the
builder's proof hash exactly (`00000000b0aea3d5`, lose/30) — and
`league.py dashboard` aggregated the committed drill results. The
documented GGUF sha256 was verified against the landed file
(`82c8dd64…9640a`). Limits of the re-test, stated plainly: Ollama
and its models are system services on this Thor, so step 4 was
already satisfied; the 3.3 GB GGUF was hash-verified in place
rather than re-downloaded. A stranger on a bare machine still
needs Ollama installed — the README now says so in order. (One
wrinkle: the first cold-setup SSH chain died with a broken pipe
mid-download; resuming from the checksum step completed cleanly —
the steps are idempotent, which the README now implicitly relies
on.)

### 7. Edge cases — PASS
- Mirror match: `profiles.py match` refuses duplicate seats with a
  clean error; a true scripted mirror (scripted:hard both seats,
  v2, via `--match` config) completed with an HQ kill at 10567
  ticks and a hash-identical replay. A model mirror
  (qwen35-rusher vs an identical copy under a second name) drew
  twice at the cap — qwen cannot beat itself either; both replays
  hash-verified.
- Depth ruleset (v2): scripted hard vs normal split 1–1 over both
  faction orders, avg 10543 ticks. With a model seat:
  scripted:normal beat gemma-sft-balanced 2–0 (one on returns at
  the 12000 cap, 5.73 vs 3.51 — competitive, not a rout); both
  replays hash-verified. The v1-only league default is a choice,
  not a limitation.
- Malformed profile: rejected with comprehensible errors (cell 2).
- Forced max-ticks: clean draws (cell 3).

### 8. ProArt leg — blocked on Casey's desk wake, script fixed
Re-checked once: Thor-hub `192.168.0.78:2206` still refuses; the box
is dark and waking it is Casey's desk act. The ready-to-run script
exists (`proart/install-proart.ps1`); its latest.json bug is deficit
7, fixed. It downloads the official Windows build, verifies SHA-256
against `latest.json`, installs profiles, and prints the spectate +
cross-box commands with key hygiene (env var only) and cost
discipline in plain words. PowerShell syntax could not be executed
here (no pwsh on the Thor); the script was reviewed line-by-line
against the live `latest.json` shape. Cross-box version risk
checked: the Thor clone is one docs/CI-only commit ahead of the
0.1.2 release the ProArt would download, and lockstep hash-checks
every 200 ticks with a desync signal, so any skew would be caught
and reported rather than played through.

### 9. Publish & hygiene — PASS after fix 8
- `SuperInstance/neon-brass-thor` is public and cloneable (fresh
  clone verified twice); contains profiles, league runner,
  dashboard, results summaries, process docs.
- Secret sweep over the tree (key-shaped patterns): clean. No venvs
  or build trees committed; `.git` is 280 KB. Traces/thinking
  sidecars are gitignored by design (reproducible from replays).
- Playtest fixes pushed: neon-brass-thor @ 0957f9a (plus this file),
  thor-portal @ eed2598.

## Still open

- iPad proof by a human on the Wi-Fi (the Orin cannot act as second
  device; its tunnel is down — a fleet item outside this lane).
  The page is verified from the Thor on the LAN address and
  rendered at both iPad viewports.
- ProArt wake (Casey), then the script's first real run; the
  cross-box headline match needs his API-key choice for the cloud
  seat. The online machinery is proven same-box (builder's lockstep
  proof match, room JX8GRQ, server live on :8799).
- League design questions the numbers raise, for Casey's call:
  v1 at 6000 ticks produces mostly draws among generalists — v2
  (Depth) at 12000 ticks or a longer cap would separate them;
  qwen35-rusher's strategy prompt never produced a barracks in its
  nemotron match, so prompt iteration (the game's define-bot skill)
  is the obvious next lever; the Gemma SFT's ~23% command
  rejection rate under v1 suggests running its league on v2, the
  ruleset it was trained for.
