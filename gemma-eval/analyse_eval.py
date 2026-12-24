#!/usr/bin/env python3
"""Seat (a) eval analysis: variant x metrics table + breakdowns.

Reads results/*-summary.json + row files. For complete runs prints the
programme table (agreement, valid, parse, clean, plan per seed + mean
and spread). With --partial, also reports in-progress runs from rows
(prefix estimates, labelled partial with n and Wilson-style CI width).
Breakdowns reuse eval_breakdown.py logic (phase/intent/faction).
"""
import argparse, json, statistics, collections, math, sys
from pathlib import Path

BASE = Path.home() / "neon-brass-thor/system/gemma-eval"
RES = BASE / "results"
items = [json.loads(l) for l in open(BASE / "eval_v2.jsonl")]
byid = {i["id"]: i for i in items}

GROUPS = {
    "baseline gemma (ollama q4_0)": ["neon-brass-gemma-s0", "neon-brass-gemma-s1", "neon-brass-gemma-s2"],
    "baseline llama3.2:3b": ["llama3.2_3b-s0", "llama3.2_3b-s1", "llama3.2_3b-s2"],
    "baseline qwen3.5:9b": ["qwen3.5_9b-s0", "qwen3.5_9b-s1", "qwen3.5_9b-s2"],
    "llama-server q4_0 base": ["ls-q4_0-base-s0", "ls-q4_0-base-s1", "ls-q4_0-base-s2"],
    "llama-server fa-off": ["ls-q4_0-faoff-s0", "ls-q4_0-faoff-s1", "ls-q4_0-faoff-s2"],
    "llama-server kv-q8_0": ["ls-q4_0-kvq8-s0", "ls-q4_0-kvq8-s1", "ls-q4_0-kvq8-s2"],
    "llama-server ctx16k": ["ls-q4_0-ctx16k-s0", "ls-q4_0-ctx16k-s1", "ls-q4_0-ctx16k-s2"],
    "ollama native nothink": ["ollama-native-nothink-s0", "ollama-native-nothink-s1", "ollama-native-nothink-s2"],
    "trim T1": ["ls-trim-t1-s0", "ls-trim-t1-s1", "ls-trim-t1-s2"],
    "trim T2": ["ls-trim-t2-s0", "ls-trim-t2-s1", "ls-trim-t2-s2"],
    "trim T3": ["ls-trim-t3-s0", "ls-trim-t3-s1", "ls-trim-t3-s2"],
    "quant f16": ["ls-f16-s0", "ls-f16-s1", "ls-f16-s2"],
    "quant q8_0": ["ls-q8_0-s0", "ls-q8_0-s1", "ls-q8_0-s2"],
    "quant q5_k_m": ["ls-q5_k_m-s0", "ls-q5_k_m-s1", "ls-q5_k_m-s2"],
    "quant q4_k_m": ["ls-q4_k_m-s0", "ls-q4_k_m-s1", "ls-q4_k_m-s2"],
    "SFT v2d (llama-server)": ["ls-v2d-s0", "ls-v2d-s1", "ls-v2d-s2"],
    "SFT v2f (llama-server)": ["ls-v2f-s0", "ls-v2f-s1", "ls-v2f-s2"],
}
METRICS = ("agreement", "valid_call_rate", "parse_rate", "clean_rate", "plan_rate")


def load_summary(prefix):
    p = RES / f"{prefix}-summary.json"
    if not p.exists():
        return None
    d = json.loads(p.read_text())
    seed = d["seeds"][0]
    return d["per_seed"][str(seed)]


def load_rows(prefix):
    p = RES / f"{prefix}.jsonl"
    if not p.exists() or p.stat().st_size == 0:
        return []
    return [json.loads(l) for l in open(p)]


def agg_rows(rows):
    n = max(len(rows), 1)
    calls = sum(r["n_calls"] for r in rows)
    return {
        "items": len(rows),
        "agreement": round(sum(r["agreement"] for r in rows) / n, 4),
        "valid_call_rate": round(sum(r["n_valid"] for r in rows) / max(calls, 1), 4),
        "clean_rate": round(sum(1 for r in rows if r["parsed"] and r["n_valid"] == r["n_calls"]) / n, 4),
        "parse_rate": round(sum(1 for r in rows if r["parsed"]) / n, 4),
        "plan_rate": round(sum(1 for r in rows if r["plan"]) / n, 4),
    }


def ci95(rows):
    if len(rows) < 2:
        return None
    vals = [r["agreement"] for r in rows]
    m = statistics.mean(vals)
    se = statistics.pstdev(vals) / math.sqrt(len(vals))
    return (round(m - 1.96 * se, 3), round(m + 1.96 * se, 3))


def breakdown(rows):
    for r in rows:
        it = byid.get(r.get("id")) or items[r["idx"]]
        r["_phase"] = it["phase"]
        r["_intent"] = it["reference_intent"][0].split(":")[0] if it["reference_intent"] else "none"
        r["_faction"] = it["faction"]
    def agg(keyfn):
        g = collections.defaultdict(list)
        for r in rows:
            g[keyfn(r)].append(r["agreement"])
        return {k: (round(statistics.mean(v), 3), len(v)) for k, v in sorted(g.items())}
    return agg(lambda r: r["_phase"]), agg(lambda r: r["_intent"]), agg(lambda r: r["_faction"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--partial", action="store_true")
    ap.add_argument("--breakdown", action="store_true")
    a = ap.parse_args()
    print("authors published (bf16/H100): agreement 0.291 valid 0.990 parse 1.000")
    for gname, prefixes in GROUPS.items():
        per_seed = []
        partial_notes = []
        all_rows = []
        for p in prefixes:
            s = load_summary(p)
            if s:
                per_seed.append(s)
                all_rows += load_rows(p)
            elif a.partial:
                rows = load_rows(p)
                if rows:
                    partial_notes.append((p, len(rows), agg_rows(rows), ci95(rows)))
                    all_rows += rows
        if per_seed:
            line = f"{gname}: seeds {len(per_seed)}/3"
            for m in METRICS:
                vals = [s[m] for s in per_seed]
                line += f" | {m} {statistics.mean(vals):.4f} (per-seed {vals}, pstdev {statistics.pstdev(vals):.4f})" if len(vals) > 1 else f" | {m} {vals[0]:.4f}"
            print(line)
        for p, n, ag, ci in partial_notes:
            print(f"{gname} PARTIAL {p}: n={n}/300 agreement {ag['agreement']} CI95 {ci} valid {ag['valid_call_rate']} parse {ag['parse_rate']} clean {ag['clean_rate']} plan {ag['plan_rate']}")
        if a.breakdown and all_rows:
            ph, intent, fac = breakdown(all_rows)
            print(f"  breakdown n={len(all_rows)} phase {ph}")
            print(f"  intent {intent}")
            print(f"  faction {fac}")


if __name__ == "__main__":
    main()
