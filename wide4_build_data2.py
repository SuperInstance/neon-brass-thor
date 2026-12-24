#!/usr/bin/env python3
"""Wave 4 iteration-2 data: rejection-filtered SELF traces from the tuned
seat (wide4-iter1 batch, same clean/corrected filter as iteration 1)
mixed with donor replay oversampled for the classes iteration 1 failed
to transfer (military production: train non-worker, build factory/
barracks; iteration 1 built barracks but trained 0 military units,
infantry attempts 12/12 pop_cap, gather spam 3,448 calls).
Self gather-only rows downweighted 1/3. Cap 60 self rows/match."""
import json, collections, glob, random
from pathlib import Path

SYS = Path.home() / "neon-brass-thor/system"
OUT = SYS / "wide4"
gemma3_sys = (OUT / "gemma3_system_prompt.txt").read_text()

def mentions(plan, cmd):
    words = [str(cmd.get(k, "")) for k in ("building", "unit", "tool")]
    return any(w and w.lower() in plan.lower() for w in words)

rows, stats = [], collections.Counter()
rng = random.Random(7)

for f in sorted(glob.glob(str(SYS / "results/batches/wide4-iter1/*.jsonl"))):
    if "scripted-hard_vs_scripted" in f:
        continue
    picked = []
    for line in open(f):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("type") != "decision" or r.get("controller") != "llm":
            continue
        pm = r.get("prompt_meta") or {}
        if not pm.get("user_prompt"):
            continue
        cmds, res = r["commands"], r["results"]
        ok = [c for c, rr in zip(cmds, res) if rr.get("ok")]
        bad = [c for c, rr in zip(cmds, res) if not rr.get("ok")]
        if not [c for c in ok if c.get("tool") not in ("wait",)]:
            continue
        plan = (r.get("thinking") or "").strip()
        if not plan:
            continue
        if all(c.get("tool") == "gather" for c in ok) and rng.random() > 1/3:
            stats["self_gather_only_dropped"] += 1
            continue
        if not bad:
            kind, tgt = "clean", plan
        else:
            kind = "corrected"
            tgt = plan if not any(mentions(plan, c) for c in bad) else \
                "PLAN: Carry out the orders that can be done now and keep production moving."
            for rr in res:
                if not rr.get("ok"):
                    stats[f"self_reject_{rr.get('error','?')}"] += 1
        if not tgt.startswith("PLAN:"):
            tgt = "PLAN: " + tgt.lstrip()
        picked.append(dict(kind=kind, source="self-iter1", match=r["match_id"],
                           tick=r["tick"], system=gemma3_sys,
                           user=pm["user_prompt"], plan=tgt, calls=ok))
    if len(picked) > 60:
        step = len(picked) / 60
        picked = [picked[int(i * step)] for i in range(60)]
    rows.extend(picked)
    stats["rows_self"] += len(picked)

donor = [json.loads(l) for l in open(OUT / "sft-rows-iter1.jsonl")]
def military(r):
    return any((c["tool"] == "train" and c.get("unit") != "worker") or
               (c["tool"] == "build" and (c.get("building") or c.get("type")) in
                ("factory", "barracks", "lab")) or
               c["tool"] in ("attack_move", "use_ability", "research")
               for c in r["calls"])
mil = [r for r in donor if military(r)]
rest = [r for r in donor if not military(r)]
rng.shuffle(rest)
replay = mil + rest[:600]
for r in replay:
    r = dict(r); r["source"] = "replay-" + r["source"]
    rows.append(r)
stats["rows_replay_military"] = len(mil)
stats["rows_replay_other"] = min(600, len(rest))
rng.shuffle(rows)
stats["rows_total"] = len(rows)
stats["rows_clean"] = sum(1 for r in rows if r["kind"] == "clean")
stats["rows_corrected"] = sum(1 for r in rows if r["kind"] == "corrected")
tools = collections.Counter(c["tool"] for r in rows for c in r["calls"])
stats["tools"] = dict(tools)
stats["train_units"] = dict(collections.Counter(
    c.get("unit") for r in rows for c in r["calls"] if c["tool"] == "train"))
with open(OUT / "sft-rows-iter2.jsonl", "w") as fh:
    for r in rows:
        fh.write(json.dumps(r, ensure_ascii=False) + "\n")
(OUT / "sft-rows-iter2-stats.json").write_text(json.dumps(dict(stats), indent=1))
print(json.dumps(dict(stats), indent=1))
