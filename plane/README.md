# Neon Brass -> Thor Plane (slice 1b tooling)

The seam between the Neon Brass league store on the Thor
(`~/neon-brass-thor/system/results/`) and the shared Thor Plane
(Cloudflare Worker `thor-plane`, tenant `neon-brass`). Contract:
`docs/PLANE-CONTRACT.md` in SI-Thor/thor-arena. Process record:
`docs/SLICE-1B.md` in this repo.

| file | what |
|---|---|
| `nb-exporter.mjs` | league store -> CONTRACT result JSONs + manifest + report |
| `post-result.mjs` | poster: replay-then-match POSTs, retry, spool (per-tenant secret) |
| `export-and-post.mjs` | sync driver: flush spool, export, post unposted, record state |
| `trait-sync.mjs` | PM-AR trait pre-flight validator: traits ride match ingest into `neon_pmar_traits` (no separate endpoint — docs/SLICE1B.md in thor-arena); no-op safe |
| `test-plane.mjs` | stub-Worker E2E proof (27 checks) |
| `systemd/` | user units: export timer 10m, spool flush 5m, trait sync 15m |

Node >= 20, zero dependencies. Exit codes everywhere: 0 done ·
2 pending (spool / tenant not live) · 1 hard fail.

## Mapping (Neon Brass -> CONTRACT)

| CONTRACT field | source |
|---|---|
| `match_id` | `<batch_id>__<nb match_id>` (NB ids repeat across batches) |
| `season_id` | batch registry in `nb-exporter.mjs` (ruleset-era seasons `neon-v1`, `neon-v2`) |
| `played_at` | replay file mtime (NB traces carry no wall clock) |
| `map_family` | `replay.map_name` (scenario/map name) |
| `seed` | `replay.config.seed` |
| `sim_version` | `neon-brass v0.1.2-1-gec6539a (Godot 4.7)` (`--sim-version` overrides) |
| `ruleset_version` | `replay.config.ruleset` |
| `winner_bot_id` | `replay.winner` 0/1 -> `neon:<profile>`; 2 -> `null` (draw) |
| `final_state_hash` | `replay.final_hash_hex` |
| `replay_sha256` | SHA-256 over the published `.replay.json` bytes (poster recomputes) |
| `participants[].version` | `sha256(profiles/<profile>.md)[:12]`; scripted seats carry the sim tag |
| `participants[].score` | trace `match_end.returns[i]` |
| `participants[].rating_*` | Glicko-2 computed by the exporter (Thor is the rating authority; seed 1200/350/0.06, tau 0.5, Arena rounding) |

Only `verified === true` matches export (the league counts a result only
after its replay re-ran to the same final hash). The exporter
cross-checks its W-D-L against each batch's standings table and refuses
to stay silent on mismatch.

## Replay bytes

The published replay is the game's own `.replay.json` (config + actions
+ hashes, ~28 KB): Godot's `--verify-replay` re-simulates it to
`final_hash_hex` under any filename, including the contract's `.jsonl`
name (proven). The multi-MB decision traces stay on the Thor for slice
1b; R2's `neon-brass/traces/` prefix is reserved for a later trace route.

## Secret

Per-tenant ruling (slice 1b): the Neon Brass ingest secret lives at
`~/.config/thor-plane/neon-brass-ingest-secret` (600, written
plane-side). The poster reads it from there; it is never committed,
logged, or spooled. The Arena secret does not authorize Neon Brass
posts (proven in `test-plane.mjs` against the stub; re-proven live in
the playtest).

## Install (Thor)

```sh
cp plane/systemd/neon-brass-plane-*.{service,timer} ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now neon-brass-plane-export.timer \
  neon-brass-plane-flush.timer neon-brass-plane-traits.timer
```

Until the tenant flips live, syncs exit 2 (pending) and post nothing —
by design, not by failure.
