#!/usr/bin/env python3
"""Add the Wave 3 round to league.py _rounds() (idempotent).
Run on the Thor from system/: python3 patch_league_wide3.py"""
from pathlib import Path

p = Path.home() / "neon-brass-thor/system/league.py"
src = p.read_text()
if "wide3" in src:
    print("league.py already has wide3 round; no change")
    raise SystemExit(0)
anchor = '''    for rd in defs:
        rows_list, medians, matches, draws = [], {}, 0, 0'''
addition = '''    _w3 = sorted(p.name for p in (RESULTS / "batches").glob("wide3*")
                 if p.is_dir() and not p.name.startswith(("contended", "invalid"))
                 and "-partial-" not in p.name)
    if _w3:
        defs.append({"name": "Wide programme Wave 3 \\u2014 think-cap Pareto (v2, 12,000 ticks, caps 500-uncapped x qwen35/gemma-v2g-think/llama32)",
                     "batches": _w3})
'''
assert anchor in src
p.write_text(src.replace(anchor, addition + anchor, 1))
print("patched league.py: Wave 3 round added")
