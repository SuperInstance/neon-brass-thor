#!/usr/bin/env python3
"""Wave 6 cross-box runner: ProArt creates, Thor joins, LAN match server.

Proven 2026-12-24 (smoke 6B7YEH, headline 82MX33). One match at a time.
Paid (remote profile) seats require --allow-paid AND the key env var set
on the ProArt; this runner never reads or moves key values.
Usage:
  wide6_runner.py --tag pilot1 --proart-p profile:sonnet-showcase       --thor-p scripted:normal --seed 1 --allow-paid
"""
import argparse, json, subprocess, sys, time
from pathlib import Path

SYS = Path.home() / "neon-brass-thor/system"
OUT = SYS / "results/wide6"
GODOT_THOR = Path.home() / "neon-brass-thor/tools/godot"
GAME_THOR = Path.home() / "neon-brass-thor/neon-brass/game"
SERVER = "ws://192.168.0.78:8799"
PAID_MARKERS = ("sonnet", "remote:", "remote_api:")

def sh(cmd, **kw):
    print("+", " ".join(str(c) for c in cmd), flush=True)
    return subprocess.run(cmd, text=True, capture_output=True, **kw)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True)
    ap.add_argument("--proart-p", required=True)
    ap.add_argument("--thor-p", required=True)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--max-ticks", type=int, default=12000)
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--proart-faction", default="hackers")
    ap.add_argument("--allow-paid", action="store_true")
    a = ap.parse_args()
    if any(m in a.proart_p or m in a.thor_p for m in PAID_MARKERS) and not a.allow_paid:
        sys.exit("paid seat refused: pass --allow-paid only under Casey explicit go")
    thor_faction = "suits" if a.proart_faction == "hackers" else "hackers"
    OUT.mkdir(parents=True, exist_ok=True)
    remote = (f"cd ~/neon-brass-wide6 && rm -f out/{a.tag}.code && "
              f"nohup ./tools/Godot_v4.7-stable_linux.x86_64 --headless --path game "
              f"-s res://runner/online_cli.gd -- --server={SERVER} --create "
              f"--p={a.proart_p} --faction={a.proart_faction} --seed={a.seed} "
              f"--speed={a.speed} --max-ticks={a.max_ticks} --ruleset=v2 "
              f"--code-file=/home/proart/neon-brass-wide6/out/{a.tag}.code "
              f"--out=/home/proart/neon-brass-wide6/out --timeout={a.timeout} "
              f"> out/{a.tag}-proart.log 2>&1 < /dev/null & echo started")
    subprocess.Popen(["ssh", "-f", "-n", "proart-lan", remote], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
    code = ""
    for _ in range(60):
        r = sh(["ssh", "proart-lan", f"cat ~/neon-brass-wide6/out/{a.tag}.code 2>/dev/null"])
        code = r.stdout.strip()
        if code:
            break
        time.sleep(2)
    if not code:
        sys.exit("no match code from ProArt; see out/%s-proart.log" % a.tag)
    print("CODE", code, flush=True)
    r = sh([str(GODOT_THOR), "--headless", "--path", str(GAME_THOR),
            "-s", "res://runner/online_cli.gd", "--", f"--server={SERVER}",
            f"--join={code}", f"--p={a.thor_p}", f"--faction={thor_faction}",
            f"--out={OUT}", f"--timeout={a.timeout}"], timeout=a.timeout + 120)
    (OUT / f"{a.tag}-thor.log").write_text(r.stdout + r.stderr)
    print(r.stdout[-2000:])
    time.sleep(3)
    r2 = sh(["ssh", "proart-lan", f"tail -n 5 ~/neon-brass-wide6/out/{a.tag}-proart.log"])
    (OUT / f"{a.tag}-proart-tail.log").write_text(r2.stdout)
    print(r2.stdout[-2000:])
    # fetch ProArt replay+trace, verify both sides
    sh(["scp", f"proart-lan:neon-brass-wide6/out/online_{code}_p0.replay.json",
        f"proart-lan:neon-brass-wide6/out/online_{code}_p0.jsonl", str(OUT) + "/"])
    verdict = {}
    for seat in (0, 1):
        replay = OUT / f"online_{code}_p{seat}.replay.json"
        v = sh([str(GODOT_THOR), "--headless", "--path", str(GAME_THOR),
                "-s", "res://runner/cli_main.gd", "--", f"--verify-replay={replay}"])
        last = [ln for ln in v.stdout.splitlines() if ln.strip().startswith("{")]
        verdict[f"p{seat}"] = json.loads(last[-1]) if last else {"ok": False, "raw": v.stdout[-500:]}
    print(json.dumps({"tag": a.tag, "code": code, "verify": verdict}, indent=1))
    (OUT / f"{a.tag}-verify.json").write_text(json.dumps(verdict, indent=1))

if __name__ == "__main__":
    main()
