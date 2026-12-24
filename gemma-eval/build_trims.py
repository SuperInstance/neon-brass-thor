#!/usr/bin/env python3
"""Build observation-trimmed variants of eval_v2.jsonl (seat (a), step 4).

Only messages[1] (the state text) is edited; item["state"] — which
score.py validates calls against — is untouched, so scoring stays
identical and every variant is scored on the same 300 items/seeds.

Levels are VALIDITY-PRESERVING by design: every id a valid call can
reference (units, buildings, enemies, nodes), the valid build spots and
the trainable/research lists survive at every level. What is trimmed is
decision context, in a gradient:
  T1 history:   drop the "Your recent notes:" line.
  T2 economy:   T1 + drop "Recent events:"; brass-node amounts dropped
                (ids + coordinates kept); bases line reduced to
                drop-off ids, positions and node counts.
  T3 spatial:   T2 + drop "Expansion sites"; mast coordinates dropped
                (ids + owners + majority sentence kept); known enemy
                buildings reduced to type + id (no coordinates);
                brass nodes reduced to ids only; unit "around (x,y)"
                centroids dropped.
A first draft stripped [ids ...] lists; that was rejected before any run
because it destroys call validity mechanically and confounds the
trimming question. Outputs: trim-t1/t2/t3.jsonl + a size report.
"""
import json, re, statistics
from pathlib import Path

BASE = Path.home() / "neon-brass-thor/system/gemma-eval"
items = [json.loads(l) for l in open(BASE / "eval_v2.jsonl")]


def t1(text):
    return "\n".join(l for l in text.splitlines() if not l.startswith("Your recent notes:"))


def t2(text):
    out = []
    for l in text.splitlines():
        if l.startswith("Recent events:"):
            continue
        if l.startswith("Brass nodes at"):
            l = re.sub(r" \d+ left", "", l)  # amounts out, ids+coords kept
            out.append(l)
            continue
        if l.startswith("Your bases (drop-offs):"):
            parts = re.findall(r"(hq|depot) (\d+) at \((\d+,\d+)\): (\d+) nodes", l)
            out.append("Your bases (drop-offs): " +
                       "; ".join(f"{a} {b} at ({c}): {d} nodes" for a, b, c, d in parts) + ".")
            continue
        out.append(l)
    return "\n".join(out)


def t3(text):
    out = []
    for l in text.splitlines():
        if l.startswith("Expansion sites"):
            continue
        if l.startswith("Masts:"):
            head = l.split("Majority hold:")[0]
            masts = re.findall(r"(\d+) at \(\d+,\d+\) (\w+)", head)
            maj = re.search(r"(Majority hold:.*)$", l)
            out.append("Masts: " + "; ".join(f"{i} {o}" for i, o in masts) +
                       ". " + (maj.group(1) if maj else ""))
            continue
        if l.startswith("Known enemy buildings:"):
            pairs = re.findall(r"(hq|barracks|depot|factory|turret|lab) (\d+)", l)
            out.append("Known enemy buildings: " +
                       ("; ".join(f"{a} {b}" for a, b in pairs) if pairs else "none") + ".")
            continue
        if l.startswith("Brass nodes at"):
            ids = re.findall(r"(\d+) at \(\d+,\d+\)", l)
            m = re.search(r"\(\+(\d+) more\)", l)
            tail = f" (+{m.group(1)} more)" if m else ""
            out.append("Brass nodes: ids " + ",".join(ids) + tail + ".")
            continue
        l = re.sub(r" around \(\d+,\d+\)", "", l)
        out.append(l)
    return "\n".join(out)


LEVELS = {"t1": t1, "t2": lambda x: t2(t1(x)), "t3": lambda x: t3(t2(t1(x)))}


def report(name, rows):
    lens = [sum(len(m["content"]) for m in r["messages"]) for r in rows]
    ulens = [len(r["messages"][1]["content"]) for r in rows]
    print(f"{name}: prompt chars median {int(statistics.median(lens))} "
          f"(user median {int(statistics.median(ulens))}), total chars {sum(lens)}")


report("full", items)
for name, fn in LEVELS.items():
    rows = []
    for it in items:
        r = dict(it)
        msgs = [dict(m) for m in it["messages"]]
        msgs[1]["content"] = fn(msgs[1]["content"])
        r["messages"] = msgs
        rows.append(r)
    with open(BASE / f"trim-{name}.jsonl", "w") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    report(name, rows)
print("example T3 user message (item 0):")
print([json.loads(l) for l in open(BASE / "trim-t3.jsonl")][0]["messages"][1]["content"])
