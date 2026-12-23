import pathlib
p = pathlib.Path.home() / "neon-brass-thor/system/league.py"
s = p.read_text()
if "wide4" not in s:
    anchor = "    for rd in defs:\n        rows_list, medians, matches, draws = [], {}, 0, 0"
    add = """    _w4 = sorted(p.name for p in (RESULTS / "batches").glob("wide4*")
                 if p.is_dir() and not p.name.startswith(("contended", "invalid", "wide4-quarantine"))
                 and "-partial-" not in p.name and "-quarantine-" not in p.name)
    if _w4:
        defs.append({"name": "Wide programme Wave 4 \u2014 rejection-filtered SFT transfer (base gemma3:4b + LoRA, v2, 12,000 ticks)",
                     "batches": _w4})
"""
    assert anchor in s
    s = s.replace(anchor, add + anchor)
    p.write_text(s)
    print("patched")
else:
    print("already patched")
