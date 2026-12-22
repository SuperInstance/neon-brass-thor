#!/usr/bin/env python3
"""Wave 2 highlights (neon-brass-wide lane). Run on the Thor between stages
or after completion (trace parsing is CPU work; never during a match):
  python3 wide2_highlights.py
Outputs in docs/wide/:
  wide2-economy-curves.png   median workers vs tick per economy-floor level
                             (per model) and per aggression level
  wide2-main-effects.png     Stage A score/survival by axis level
  wide2-best-frame.png       first LLM win frame if one happened, else best
                             moment (game-rendered via make_video.sh if it
                             works, else trace-rendered obs state)
  wide2-dashboard-ipad.png   iPad-viewport (820x1180) dashboard screenshot
Summary: results/wide2-highlights.json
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
import wide2_metrics as wm  # noqa: E402


def load():
    return json.loads((RESULTS / "wide2-standings.json").read_text())


def worker_curves_by(axis):
    """{(model, level): [median workers at tick grid]} from Stage A traces."""
    batches, _ = wm.collect()
    grid = list(range(0, 12001, 500))
    groups = {}
    for bname, b in batches.items():
        if b["meta"].get("stage") != "A":
            continue
        key = wm.cell_key(b["meta"], b["rows"][0]["label"]) if b["rows"] else {}
        if not key.get("model"):
            continue
        gk = (key["model"], key[axis])
        for row in b["rows"]:
            curve = row["worker_curve"]
            vals = []
            for t in grid:
                v = [w for tk, w in curve if tk <= t]
                vals.append(v[-1] if v else None)
            groups.setdefault(gk, []).append(vals)
    out = {}
    for gk, rows in groups.items():
        out[gk] = [statistics.median([r[i] for r in rows if r[i] is not None])
                   if any(r[i] is not None for r in rows) else None
                   for i in range(len(grid))]
    return grid, out


def economy_chart():
    fig, axes = plt.subplots(2, 2, figsize=(13, 9), sharex=True, sharey=True)
    for col, axis in enumerate(("workers", "army")):
        grid, groups = worker_curves_by(axis)
        for row_i, model in enumerate(("v2f", "qwen35")):
            ax = axes[row_i][col]
            for (m, level), vals in sorted(groups.items()):
                if m != model:
                    continue
                xs = [g for g, v in zip(grid, vals) if v is not None]
                ys = [v for v in vals if v is not None]
                ax.plot(xs, ys, marker="o", ms=3,
                        label=f"{axis}={level}")
                if axis == "workers":
                    ax.axhline(level, ls=":", alpha=0.4)
            ax.set_title(f"{model}: median workers by {axis} level (Stage A)")
            ax.set_xlabel("tick")
            ax.set_ylabel("workers (median)")
            ax.grid(True, alpha=0.3)
            ax.legend(fontsize=8)
    fig.suptitle("Wave 2 Stage A economy curves vs scripted:normal "
                 "(dotted = worker target; fidelity = curve reaching it)")
    fig.tight_layout()
    fig.savefig(OUT / "wide2-economy-curves.png", dpi=140)
    plt.close(fig)
    print("wrote wide2-economy-curves.png")


def main_effects_chart(data):
    eff = data.get("main_effects_stageA") or {}
    if not eff:
        print("no main effects yet")
        return
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.5))
    for ax, metric in zip(axes, ("score", "survival_med")):
        for model in ("v2f", "qwen35"):
            e = eff.get(model) or {}
            for axis, style in (("workers", "-o"), ("army", "--s")):
                lv = e.get(axis) or {}
                xs = [int(k) for k in lv if k != "hi_minus_lo"]
                ys = [lv[str(x)][metric] for x in xs]
                if xs and all(y is not None for y in ys):
                    ax.plot(xs, ys, style, label=f"{model} {axis}")
        ax.set_xlabel("axis level (workers 6/10/14; army 6/10/15)")
        ax.set_ylabel(metric)
        ax.set_title(f"Stage A main effect: {metric} by axis level")
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "wide2-main-effects.png", dpi=140)
    plt.close(fig)
    print("wrote wide2-main-effects.png")


def pick_moment(data):
    """First LLM win (chronological by batch order in standings), else best
    outcome/army moment. Returns (batch, profile, match, why)."""
    best = None
    for bname, cell in data["cells"].items():
        for m in cell["matches"]:
            rank = ({"W": 2, "D": 1, "L": 0}.get(m["outcome"], 0),
                    m.get("army_max") or 0, m.get("ticks") or 0)
            if m["outcome"] == "W":
                return bname, cell["profile"], m, "first LLM win of Wave 2"
            if best is None or rank > best[0]:
                best = (rank, bname, cell["profile"], m)
    if best:
        return best[1], best[2], best[3], "best Wave 2 moment (no LLM win)"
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
    out = OUT / "wide2-best-frame.png"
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
    mp4 = Path.home() / "wide2-frame-clip.mp4"
    out = OUT / "wide2-best-frame.png"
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
    out = OUT / "wide2-dashboard-ipad.png"
    shot = Path.home() / "wide2-dashboard-ipad.png"
    env = dict(os.environ)
    env["DISPLAY"] = ":83"
    xvfb = subprocess.Popen(["Xvfb", ":83", "-screen", "0", "820x1180x24"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ff = None
    try:
        _t.sleep(2)
        ff = subprocess.Popen(
            ["firefox", f"--profile={Path.home()}/ff-wide2-profile", "--kiosk",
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
    economy_chart()
    main_effects_chart(data)
    batch, profile, match, why = pick_moment(data)
    frame, kind = None, None
    if match:
        frame = game_frame(batch, profile, match, why)
        kind = "game-rendered (make_video.sh)" if frame else None
        if frame is None:
            frame = trace_frame(batch, profile, match, why)
            kind = "trace-rendered (obs state)" if frame else None
    shot = dashboard_screenshot()
    summary = {"economy_curves": "docs/wide/wide2-economy-curves.png",
               "main_effects": "docs/wide/wide2-main-effects.png",
               "frame": str(frame) if frame else None, "frame_kind": kind,
               "frame_batch": batch, "frame_profile": profile,
               "frame_match": match["match_id"] if match else None,
               "frame_why": why,
               "dashboard_screenshot": str(shot) if shot else None}
    (RESULTS / "wide2-highlights.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
