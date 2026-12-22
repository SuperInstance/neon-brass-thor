#!/usr/bin/env python3
"""Patch league.py _rounds() to add the Wave 2 dashboard round (idempotent)."""
from pathlib import Path

p = Path.home() / "neon-brass-thor/system/league.py"
lines = p.read_text().splitlines(keepends=True)
if any("wide2" in ln and "_w2" in ln for ln in lines):
    print("already patched")
    raise SystemExit(0)
anchor = None
for i, ln in enumerate(lines):
    if ln.strip() == '"batches": _w1})':
        anchor = i
        break
assert anchor is not None
block = (
    '    _w2 = sorted(p.name for p in (RESULTS / "batches").glob("wide2*")\n'
    '                 if p.is_dir() and not p.name.startswith(("contended", "invalid"))\n'
    '                 and "-partial-" not in p.name)\n'
    '    if _w2:\n'
    '        defs.append({"name": "Wide programme Wave 2 \\u2014 strategy space '
    '(v2, 12,000 ticks, economy x aggression x mix)",\n'
    '                     "batches": _w2})\n'
)
lines.insert(anchor + 1, block)
p.write_text("".join(lines))
print("patched league.py _rounds for wide2")
