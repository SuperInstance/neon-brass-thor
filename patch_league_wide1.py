#!/usr/bin/env python3
"""Patch league.py _rounds() to add a dynamic Wave 1 round (wide1-* batches).

Idempotent: refuses to patch twice. Applied by the neon-brass-wide lane
(Wave 1 prep, 2026-12-20) so thor.local/neon-brass shows the Wave 1
census table as seat blocks land.
"""
import pathlib

p = pathlib.Path.home() / "neon-brass-thor/system/league.py"
src = p.read_text()
if "wide1-*" in src:
    print("already patched")
    raise SystemExit(0)

old = """def _rounds():
    rounds = []
    for rd in ROUND_DEFS:"""
new = """def _rounds():
    rounds = []
    defs = list(ROUND_DEFS)
    _w1 = sorted(p.name for p in (RESULTS / "batches").glob("wide1-*") if p.is_dir())
    if _w1:
        defs.append({"name": "Wide programme Wave 1 \\u2014 fleet model sweep (v2, 12,000 ticks, vs scripted baselines)",
                     "batches": _w1})
    for rd in defs:"""
assert old in src, "anchor not found"
p.write_text(src.replace(old, new, 1))
print("patched _rounds with dynamic Wave 1 round")
