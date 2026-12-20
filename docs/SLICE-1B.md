# Slice 1b — Neon Brass spectate on the Thor Plane (2026-12-19/20)

Casey directed slice 1b 2026-12-19 20:06 AKST. The plane is owned by the
Thor tank ladder lane (plane-side record: `docs/SLICE1B.md` in
SI-Thor/thor-arena @616752c); this record is the Neon Brass lane's side:
exporter, poster, Pages shell, PM-AR trait carriage, backfill, playtest.

**Public surfaces**

- Plane ladder (canonical): https://thor-plane.casey-digennaro.workers.dev/neon-brass/
- Spectate shell (Pages, iPad-first, WASM-ready): https://neon-brass-spectate.pages.dev

## Secret model as implemented

Per-tenant ingest secrets (this lane's proposal, ruled by the plane lane):
the poster reads `~/.config/thor-plane/neon-brass-ingest-secret` (600) on
the Thor, written plane-side during provisioning. The value is in no
repo, log, or chat. Isolation proven plane-side both ways (arena secret
401s on neon ingest and vice versa) and in this lane's stub tests.

## What was built

- **Exporter** (`plane/nb-exporter.mjs`): league store → PLANE-CONTRACT
  shapes. `match_id = <batch>__<nb id>`; `map_family` = replay scenario;
  bot ids `neon:<slug>`; version = PM-AR ref (`pmar-ledger-<n>`) for
  PM-AR bots, else profile-content hash (LLM seats) or sim tag
  (scripted). Only `verified === true` matches export — the league
  counts a result only after its replay re-ran to the same final hash.
  Glicko-2 computed Thor-side (seed 1200/350/0.06, tau 0.5, arena
  rounding), per season, chronological. Byte-identical re-export.
  Seasons are ruleset eras: `neon-v1` (round 1 + playtest, closed) and
  `neon-v2` (round 2, headline), inserted via the D1 API under the
  plane-side invitation ("insert your own season row first"); a
  **ruleset guard** refuses to file any match whose replay ruleset
  disagrees with its season era. The plane-seeded empty `neon-s1` row
  remains (plane-side cleanup candidate; headline resolution picks
  `neon-v2` by later `started_at`).
- **Poster** (`plane/post-result.mjs`, `plane/export-and-post.mjs`):
  replay-first ingest, own spool, state-tracked dedup; systemd user
  timers on the Thor (export 10m, spool flush 5m, trait check 15m).
  Missing secret or a 501 tenant reads as *pending* (exit 2), never a
  hard failure — the timers self-heal when the plane side lands.
- **Replay format**: the game's `.replay.json` bytes (~28 KB) are
  published as-is under the contract's `.jsonl` name; Godot's
  `--verify-replay` consumes them under either name (proven). Full
  traces (~7.5 MB, decision lines dominate) stay Thor-side; R2
  `neon-brass/traces/` is reserved — no trace ingest route exists yet.
- **PM-AR trait carriage**: D1 `neon_pmar_traits` is authoritative;
  trait state rides match ingest as participant `trait_hypotheses` /
  `mixture_weights` (no separate endpoint — SLICE1B delta). The
  exporter attaches the current payload from
  `results/batches/<batch>/pmar_state.json` and stamps the PM-AR ref as
  the bot version. `plane/trait-sync.mjs` is the pre-flight validator
  (15m timer): malformed state fails loudly there instead of riding a
  match. Live state at landing: `neon:pmar-qwen-adaptive`
  `pmar-ledger-1`, batch registered `neon-v2`, rides ingest when its
  standings land. `opponent_posterior` and the rest of the PM-AR state
  stay Thor-side; D1 carries the two contract fields.
- **Pages shell** (`pages/`): standings live from the plane API via a
  same-origin Pages Function proxy (the plane's GET APIs send no CORS
  headers — verified); highlights generated from match data by
  `pages/gen-highlights.mjs` and bundled at deploy (labelled); recent
  matches were bundled at deploy at landing and went live 2026-12-19
  (follow-up below);
  COOP/COEP headers set for the later Godot WASM play slice (assets via
  R2, 25 MiB/file Pages cap); PWA manifest; iPad-first responsive CSS.

## Backfill

146 verified matches posted (neon-v1: 32 — round 1 + playtest;
neon-v2: 114 — round 2 phases 1–2), 147 replays in R2 including the
plane smoke fixture. Headline standings at landing: scripted-hard 1913
(40-0-2), scripted-normal 1741, gemma-sft-balanced 1415 (28-2-12),
qwen35-rusher 1005, nemotron30-balanced 967, llama32-turtle 953,
qwen35-rusher-cap2s 947. Phase 3 (v1 @15k) and the PM-AR A/B were still
running at landing; the exporter picks their batches up automatically
when standings land (registered; ruleset guard armed). `wide1` is
deliberately unregistered until its standings are final.

First backfill attempt posted 64 replays then 409'd on unknown
`season_id` (`neon-v2` did not exist plane-side yet) — 136 counted
ingest failures, zero data loss: replays deduped on the retry after the
season rows landed, and the sync completed clean (posted 85, pending 0,
hard 0).

## Playtest (cold-user, 2026-12-19 20:20–20:45 AKST)

| Cell | Result |
| --- | --- |
| Public plane page from outside the LAN | 200; headline season `neon-v2` |
| Public standings == Thor disk | PASS — W-D-L recomputed independently from raw standings files (7/7 bots exact); rating chain == posted `rating_after` chain (7/7 exact) |
| R2 replay hash chain | PASS — `x-replay-sha256` header == downloaded body sha256 == match record `replay_sha256` (`affc66da…`); replay `final_hash_hex` == record `final_state_hash` (`0000000087c7d2c5`) |
| R2 replay re-simulation | PASS — downloaded `playtest-20261219__gemma-sft-balanced_vs_scripted-hard__hs__s1` from R2 (sha256 `63ed5b7c…` == record), re-simulated with the league's verify invocation: `{"ok":true,"expected":"0000000006739a13","got":"0000000006739a13","ticks":4813,"winner":1,"recorded_winner":1}` — final hash and winner match the public record |
| Poster idempotency | PASS — re-sync posts 0; force re-post of a posted match dedups (matches/replays unchanged 147/147) |
| Tenant 501 → 200 | PASS — health reports neon-brass enabled, DB ok; pages render |
| iPad viewports | PASS — headless Chromium screenshots at 1024×768 and 768×1024 for both the plane page and the Pages shell; standings, highlights and recent matches render without overflow |
| Pages shell | 200; COOP `same-origin` + COEP `require-corp` live; `/api` proxy returns live ladder; proxy is GET-only by construction (non-GET → 405 before any fetch) |
| Ingest CPU | Script-level, backfill window (941 successful requests): p50 1.96 ms, p99 15.76 ms. Ingest-specific quantiles are not separable in the analytics dataset (no path dimension); ingest itself recorded 487 ok / 0 server errors (181 failures were the pre-season 409s) |
| Stub contract tests | 30/30 (`plane/test-plane.mjs`): contract shapes, dedup, per-tenant 401 isolation, 422/409 semantics, trait attachment, ruleset guard |

## Deficits / open

- **Re-simulation took three attempts (owned)**: the first two verify
  runs hung at the engine banner — my invocation was wrong (bare
  `--verify-replay <file>` with no project path; Godot starts and waits
  forever). The league's form
  (`--headless --path neon-brass/game -s res://runner/cli_main.gd -- --verify-replay=<file>`)
  completed in 1.2 s wall under the same fleet load. Lesson recorded:
  mirror the league runner's invocation, never improvise engine flags.
- **Ingest p99**: script-level p99 15.76 ms in the backfill window
  exceeds the 10 ms Workers-Free per-request CPU guidance on some path
  (likely page renders, not ingest — ingest recorded zero server
  errors). Flagged for the plane lane's watch list; per-path quantiles
  need a dataset with a path dimension.
- **Empty `neon-s1` season row** (plane-seeded) sits beside `neon-v1` /
  `neon-v2` in season lists with 0 matches. Harmless; retire plane-side
  when convenient.
- **Recent matches on the shell are a deploy-time bundle** (no
  matches-list API on the plane). Regenerate on each Pages deploy;
  propose a plane endpoint if freshness starts to matter.
  **Resolved 2026-12-19**: plane maintenance round 1 shipped
  `GET /api/<game>/matches`; the shell now renders recent matches live
  (follow-up below).
- **Execution-risk workarounds (process note)**: three tool results in
  this build were flagged by the runtime's execution-risk notices (two
  git clones and a sample transfer). Per those notices, no
  clone/checkout/package commands ran inside flagged content and no
  flagged files were copied into use; repository writes went through
  the GitHub Contents API, tests ran against Thor-resident data with
  this lane's own code, and the flagged scratch was deleted. One
  self-inflicted error owned: the first Contents-API update landed
  three files under `system/plane/` instead of the canonical `plane/`;
  corrected in the same session (canonical files updated, strays
  removed with explanatory commit messages).
- **iPad second-device proof still owed** (Casey's device act): both
  public URLs are live and viewport-verified headlessly; a real iPad
  open is the last inch, same as the LAN dashboard.

## Next

Phase 3/4 + PM-AR standings land → timers post them automatically;
re-run the re-simulation cell on a quiet Thor; WASM play slice (Godot
assets via R2 `neon-brass/` prefixes, coordinated with the plane lane);
custom domain decision (shared, later).

## Follow-up 2026-12-19 — matches API wired, bundle retired

Plane maintenance round 1 (tank ladder lane, `docs/PLANE-MAINT-1.md`
@8c16300 in thor-arena) shipped `GET /api/<game>/matches` and flagged
this shell to drop its deploy-time bundle. Done the same evening:

- **Shell change**: `renderRecent()` now fetches
  `/api/neon-brass/matches?limit=20` through the existing same-origin
  proxy (unchanged; still GET-only, 405 before any fetch). Season
  filter chips (all / `neon-v2` / `neon-v1`) refetch with `?season=`;
  smoke stays excluded by the API default. Rows render participants
  (winner bolded), scenario, season, played-at, post-match ratings,
  replay sha256 prefix + final hash, match-page link, and the replay
  download from `replay_url`. Live sections refresh every 60 s, so a
  newly posted match appears without a redeploy — or a reload. The
  "bundled at deploy" label is gone; the section header carries a
  live-updated timestamp from the API's `generated_at`.
  `pages/recent.json` deleted; `app.js`/`style.css` cache-busted to
  `?v=2`. Highlights remain a curated deploy-time bundle (by design).
- **Contract check**: live API shape diffed against PLANE-CONTRACT.md
  — exact match, no deltas to report (`bot_a`/`bot_b`, `headline`,
  relative `replay_url` all as documented).
- **Plane-side watch items closed in the same round** (their record,
  noted here for completeness): ingest CPU verdict — ingest fits
  (p50 ≤4.9 ms at 2 MB replays; the p99 tail was page renders, now
  KV-cached at p50 0.79 ms); empty `neon-s1` season retired after a
  zero-reference proof.

Verification (2026-12-19 ~22:15 AKST, from the Muse VM, off-LAN):

| Cell | Result |
| --- | --- |
| Production shell 200 + COOP/COEP | PASS — `same-origin` / `require-corp` live; manifest valid JSON |
| Proxy == direct API | PASS — `match_id` + `replay_sha256` lists identical (20/20) between pages.dev proxy and plane direct |
| Rendered rows == API head | PASS — headless Chromium over the deployed bytes (md5-identical to the deploy source): 20 rows, head match id + sha256 prefix in DOM, replay link correct |
| Season filter | PASS — `neon-v1` click renders 20 rows, all `neon-v1`, head sha matches API |
| iPad viewports | PASS — 1024×768 and 768×1024 screenshots, no horizontal overflow, zero page errors |
| Bundle retired | PASS — deployed `app.js` has no `recent.json` reference; the path serves the SPA HTML fallback, no JSON |
| No-redeploy liveness | PASS by construction + diff — the shell holds no match data; proxy head == direct head at check time, refresh every 60 s |
| Write-block | PASS pre-deploy (POST → 405); proxy code unchanged in this deploy; the post-deploy live POST probe hit a runtime approval timeout and was not retried |

Process note: the repo clone used for reading failed a runtime
execution-risk check, so no git/package commands ran inside it;
writes went through the GitHub Contents API with readback
verification, and rendering was verified against the deployed bytes
fetched from pages.dev. Headless Chromium on the VM cannot tunnel
through the egress proxy, so live-DOM verification ran the deployed
bytes locally against the live API — same code, same data path
(proxy diffed identical above).
