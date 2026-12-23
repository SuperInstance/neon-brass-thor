#!/usr/bin/env python3
"""Wave 4 iteration-1 SFT data: rejection-filtered donor decisions reformatted
to the base gemma3:4b seat's TEXT protocol (PLAN + <tool_call>{...}</tool_call>).

Donors (SFT Gemma family, economy converters):
  - wide1-wide-gemma-v2d / -v2f / -wide-gemma (v2g) batches: same opponents,
    strategy text and seeds as the Wave 4 evaluation block (seed overlap is a
    recorded deficit; states diverge after the opening).
  - gemma-eval/sft/gemma-sft-rows.jsonl (Gemma lane's league rows, winning /
    competitive matches vs LLM seats, already clean/corrected filtered).
Filter (mirrors gemma-eval/build_sft_data.py):
  clean     = decision with zero rejected commands, >=1 non-wait accepted call.
  corrected = decision with rejections; target keeps only accepted calls
              (DAgger-style: the unaffordable/doomed orders are dropped from
              the target, PLAN replaced if it mentions a dropped order).
System prompt: the gemma3 seat's exact text-protocol system prompt from its
Wave 1 traces (single variant), NOT the donors' native-tools prompt.
User prompt: donor user_prompt verbatim.
Cap 80 rows/match evenly by tick; dedupe key (brass//100, pop, tool tuple) <=3.
"""
import json, collections, glob, hashlib
from pathlib import Path

SYS = Path.home() / "neon-brass-thor/system"
OUT = SYS / "wide4"
OUT.mkdir(exist_ok=True)

# --- exact gemma3-seat system prompt from Wave 1 traces ---
gemma3_sys = None
for f in sorted(glob.glob(str(SYS / "results/batches/wide1-wide-gemma3-4b/*.jsonl"))):
    if "scripted-hard_vs" in f:
        continue
    for line in open(f):
        r = json.loads(line)
        if r.get("controller") == "llm":
            gemma3_sys = r["prompt_meta"]["system_prompt"]
            break
    if gemma3_sys:
        break
assert gemma3_sys and "OUTPUT FORMAT" in gemma3_sys
(OUT / "gemma3_system_prompt.txt").write_text(gemma3_sys)

def mentions(plan, cmd):
    words = [str(cmd.get(k, "")) for k in ("building", "unit_type", "tool")]
    return any(w and w.lower() in plan.lower() for w in words)

rows = []
stats = collections.Counter()
seen = collections.Counter()

def add_row(kind, source, match, tick, user_prompt, plan, calls, obs):
    if not plan.startswith("PLAN:"):
        plan = "PLAN: " + plan.lstrip()
    key = (obs["resources"]["brass"] // 100, obs["resources"]["pop"],
           tuple(sorted(c.get("tool") for c in calls))) if obs else None
    if key is not None:
        if seen[key] >= 3:
            stats["dedupe_skip"] += 1
            return False
        seen[key] += 1
    rows.append(dict(kind=kind, source=source, match=match, tick=tick,
                     system=gemma3_sys, user=user_prompt, plan=plan, calls=calls))
    return True

# --- wide1 donor batches ---
for batch, tag in [("wide1-wide-gemma-v2d", "v2d"), ("wide1-wide-gemma-v2f", "v2f"),
                   ("wide1-wide-gemma", "v2g")]:
    for f in sorted(glob.glob(str(SYS / f"results/batches/{batch}/*.jsonl"))):
        if "scripted-hard_vs_scripted" in f:
            continue
        picked = []
        for line in open(f):
            r = json.loads(line)
            if r.get("type") != "decision" or r.get("controller") != "llm":
                continue
            pm = r.get("prompt_meta") or {}
            if not pm.get("user_prompt"):
                continue
            cmds, res = r["commands"], r["results"]
            ok = [c for c, rr in zip(cmds, res) if rr.get("ok")]
            bad = [c for c, rr in zip(cmds, res) if not rr.get("ok")]
            if not [c for c in ok if c.get("tool") != "wait"]:
                continue
            plan = (r.get("thinking") or "").strip()
            if not plan:
                continue
            if not bad:
                kind, tgt = "clean", plan
            else:
                kind = "corrected"
                tgt = plan if not any(mentions(plan, c) for c in bad) else \
                    "PLAN: Carry out the orders that can be done now and keep production moving."
                stats["corrected_dropped_cmds"] += len(bad)
                stats["corrected_reject_reasons"] += 0
                for rr in res:
                    if not rr.get("ok"):
                        stats[f"reject_{rr.get('error','?')}"] += 1
            picked.append((kind, tag, r["match_id"], r["tick"], pm["user_prompt"], tgt, ok, r.get("obs")))
        if len(picked) > 80:
            step = len(picked) / 80
            picked = [picked[int(i * step)] for i in range(80)]
        n0 = len(rows)
        for kind, src, mid, tick, up, plan, calls, obs in picked:
            add_row(kind, src, mid, tick, up, plan, calls, obs)
        stats[f"rows_{tag}"] += len(rows) - n0
        stats["matches_used"] += 1

# --- Gemma lane league rows (already clean/corrected; reformat only) ---
league = [json.loads(l) for l in open(SYS / "gemma-eval/sft/gemma-sft-rows.jsonl")]
# cap league contribution at 1200 rows, evenly, to keep wide-balanced donors dominant
if len(league) > 1200:
    step = len(league) / 1200
    league = [league[int(i * step)] for i in range(1200)]
n0 = len(rows)
for r in league:
    user = r["messages"][1]["content"]
    # league strategy text differs; keep verbatim (generalisation), tagged source
    add_row(r["kind"], "league-v2g", r["match"], r["tick"], user, r["plan"].strip(), r["calls"], None)
stats["rows_league-v2g"] = len(rows) - n0

stats["rows_total"] = len(rows)
stats["rows_clean"] = sum(1 for r in rows if r["kind"] == "clean")
stats["rows_corrected"] = sum(1 for r in rows if r["kind"] == "corrected")
tools = collections.Counter(c["tool"] for r in rows for c in r["calls"])
econ = sum(tools[t] for t in ("gather", "train", "build", "set_rally", "research"))
combat = sum(tools[t] for t in ("attack", "attack_move", "move", "use_ability"))
stats["calls_total"] = sum(tools.values())
stats["calls_economy"] = econ
stats["calls_combat"] = combat
stats["tools"] = dict(tools)
stats["system_prompt_md5"] = hashlib.md5(gemma3_sys.encode()).hexdigest()[:12]

with open(OUT / "sft-rows-iter1.jsonl", "w") as fh:
    for r in rows:
        fh.write(json.dumps(r, ensure_ascii=False) + "\n")
(OUT / "sft-rows-iter1-stats.json").write_text(json.dumps(dict(stats), indent=1))
print(json.dumps(dict(stats), indent=1))
print("sample target plan:", rows[0]["plan"])
print("sample calls:", rows[0]["calls"])
