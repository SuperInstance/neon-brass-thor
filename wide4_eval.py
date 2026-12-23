#!/usr/bin/env python3
"""Wave 4 evaluation block: Wave 1 conditions exactly.
profiles.py league <seat> scripted:hard scripted:normal, seeds 1-3 both
faction orders, v2@12000, wide-balanced strategy text (profile body),
think-off (lite-seat default; no think key, as Wave 1).
Replay-verify every match (league.verify_batch_replays) before counting;
metrics via wide1_metrics.aggregate. Dashboard regenerated.
Usage: wide4_eval.py <profile_name> <batch_id>"""
import json, os, subprocess, sys, time, urllib.request
from pathlib import Path

SYS = Path.home() / "neon-brass-thor/system"
ROOT = Path.home() / "neon-brass-thor"
NB = ROOT / "neon-brass"
sys.path.insert(0, str(SYS))
import league  # noqa: E402
import wide1_metrics  # noqa: E402

seat, batch_id = sys.argv[1], sys.argv[2]
batch_dir = SYS / "results/batches" / batch_id

def log(m):
    print(f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} {m}", flush=True)

def foreign():
    out = []
    for pat in (r"cli_main\.gd -- --match=", r"run_batch\.py", r"profiles\.py league"):
        r = subprocess.run(["pgrep", "-af", pat], capture_output=True, text=True)
        out += [ln for ln in r.stdout.splitlines() if ln.strip() and batch_id not in ln]
    return out

# wait for clean window (no foreign match), sustained 30s
clean_since = None
while True:
    f = foreign()
    if not f:
        clean_since = clean_since or time.time()
        if time.time() - clean_since >= 30:
            break
    else:
        clean_since = None
        log(f"waiting clean window: {f[0][:140]}")
    time.sleep(20)

# portal courtesy
try:
    t0 = time.time()
    with urllib.request.urlopen("http://127.0.0.1:8190/", timeout=10) as r:
        r.read(64)
    log(f"portal {time.time()-t0:.2f}s")
except Exception as e:
    log(f"portal check failed {e}; proceeding")

if batch_dir.exists() and (batch_dir / "manifest.json").exists():
    mf = json.loads((batch_dir / "manifest.json").read_text())
    if len(mf.get("matches", [])) >= 18:
        log("batch already complete; skipping run")
    else:
        log(f"partial batch ({len(mf.get('matches',[]))} matches); quarantining")
        batch_dir.rename(SYS / f"results/batches/{batch_id}-quarantine-{int(time.time())}")
        batch_dir = SYS / "results/batches" / batch_id

if not (batch_dir / "manifest.json").exists():
    env = dict(os.environ, GODOT=str(ROOT / "tools/godot"))
    cmd = [sys.executable, "harness/profiles.py", "league", seat,
           "scripted:hard", "scripted:normal",
           "--dir", str(SYS / "profiles"), "--seeds", "3", "--seed-start", "1",
           "--max-ticks", "12000", "--ruleset", "v2", "--parallel", "1",
           "--batch-id", batch_id, "--out", str(SYS / "results/batches")]
    log("run: " + " ".join(cmd))
    r = subprocess.run(cmd, cwd=NB, env=env)
    log(f"league rc={r.returncode}")

agg = league.parse_batch(batch_dir)
checked, passed = league.verify_batch_replays(batch_dir, agg)
agg["verify"] = {"checked": checked, "passed": passed}
agg["batch_id"] = batch_id
agg["wave"] = "wide4"
# standings overlay first (wide1_metrics reads verified flags from it)
out = SYS / f"results/{batch_id}-standings.json"
out.write_text(json.dumps(agg, indent=1, default=str))
table, unverified = wide1_metrics.aggregate([batch_dir])
agg["seats"] = table
agg["unverified"] = unverified
out.write_text(json.dumps(agg, indent=1, default=str))
log(f"verify {passed}/{checked}; standings {out}")
print(json.dumps(agg.get("seats") or agg, indent=1, default=str)[:4000])
subprocess.run([sys.executable, str(SYS / "league.py"), "dashboard"])
log("dashboard regenerated")
