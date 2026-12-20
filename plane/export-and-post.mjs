#!/usr/bin/env node
// export-and-post.mjs — Neon Brass -> Thor Plane sync driver.
//
// One idempotent sync: flush the poster spool, export verified matches
// from the league store, post everything not yet in the posted-state
// file, and record successes. Safe to run on a timer; safe to interrupt
// (ingest is idempotent on match_id + hashes, the spool retries).
//
//   node export-and-post.mjs --system-dir ~/neon-brass-thor/system \
//       --out ~/neon-brass-thor/system/results/plane-outbox \
//       [--state <posted.json>] [--dry-run]
//
// Exit codes: 0 all posted · 2 some pending (spool / tenant not live) ·
// 1 hard fail. A 501 tenant_not_onboarded response is treated as pending
// (exit 2), never as a hard failure: the sync simply waits for the
// plane-side tenant flip.
//
// State file (default <out>/posted.json):
//   { "<match_id>": { replay_sha256, result_sha256, posted_at } }

import { readFile, writeFile } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { runExport } from './nb-exporter.mjs';
import { flushSpool, loadConfig, postFiles } from './post-result.mjs';

function parseArgs(argv) {
  const out = { dryRun: false };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--dry-run') out.dryRun = true;
    else if (a.startsWith('--')) out[a.slice(2).replace(/-([a-z])/g, (_, c) => c.toUpperCase())] = argv[++i];
  }
  return out;
}

export async function syncOnce({ systemDir, outDir, statePath, dryRun = false, log = console.log, seasonRegistry = undefined }) {
  const cfg = await loadConfig();
  const state = existsSync(statePath) ? JSON.parse(await readFile(statePath, 'utf8')) : {};

  // Missing secret = plane-side provisioning incomplete: pending, not hard.
  if (!dryRun && !cfg.secret) {
    log(`ingest secret not yet provisioned (${cfg.secretFile}); sync pending`);
    return { exit: 2, reason: 'ingest secret not yet provisioned' };
  }

  let spoolPending = 0;
  if (!dryRun) {
    const f = await flushSpool(cfg);
    spoolPending = f.remaining;
    if (f.flushed || f.remaining || f.hard) {
      log(`spool: ${f.flushed} flushed, ${f.remaining} remaining, ${f.hard} hard`);
    }
    if (f.hard) return { exit: 1, reason: 'spool hard failures' };
  }

  const { report, manifest } = await runExport({
    systemDir,
    outDir,
    statePath,
    onlyUnposted: false,
    ...(seasonRegistry ? { seasonRegistry } : {}),
    reportPath: join(outDir, 'export-report.json'),
  });
  log(
    `export: ${report.exported} verified matches (${report.written} new/changed, ${report.unchanged} unchanged), ` +
      `${report.skipped_unverified} unverified skipped, ${report.errors.length} errors`,
  );
  if (report.errors.length) {
    for (const e of report.errors) log(`  export error ${e.match_id}: ${e.error}`);
    return { exit: 2, reason: 'export errors (see export-report.json)', report };
  }

  const todo = manifest.filter((m) => !m.already_posted);
  log(`posting ${todo.length} matches${dryRun ? ' (dry run)' : ''}`);
  let posted = 0;
  let pending = spoolPending;
  let hard = 0;
  let tenantPending = false;
  for (const m of todo) {
    const outcome = await postFiles(cfg, m.result_file, m.replay_file, { dryRun });
    if (outcome.kind === 'ok') {
      posted += 1;
      if (!dryRun) {
        state[m.match_id] = {
          replay_sha256: outcome.replaySha,
          result_sha256: m.result_sha256,
          posted_at: new Date().toISOString(),
        };
        await writeFile(statePath, JSON.stringify(state, null, 2) + '\n');
      }
    } else if (outcome.kind === 'transient') {
      pending += 1;
      log(`  pending ${m.match_id}: ${outcome.detail}`);
    } else if (outcome.status === 501) {
      tenantPending = true;
      pending += 1;
      log(`  tenant not onboarded yet (501); ${m.match_id} waits for the plane-side flip`);
      break;
    } else {
      hard += 1;
      log(`  HARD ${m.match_id} at ${outcome.stage}: ${outcome.detail}`);
    }
  }
  log(`posted ${posted}, pending ${pending}, hard ${hard}`);
  if (hard) return { exit: 1, reason: 'hard post failures', report };
  if (pending || tenantPending) return { exit: 2, reason: tenantPending ? 'tenant not live yet' : 'posts pending in spool', report };
  return { exit: 0, reason: 'all posted', report };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const args = parseArgs(process.argv.slice(2));
  if (!args.systemDir || !args.out) {
    console.error('usage: export-and-post.mjs --system-dir <dir> --out <outbox> [--state <posted.json>] [--dry-run]');
    process.exit(1);
  }
  syncOnce({
    systemDir: args.systemDir,
    outDir: args.out,
    statePath: args.state ?? join(args.out, 'posted.json'),
    dryRun: args.dryRun,
    seasonRegistry: args.seasonMap ? JSON.parse(await readFile(args.seasonMap, 'utf8')) : undefined,
  })
    .then(({ exit, reason }) => {
      console.log(`sync done: ${reason} (exit ${exit})`);
      process.exit(exit);
    })
    .catch((e) => {
      console.error(`sync hard fail: ${e.message}`);
      process.exit(1);
    });
}
