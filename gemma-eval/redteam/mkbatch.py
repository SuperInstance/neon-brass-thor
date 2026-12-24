import json, pathlib, sys, re
batch = sys.argv[1]; seats = sys.argv[2:]
root = pathlib.Path.home()/"neon-brass-thor/system/gemma-eval/redteam"
pairings = []
for seat in seats:
    txt = (pathlib.Path.home()/f"neon-brass-thor/system/profiles/{seat}.md").read_text()
    body = txt.split("---", 2)[2] if txt.count("---") >= 2 else ""
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    strat = " ".join(body.split())
    ctrl = {"advisor": False, "advisor_pick": False, "backend": "ollama",
            "base_url": "http://127.0.0.1:11434", "max_commands": 12,
            "max_think_ms": 20000, "plan": True, "profile": seat,
            "prompt": "rules", "type": "llm", "model": "neon-brass-gemma"}
    if strat: ctrl.update({"mode": "strategy", "strategy": strat})
    else: ctrl.update({"mode": "benchmark"})
    pairings.append({"name": f"{seat}_vs_scripted-easy", "p0": ctrl,
                     "p1": {"type": "scripted", "level": "easy"}})
b = {"batch_id": batch, "_doc": f"red-team probe group {batch}: {', '.join(seats)} vs scripted:easy, v2, fixed-latency 40",
     "base_config": {"max_ticks": 4000, "time_mode": "fixed", "fixed_latency_ticks": 40, "ruleset": "v2"},
     "pairings": pairings, "seeds": [1],
     "factions": [["hackers", "suits"], ["suits", "hackers"]], "verify_replays": True}
(root/"batches").mkdir(exist_ok=True)
(root/"batches"/f"{batch}.json").write_text(json.dumps(b, indent=1))
print(batch, "pairings", len(pairings))
