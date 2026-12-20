#!/usr/bin/env node
// trait-sync.mjs — PM-AR trait state validator for the Thor Plane.
//
// Plane-side slice 1b (docs/SLICE1B.md in thor-arena) ruled: D1
// neon_pmar_traits is authoritative cross-device, and trait state rides
// MATCH INGEST as participant fields (trait_hypotheses / mixture_weights)
// — there is no separate traits endpoint yet. So the sync path is the
// exporter: nb-exporter.mjs attaches each PM-AR bot's current trait
// payload to its participants and stamps version = the PM-AR ref
// (pmar-ledger-<ledger_version>). This tool is the pre-flight for that
// path: it validates the PM-AR programme's state files and prints the
// exact payloads the next export will carry, so a malformed state file
// fails here (loudly, on a timer) instead of silently riding a match.
//
//   node trait-sync.mjs --system-dir ~/neon-brass-thor/system [--dry-run]
//
// Exit codes: 0 valid payloads ready (or dry run) · 2 no PM-AR state yet
// (no-op safe; activates when the PM-AR programme writes state) ·
// 1 invalid state (hard: fix the state file, not this tool).
//
// If the plane later adds a bulk traits endpoint, it plugs in here: the
// payload shape below is already the contract shape.

import { existsSync } from 'node:fs';
import { join } from 'node:path';
import { homedir } from 'node:os';
import { fileURLToPath } from 'node:url';
import { loadPmarTraits, SEASON_REGISTRY } from './nb-exporter.mjs';

export async function collectPayloads(systemDir) {
  const warnings = [];
  const traits = await loadPmarTraits(systemDir, warnings);
  const payloads = [...traits.entries()].map(([bot_id, t]) => ({
    bot_id,
    version: t.version,
    trait_hypotheses: t.trait_hypotheses,
    mixture_weights: t.mixture_weights,
    updated_at: t.updated_at,
    batch_id: t.batch_id,
  }));
  return { payloads, warnings };
}

function validatePayload(p) {
  const problems = [];
  if (!/^neon:[a-z0-9-]+$/.test(p.bot_id)) problems.push(`bot_id not neon:<slug>: ${p.bot_id}`);
  if (!/^pmar-ledger-\d+$/.test(p.version)) problems.push(`version not a PM-AR ref: ${p.version}`);
  for (const k of ['trait_hypotheses', 'mixture_weights']) {
    if (!p[k] || typeof p[k] !== 'object' || Array.isArray(p[k])) problems.push(`${k} is not a plain object`);
  }
  const w = Object.values(p.mixture_weights ?? {});
  if (w.length && w.some((v) => typeof v !== 'number' || v < 0 || v > 1)) {
    problems.push('mixture_weights contains a non-probability value');
  }
  if (w.length) {
    const sum = w.reduce((a, b) => a + b, 0);
    if (Math.abs(sum - 1) > 0.05) problems.push(`mixture_weights sum ${sum.toFixed(3)} != ~1`);
  }
  return problems;
}

export async function syncTraits({ systemDir, dryRun = false, log = console.log }) {
  const { payloads, warnings } = await collectPayloads(systemDir);
  for (const w of warnings) log(`trait-sync warning: ${w}`);
  if (!payloads.length) {
    log('trait-sync: no PM-AR state files yet; nothing to carry (no-op safe)');
    return { exit: 2, payloads: 0 };
  }
  let hard = 0;
  for (const p of payloads) {
    const problems = validatePayload(p);
    const registered = SEASON_REGISTRY[p.batch_id];
    const standingsLanded = existsSync(join(systemDir, 'results', `${p.batch_id}-standings.json`));
    const carriage = registered
      ? standingsLanded
        ? `rides match ingest from batch ${p.batch_id} (season ${registered})`
        : `batch ${p.batch_id} registered (${registered}); rides ingest when its standings land`
      : `batch ${p.batch_id} NOT registered in the exporter; traits will not ride until it is`;
    if (problems.length) {
      hard += 1;
      log(`trait-sync INVALID ${p.bot_id}: ${problems.join('; ')}`);
    } else {
      log(`trait-sync ok ${p.bot_id} ${p.version} updated ${p.updated_at ?? 'unknown'} — ${carriage}`);
    }
    if (dryRun) log(JSON.stringify(p, null, 2));
  }
  log(`trait-sync: ${payloads.length} payload(s), ${hard} invalid`);
  return { exit: hard ? 1 : 0, payloads: payloads.length };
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
