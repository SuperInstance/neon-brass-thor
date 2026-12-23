#!/usr/bin/env python3
"""Wave 3 highlights (neon-brass-wide lane). Run on the Thor after
completion (trace parsing is CPU work; never during a match):
  python3 wide3_highlights.py
Outputs in docs/wide/:
  wide3-pareto.png           headline: achieved median latency vs score
                             and vs survival, all 15 Stage-A cells +
                             Wave 1 reference points (score panel)
  wide3-best-frame.png       best-cell frame (game-rendered via
                             make_video.sh if it works, else
                             trace-rendered obs state, labelled)
  wide3-dashboard-ipad.png   iPad-viewport (820x1180) dashboard shot
Summary: results/wide3-highlights.json
"""
import json, statistics, subprocess, sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches

SYS = Path.home() / "neon-brass-thor/system"
RESULTS = SYS / "results"
BATCHES = RESULTS / "batches"
OUT = SYS / "docs/wide"
sys.path.insert(0, str(SYS))
import wide3_metrics as wm  # noqa: E402


def load():
    return json.loads((RESULTS / "wide3-standings.json").read_text())


WAVE1_REF = [  # (label, lat_med_ms, score) from docs/wide/wide1-results.md
    ("W1 wide-qwen35", 4737.0, 0.0),
    ("W1 wide-gemma v2g think-off", 990.0, 0.0),
    ("W1 wide-gemma-v2f think-off", 969.0, 0.0),
    ("W1 wide-llama32", 711.0, 0.0),
]
MODEL_STYLE = {"qwen35": ("o", "#1565c0"), "gemma": ("s", "#c62828"),
               "llama32": ("^", "#2e7d32")}


def pareto_chart(data):
    cells = [v for v in data["cells"].values()
             if v["meta"].get("stage") == "A" and v["agg"]["played"] >= 6]
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))
    for ax, metric, ylabel in (
            (axes[0], "score", "score vs scripted:normal (W + 0.5D) / 6"),
            (axes[1], "survival_med", "median survival (ticks, cap 12000)")):
        for model in ("qwen35", "gemma", "llama32"):
            sub = sorted((v for v in cells if v["key"]["model"] == model),
                         key=lambda v: v["agg"]["lat_med_ms"] or 0)
            if not sub:
                continue
            marker, color = MODEL_STYLE[model]
            xs = [v["agg"]["lat_med_ms"] for v in sub]
            ys = [v["agg"][metric] for v in sub]
            ax.plot(xs, ys, marker=marker, color=color, label=model)
            for v in sub:
                cap = v["key"]["cap_ms"]
                ax.annotate("uncap" if cap == 20000 else str(cap),
                            (v["agg"]["lat_med_ms"], v["agg"][metric]),
                            fontsize=7, xytext=(3, 3),
                            textcoords="offset points", color=color)
        if metric == "score":
            for label, lat, score in WAVE1_REF:
                ax.scatter([lat], [score], marker="x", s=90, c="gray")
                ax.annotate(label, (lat, score), fontsize=7,
                            xytext=(3, -10), textcoords="offset points",
                            color="gray")
            ax.set_ylim(-0.06, 0.62)
        ax.set_xscale("log")
        ax.set_xlabel("achieved median decision latency (ms, log scale)")
        ax.set_ylabel(ylabel)
        ax.grid(True, alpha=0.3, which="both")
        ax.legend(fontsize=9)
    axes[0].set_title("Pareto: latency vs score (labels = cap ms)")
    axes[1].set_title("Pareto: latency vs survival (labels = cap ms)")
    fig.suptitle("Wave 3 think-cap frontier — wide-balanced, v2@12000, "
                 "scripted:normal, 6 matches/cell, replay-verified\n"
                 "gemma = v2g think:true; x = Wave 1 reference "
                 "(think-off, vs hard+normal pooled)")
    fig.tight_layout()
    fig.savefig(OUT / "wide3-pareto.png", dpi=140)
    plt.close(fig)
    print("wrote wide3-pareto.png")


def pick_moment(data):
    """First LLM win (chronological by batch order in standings), else best
    outcome/army moment. Returns (batch, profile, match, why)."""
    best = None
    for bname, cell in data["cells"].items():
        for m in cell["matches"]:
            rank = ({"W": 2, "D": 1, "L": 0}.get(m["outcome"], 0),
                    m.get("army_max") or 0, m.get("ticks") or 0)
            if m["outcome"] == "W":
                return bname, cell["profile"], m, "first LLM win of Wave 3"
            if best is None or rank > best[0]:
                best = (rank, bname, cell["profile"], m)
    if best:
        return best[1], best[2], best[3], "best Wave 3 moment (no LLM win)"
    return None, None, None, None


def obs_at(trace_path, target_tick):
    per_player, meta = {}, {}
    for line in Path(trace_path).read_text().splitlines():
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("type") == "match_start":
            meta["controllers"] = r.get("controllers", [])
        elif r.get("type") == "decision" and r.get("tick", 0) <= target_tick:
            per_player[r["player"]] = r.get("obs") or {}
        elif r.get("type") == "match_end":
            meta.update(winner=r.get("winner"),
                        final_hash_hex=r.get("final_hash_hex"),
                        ticks=r.get("ticks"))
    return per_player, meta


def trace_frame(batch, profile, match, why):
    trace = BATCHES / batch / f"{match['match_id']}.jsonl"
    if not trace.exists():
        print(f"frame: trace missing {trace}")
        return None
    target = match.get("first_attack_tick") or 4000
    per_player, meta = obs_at(trace, target)
    if not per_player:
        return None
    any_obs = next(iter(per_player.values()))
    mp = any_obs.get("map", {"w": 72, "h": 72})
    W, H = mp.get("w", 72), mp.get("h", 72)
    colors = ["#1565c0", "#c62828"]
    fig, ax = plt.subplots(figsize=(9, 9))
    ax.set_xlim(0, W); ax.set_ylim(0, H); ax.set_aspect("equal")
    ax.set_facecolor("#f5f0e1")
    for p, obs in sorted(per_player.items()):
        own = obs.get("own", {}) or {}
        col = colors[p % 2]
        hq = own.get("hq") or {}
        if hq:
            ax.scatter([hq.get("x", 0)], [hq.get("y", 0)], marker="*", s=420,
                       c=col, edgecolors="k", zorder=5)
            ax.annotate(f"P{p} HQ", (hq.get("x", 0), hq.get("y", 0)),
                        fontsize=9, xytext=(5, 5), textcoords="offset points")
        for b in own.get("buildings", []) or []:
            if isinstance(b, dict):
                ax.add_patch(patches.Rectangle(
                    (b.get("x", 0) - 1, b.get("y", 0) - 1), 2, 2,
                    facecolor=col, alpha=0.55, edgecolor="k", linewidth=0.5))
        units = own.get("units", {})
        if isinstance(units, dict):
            units = list(units.values())
        for u in units:
            if not isinstance(u, dict):
                continue
            marker = {"worker": "o", "infantry": "^", "tank": "s"}.get(
                u.get("type"), "x")
            size = {"worker": 26, "infantry": 52, "tank": 90}.get(
                u.get("type"), 40)
            ax.scatter([u.get("x", 0)], [u.get("y", 0)], marker=marker,
                       s=size, c=col, edgecolors="k", linewidths=0.4, zorder=4)
    labels = []
    for c in meta.get("controllers", []):
        labels.append("scripted:" + c.get("level", "?")
                      if c.get("type") == "scripted"
                      else c.get("profile") or c.get("model", "?"))
    ax.set_title(f"{why}: {match['match_id']}\ntick {target} (first attack) · "
                 f"outcome {match['outcome']} for {profile} · replay hash "
                 f"{meta.get('final_hash_hex')}\n"
                 f"P0={labels[0] if labels else '?'} (blue) vs "
                 f"P1={labels[1] if len(labels) > 1 else '?'} (red) · "
                 "○ worker △ infantry □ tank ★ HQ", fontsize=10)
    ax.grid(True, alpha=0.2)
    fig.tight_layout()
    out = OUT / "wide3-best-frame.png"
    fig.savefig(out, dpi=140)
    plt.close(fig)
    print(f"wrote {out.name} (trace-rendered)")
    return out


def game_frame(batch, profile, match, why):
    import os, time as _t
    replay = BATCHES / batch / "replays" / f"{match['match_id']}.replay.json"
    if not replay.exists():
        print(f"game frame: replay missing {replay}")
        return None
    start = match.get("first_attack_tick") or 4000
    mp4 = Path.home() / "wide3-frame-clip.mp4"
    out = OUT / "wide3-best-frame.png"
    env = dict(os.environ)
    env["GODOT"] = str(Path.home() / "neon-brass-thor/tools/godot")
    env["DISPLAY"] = ":82"
    xvfb = subprocess.Popen(["Xvfb", ":82", "-screen", "0", "1600x900x24"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        _t.sleep(2)
        cmd = ["bash", str(Path.home() /
                           "neon-brass-thor/neon-brass/scripts/make_video.sh"),
               f"--replay={replay}", f"--start={start}", "--duration=4",
               "--intro=0", "--outro=0", "--cam=overview", "--hud=cinematic",
               "--res=1600x900", f"--out={mp4}", "--no-audio"]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=900,
                           env=env)
        print(f"game frame: make_video exit {r.returncode} "
              f"tail={(r.stdout or '')[-200:]} {(r.stderr or '')[-200:]}")
        if r.returncode != 0 or not mp4.exists():
            return None
        r2 = subprocess.run(["ffmpeg", "-y", "-ss", "2", "-i", str(mp4),
                             "-frames:v", "1", str(out)],
                            capture_output=True, text=True, timeout=120)
        ok = out.exists() and out.stat().st_size > 20000
        print(f"game frame: ffmpeg exit {r2.returncode} ok={ok}")
        return out if ok else None
    except Exception as e:  # noqa: BLE001
        print(f"game frame FAILED: {e}")
        return None
    finally:
        xvfb.terminate()


def dashboard_screenshot():
    import os, time as _t, shutil
    out = OUT / "wide3-dashboard-ipad.png"
    shot = Path.home() / "wide3-dashboard-ipad.png"
    env = dict(os.environ)
    env["DISPLAY"] = ":83"
    xvfb = subprocess.Popen(["Xvfb", ":83", "-screen", "0", "820x1180x24"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ff = None
    try:
        _t.sleep(2)
        ff = subprocess.Popen(
            ["firefox", f"--profile={Path.home()}/ff-wide3-profile", "--kiosk",
             "--window-size=820,1180", "http://127.0.0.1:8240/"],
            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        _t.sleep(14)
        for _ in range(3):
            subprocess.run(["xdotool", "key", "End"], env=env, timeout=15)
            _t.sleep(2)
        r = subprocess.run(["gnome-screenshot", "-f", str(shot)], env=env,
                           capture_output=True, text=True, timeout=60)
        ok = shot.exists() and shot.stat().st_size > 20000
        print(f"dashboard screenshot: exit {r.returncode} ok={ok} "
              f"size={shot.stat().st_size if shot.exists() else 0}")
        if ok:
            shutil.copyfile(shot, out)
            return out
        return None
    except Exception as e:  # noqa: BLE001
        print(f"dashboard screenshot FAILED: {e}")
        return None
    finally:
        if ff:
            ff.terminate()
        xvfb.terminate()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    data = load()
    pareto_chart(data)
    batch, profile, match, why = pick_moment(data)
    frame, kind = None, None
    if match:
        frame = game_frame(batch, profile, match, why)
        kind = "game-rendered (make_video.sh)" if frame else None
        if frame is None:
            frame = trace_frame(batch, profile, match, why)
            kind = "trace-rendered (obs state)" if frame else None
    shot = dashboard_screenshot()
    summary = {"pareto": "docs/wide/wide3-pareto.png",
               "frame": str(frame) if frame else None, "frame_kind": kind,
               "frame_batch": batch, "frame_profile": profile,
               "frame_match": match["match_id"] if match else None,
               "frame_why": why,
               "dashboard_screenshot": str(shot) if shot else None}
    (RESULTS / "wide3-highlights.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
