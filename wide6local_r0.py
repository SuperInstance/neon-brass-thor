#!/usr/bin/env python3
"""Wave 6 local extension: reasoning-off re-smoke/seat for arrivals whose
first smoke timed out at the 20s think cap (glm47flash, gptoss20) plus
hermes14 (latency 19s = reasoning despite think:false profile).
Serving fix: llama-server --reasoning off --reasoning-budget 0.
Same cells/gates as wide6local_runner; batch ids carry -r0 suffix."""
import json, subprocess, sys
sys.path.insert(0, "/home/caseydigennaro/neon-brass-thor/system")
import wide6local_runner as R

_orig_popen = subprocess.Popen
def popen(cmd, *a, **kw):
    if isinstance(cmd, list) and cmd and "llama-server" in str(cmd[0]):
        cmd = cmd + ["--reasoning", "off", "--reasoning-budget", "0"]
        R.log("r0 serving: " + " ".join(cmd))
    return _orig_popen(cmd, *a, **kw)
R.subprocess.Popen = popen

ACQ = json.loads(R.ACQ.read_text())
by_slug = {a["slug"]: a for a in ACQ["models"]}

def metrics(bid):
    try:
        return json.loads((R.RESULTS / "wide6local-metrics.json").read_text())["cells"].get(bid, {})
    except Exception:
        return {}

for slug in ["glm47flash", "gptoss20", "hermes14"]:
    a = by_slug[slug]
    base = {"profile": a["profile"], "gguf": a["path"], "alias": a["alias"],
            "port": 18091, "warm": [], "serving": "llama-server --reasoning off --reasoning-budget 0"}
    smoke = {**base, "batch_id": f"wide6local-smoke400-{slug}-r0", "phase": "arrival-smoke-r0",
             "opponent": "scripted:easy", "seeds": 1, "expected": 2, "max_ticks": 400, "timeout_s": 1800}
    if not R.cell_done(smoke["batch_id"], 2):
        R.run_retry(smoke)
    v = metrics(smoke["batch_id"])
    promising = (v.get("valid_rate") or 0) >= 0.3 and (v.get("commands") or 0) > 0
    R.log(f"r0 arrival {slug} smoke valid_rate={v.get('valid_rate')} commands={v.get('commands')} "
          f"lat={v.get('lat_med_ms')} promising={promising}")
    if not promising:
        continue
    seat = {**base, "batch_id": f"wide6local-{slug}-normal-r0", "phase": "arrival-seat-r0",
            "opponent": "scripted:normal"}
    if not R.cell_done(seat["batch_id"], 6):
        R.run_retry(seat)
    m = metrics(seat["batch_id"])
    R.log(f"r0 arrival {slug} vs normal score={m.get('score')} workers4000={m.get('workers_4000_med')}")
    if (m.get("score") or 0) > 0 or (m.get("workers_4000_med") or 0) >= 10:
        ext = {**base, "batch_id": f"wide6local-{slug}-v2f-r0", "phase": "arrival-seat-r0",
               "opponent": "wide-gemma-v2f-nothink", "warm": ["neon-brass-gemma-v2f"]}
        if not R.cell_done(ext["batch_id"], 6):
            R.run_retry(ext)
R.log("wide6local r0 extension DONE")
(R.RESULTS / "wide6local-r0.done").write_text(R.now() + "\n")
