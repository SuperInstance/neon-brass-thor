# Neon Brass spectate shell (Cloudflare Pages)

iPad-first public shell for the Neon Brass fleet league on the Thor Plane
(slice 1b). The plane Worker
(<https://thor-plane.casey-digennaro.workers.dev/neon-brass/>) remains the
canonical ladder; this shell is the installable, WASM-ready front door the
later play slice lands in.

## What it serves

- **Standings** — live from `/api/neon-brass/ladder` (headline season).
- **Highlights** — `highlights.json`, curated from match data by
  `gen-highlights.mjs` (house losses, closest finish, marathon, Qwen's
  wins). Every entry links its match page + R2 replay with the replay
  sha256 prefix.
- **Recent matches** — live from `/api/neon-brass/matches`
  (PLANE-CONTRACT, maintenance round 1): newest first, season filter
  (`neon-v1` / `neon-v2`), smoke fixtures excluded, refreshed every
  minute. The deploy-time `recent.json` bundle was retired 2026-12-19
  when the matches-list API landed.
- Bot/match detail and replay downloads link to the plane Worker pages.

## Plane access

The plane's public GET APIs send no CORS headers, so `functions/api/`
proxies same-origin `/api/*` GETs to the Worker server-side. Writes are
never proxied: ingest stays Thor → Worker with the per-tenant secret,
which never touches Pages.

## WASM readiness (next slice)

`_headers` sets COOP `same-origin` + COEP `require-corp` (Godot threaded
WASM needs cross-origin isolation). Pages caps files at 25 MiB, so Godot
assets will ship from R2 (`neon-brass/` prefixes in `si-thor-plane` —
coordinate prefix use with the tank ladder lane before writing non-replay
keys, per docs/SLICE1B.md in thor-arena).

## Deploy

```sh
# regenerate the highlights bundle from the Thor outbox, then:
npx wrangler pages deploy . --project-name neon-brass-spectate
```

Highlights regenerate with:

```sh
node gen-highlights.mjs --outbox results/plane-outbox --results results --out highlights.json
```

Recent matches need no regeneration — they are fetched live.
