#!/usr/bin/env node
// trait-sync.mjs — PM-AR trait state -> Thor Plane (neon_pmar_traits).
//
// D1 is the cross-device source of truth for PM-AR bot state
// (neon_pmar_traits: bot_id, version, trait_hypotheses_json,
// mixture_weights_json, updated_at). The Thor's PM-AR programme writes
// its local store (pmar_state.json per adaptive subject); this sync
// carries deltas to the plane. Conflicts resolve by version +
// updated_at, never by silent overwrite (CLOUDFLARE.md §4).
//
//   node trait-sync.mjs --system-dir ~/neon-brass-thor/system [--dry-run]
//
// Sources scanned:
//   results/batches/pmar-*/pmar_state.json   (per-subject PM-AR state)
//   dashboard/pmar.json                      (dashboard projection, if richer)
//
// Payload per bot:
//   { bot_id: "neon:<user_id>", version: "<ledger_version>",
//     trait_hypotheses: {...}, mixture_weights: {...},
//     opponent_posterior: {...}, updated_at: "<iso>" }
// POSTed to /api/neon-brass/ingest/traits with the per-tenant secret.
// If the route is not live yet (404/501 — plane-side slice 1b adds it),
// payloads spool locally and the sync exits 2; nothing is lost and the
// next timer run retries. --dry-run prints payloads and posts nothing.
//
// Exit codes: 0 synced · 2 pending (route not live / transient) · 1 hard.

import { mkdir, readFile, readdir, writeFile } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { loadConfig } from './post-result.mjs';

async function findStateFiles(systemDir) {
  const out = [];
  const batchesDir = join(systemDir, 'results', 'batches');
  if (existsSync(batchesDir)) {
    for (const name of await readdir(batchesDir)) {
      if (!name.startsWith('pmar-')) continue;
      const p = join(batchesDir, name, 'pmar_state.json');
      if (existsSync(p)) out.push(p);
    }
  }
  const dash = join(systemDir, 'dashboard', 'pmar.json');
  if (existsSync(dash)) out.push(dash);
  return out;
}

export function traitPayloadFromState(state, sourcePath) {
  const userId = state.user_id ?? state.subject ?? 'unknown';
  return {
    bot_id: `neon:${userId}`,
    version: String(state.ledger_version ?? state.step ?? '0'),
    trait_hypotheses: state.traits ?? {},
    mixture_weights: state.weights ?? {},
    opponent_posterior: state.opponent_posterior ?? {},
    budget: state.budget ?? null,
    degraded: state.degraded ?? false,
    updated_at: state.updated ?? new Date().toISOString(),
    source: sourcePath,
  };
}

export async function collectPayloads(systemDir) {
  const payloads = [];
  const seen = new Map();
  for (const path of await findStateFiles(systemDir)) {
    let state;
    try {
      state = JSON.parse(await readFile(path, 'utf8'));
    } catch {
      continue;
    }
    // dashboard/pmar.json may wrap multiple subjects; pmar_state.json is one.
    const states = Array.isArray(state) ? state : state.subjects ?? [state];
    for (const s of states) {
      if (!s || typeof s !== 'object' || !(s.user_id ?? s.subject)) continue;
      const payload = traitPayloadFromState(s, path);
      const prev = seen.get(payload.bot_id);
      if (!prev || payload.updated_at > prev.updated_at) seen.set(payload.bot_id, payload);
    }
  }
  return [...seen.values()];
}

export async function syncTraits({ systemDir, dryRun = false, log = console.log }) {
  const cfg = await loadConfig();
  const payloads = await collectPayloads(systemDir);
  if (!payloads.length) {
    log('trait-sync: no PM-AR state files found; nothing to sync (no-op safe)');
    return { exit: 0, payloads: 0 };
  }
  if (dryRun) {
    for (const p of payloads) log(JSON.stringify(p, null, 2));
    log(`trait-sync dry run: ${payloads.length} payload(s), nothing posted`);
    return { exit: 0, payloads: payloads.length };
  }
  if (!cfg.secret) {
    log(`trait-sync: ingest secret not available (${cfg.secretFile}); pending`);
    return { exit: 2, payloads: payloads.length };
  }
  let pending = 0;
  let hard = 0;
  const spoolDir = join(homedir(), '.local', 'state', 'neon-brass-plane', 'trait-spool');
  for (const p of payloads) {
    let status = 0;
    let detail = '';
    try {
      const res = await fetch(`${cfg.baseUrl}/api/neon-brass/ingest/traits`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${cfg.secret}`, 'content-type': 'application/json' },
        body: JSON.stringify(p),
      });
      status = res.status;
      detail = (await res.text().catch(() => '')).slice(0, 200);
    } catch (e) {
      detail = `network error: ${e.message}`;
    }
    if (status >= 200 && status < 300) {
      log(`trait-sync: posted ${p.bot_id} v${p.version}`);
    } else if (status === 404 || status === 501 || status === 0 || status >= 500) {
      pending += 1;
      await mkdir(spoolDir, { recursive: true });
      await writeFile(join(spoolDir, `${p.bot_id.replace(/:/g, '-')}.json`), JSON.stringify(p, null, 2) + '\n');
      log(`trait-sync: ${p.bot_id} pending (HTTP ${status || 'network'} ${detail}); spooled`);
    } else {
      hard += 1;
      log(`trait-sync: HARD ${p.bot_id} HTTP ${status}: ${detail}`);
    }
  }
  return { exit: hard ? 1 : pending ? 2 : 0, payloads: payloads.length };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const argv = process.argv.slice(2);
  const dryRun = argv.includes('--dry-run');
  const idx = argv.indexOf('--system-dir');
  const systemDir = idx >= 0 ? argv[idx + 1] : join(homedir(), 'neon-brass-thor', 'system');
  syncTraits({ systemDir, dryRun })
    .then(({ exit }) => process.exit(exit))
    .catch((e) => {
      console.error(`trait-sync hard fail: ${e.message}`);
      process.exit(1);
    });
}
