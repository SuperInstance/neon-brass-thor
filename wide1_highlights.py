#!/usr/bin/env python3
"""Wave 1 highlights: latency/validity-vs-score scatters, a rendered
frame of the best newcomer moment, and an iPad-viewport dashboard
screenshot. Run on the Thor after blocks complete:
  python3 wide1_highlights.py
Outputs land in docs/wide/. The frame is rendered from trace obs state
(both sides merged at the chosen tick) — the game ships no replay
viewer, so the frame is a faithful top-down render of recorded state,
labelled with match id, tick and replay hash.
"""
import json, subprocess, sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches

SYS = Path.home() / "neon-brass-thor/system"
RESULTS = SYS / "results"
BATCHES = RESULTS / "batches"
OUT = SYS / "docs/wide"
NEWCOMERS = {"wide-qwen3-coder", "wide-nemotron-lightning", "wide-vl30b",
             "wide-xlam3b", "wide-smollm3", "wide-phi4mini", "wide-qwen3-4b",
             "wide-gemma-v2d", "wide-gemma-v2f", "wide-gemma3-4b",
             "wide-llama31-8b", "wide-qwen3-8b", "wide-deepseek-r1-8b",
             "wide-hammer3b"}


def load_standings():
    return json.loads((RESULTS / "wide1-standings.json").read_text())


def scatter(table, xkey, xlabel, fname, logx=False):
    seats = [s for s, r in table.items() if r.get(xkey) is not None and r.get("score") is not None]
    if not seats:
        print(f"skip {fname}: no data")
        return
    fig, ax = plt.subplots(figsize=(9, 6))
    for s in seats:
        r = table[s]
        valid = r.get("valid_decision_rate") or 0
        ax.scatter(r[xkey], r["score"], s=60 + 240 * valid,
                   c="#2e7d32" if s in NEWCOMERS else "#1565c0",
                   alpha=0.75, edgecolors="k", linewidths=0.5)
        ax.annotate(s.replace("wide-", ""), (r[xkey], r["score"]),
                    fontsize=8, xytext=(4, 4), textcoords="offset points")
    if logx:
        ax.set_xscale("log")
    ax.set_xlabel(xlabel)
    ax.set_ylabel("pooled score (wins + 0.5 draws) / played")
    ax.set_title(f"Wave 1: {xlabel.split('(')[0].strip()} vs score "
                 "(green = newcomer seats, marker size = valid-decision rate)")
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT / fname, dpi=140)
    plt.close(fig)
    print(f"wrote {fname} ({len(seats)} seats)")


def pick_moment(table):
    """Best newcomer moment, else most surprising match overall."""
    def rank(m):
        outcome_rank = {"W": 2, "D": 1, "L": 0}.get(m["outcome"], 0)
        return (outcome_rank, m.get("army_max") or 0)
    best = None
    for seat, r in table.items():
        if seat not in NEWCOMERS:
            continue
        for m in r["matches"]:
            if m.get("verified") is not True:
                continue
            key = rank(m)
            if best is None or key > best[0]:
                best = (key, seat, m)
    if best:
        return best[1], best[2], "best newcomer moment"
    # Most surprising: lowest-validity seat's best verified result.
    by_valid = sorted(table.items(),
                      key=lambda kv: (kv[1].get("valid_decision_rate") is None,
                                      kv[1].get("valid_decision_rate") or 0))
    for seat, r in by_valid:
        cands = [m for m in r["matches"] if m.get("verified") is True]
        if cands:
            return seat, max(cands, key=rank), "most surprising match (lowest-validity seat)"
    return None, None, None


def obs_at(trace_path, target_tick):
    """Per-player obs nearest at-or-before target_tick, plus match meta."""
    per_player = {}
    meta = {}
    for line in Path(trace_path).read_text().splitlines():
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("type") == "match_start":
            meta["controllers"] = r.get("controllers", [])
            meta["factions"] = r.get("factions", [])
        elif r.get("type") == "decision" and r.get("tick", 0) <= target_tick:
            per_player[r["player"]] = r.get("obs") or {}
        elif r.get("type") == "match_end":
            meta["winner"] = r.get("winner")
            meta["final_hash_hex"] = r.get("final_hash_hex")
            meta["ticks"] = r.get("ticks")
    return per_player, meta


def render_frame(seat, match, why):
    batch = BATCHES / f"wide1-{seat}"
    trace = batch / f"{match['match_id']}.jsonl"
    if not trace.exists():
        print(f"frame: trace missing {trace}")
        return None
    target = match.get("first_attack_tick") or 4000
    per_player, meta = obs_at(trace, target)
    if not per_player:
        print("frame: no obs at target tick")
        return None
    any_obs = next(iter(per_player.values()))
    mp = any_obs.get("map", {"w": 72, "h": 72})
    W, H = mp.get("w", 72), mp.get("h", 72)
    colors = ["#1565c0", "#c62828"]
    fig, ax = plt.subplots(figsize=(9, 9))
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.set_aspect("equal")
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
            marker = {"worker": "o", "infantry": "^", "tank": "s"}.get(u.get("type"), "x")
            size = {"worker": 26, "infantry": 52, "tank": 90}.get(u.get("type"), 40)
            ax.scatter([u.get("x", 0)], [u.get("y", 0)], marker=marker, s=size,
                       c=col, edgecolors="k", linewidths=0.4, zorder=4)
    labels = []
    for c in meta.get("controllers", []):
        if c.get("type") == "scripted":
            labels.append("scripted:" + c.get("level", "?"))
        else:
            labels.append(c.get("profile") or c.get("model", "?"))
    ax.set_title(f"{why}: {match['match_id']}\n"
                 f"tick {target} (first attack) · outcome {match['outcome']} for {seat} · "
                 f"replay hash {meta.get('final_hash_hex')}\n"
                 f"P0={labels[0] if labels else '?'} (blue) vs P1={labels[1] if len(labels) > 1 else '?'} (red) · "
                 "○ worker △ infantry □ tank ★ HQ", fontsize=10)
    ax.grid(True, alpha=0.2)
    fig.tight_layout()
    out = OUT / "wide1-best-newcomer-frame.png"
    fig.savefig(out, dpi=140)
    plt.close(fig)
    print(f"wrote {out.name}: {match['match_id']} @ tick {target}")
    return out


def game_render_frame(seat, match, why):
    """True game-rendered frame via make_video.sh + ffmpeg frame grab.

    Renders a 4 s overview clip starting at the first-attack tick under
    Xvfb (Movie Maker needs a GL display), then extracts one frame.
    Returns the PNG path or None (caller falls back to the trace render).
    """
    import os
    batch = BATCHES / f"wide1-{seat}"
    replay = batch / "replays" / f"{match['match_id']}.replay.json"
    if not replay.exists():
        print(f"game frame: replay missing {replay}")
        return None
    start = match.get("first_attack_tick") or 4000
    mp4 = Path.home() / "wide1-frame-clip.mp4"
    out = OUT / "wide1-best-newcomer-frame.png"
    env = dict(os.environ)
    env["GODOT"] = str(Path.home() / "neon-brass-thor/tools/godot")
    env["DISPLAY"] = ":80"
    xvfb = subprocess.Popen(["Xvfb", ":80", "-screen", "0", "1600x900x24"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        import time as _t
        _t.sleep(2)
        cmd = ["bash", str(Path.home() / "neon-brass-thor/neon-brass/scripts/make_video.sh"),
               f"--replay={replay}", f"--start={start}", "--duration=4",
               "--intro=0", "--outro=0", "--cam=overview", "--hud=cinematic",
               "--res=1600x900", f"--out={mp4}", "--no-audio"]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=900, env=env)
        print(f"game frame: make_video exit {r.returncode} tail={(r.stdout or '')[-300:]} {(r.stderr or '')[-300:]}")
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
    """iPad-viewport (820x1180) dashboard shot via Xvfb + Firefox kiosk.

    Headless --screenshot races the page's data.json fetch; a real
    browser under Xvfb with a settle wait renders the tables. Scrolled
    to the end so the Wave 1 round (last) is in frame.
    """
    out = OUT / "wide1-dashboard-ipad.png"
    home = Path.home()
    shot = home / "wide1-dashboard-ipad.png"
    import os, time as _t
    env = dict(os.environ)
    env["DISPLAY"] = ":81"
    xvfb = subprocess.Popen(["Xvfb", ":81", "-screen", "0", "820x1180x24"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ff = None
    try:
        _t.sleep(2)
        ff = subprocess.Popen(
            ["firefox", f"--profile={home}/ff-wide1-profile", "--kiosk",
             "--window-size=820,1180", "http://127.0.0.1:8240/"],
            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        _t.sleep(14)
        subprocess.run(["xdotool", "key", "End"], env=env, timeout=15)
        _t.sleep(2)
        subprocess.run(["xdotool", "key", "End"], env=env, timeout=15)
        _t.sleep(2)
        r = subprocess.run(["gnome-screenshot", "-f", str(shot)],
                           env=env, capture_output=True, text=True, timeout=60)
        ok = shot.exists() and shot.stat().st_size > 20000
        print(f"dashboard screenshot: exit {r.returncode} ok={ok} "
              f"size={shot.stat().st_size if shot.exists() else 0}")
        if ok:
            import shutil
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
    data = load_standings()
    table = data["seats"]
    scatter(table, "lat_med_ms", "median decision latency (ms, log scale)",
            "wide1-latency-vs-score.png", logx=True)
    scatter(table, "valid_decision_rate", "valid-decision rate",
            "wide1-validity-vs-score.png")
    seat, match, why = pick_moment(table)
    frame = None
    frame_kind = None
    if seat and match:
        frame = game_render_frame(seat, match, why)
        frame_kind = "game-rendered (make_video.sh overview frame)" if frame else None
        if frame is None:
            frame = render_frame(seat, match, why)
            frame_kind = "trace-rendered (obs state; game render unavailable)" if frame else None
    shot = dashboard_screenshot()
    summary = {
        "latency_chart": "docs/wide/wide1-latency-vs-score.png",
        "validity_chart": "docs/wide/wide1-validity-vs-score.png",
        "frame": str(frame) if frame else None,
        "frame_kind": frame_kind,
        "frame_match": match["match_id"] if match else None,
        "frame_seat": seat, "frame_why": why,
        "dashboard_screenshot": str(shot) if shot else None,
        "correlations": data.get("correlations"),
    }
    (RESULTS / "wide1-highlights.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
