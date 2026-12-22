#!/usr/bin/env python3
"""Wave 2 profile generator (neon-brass-wide lane).

Generates one profile file per strategy cell into system/profiles/:
  Stage A/B cells: wide2-<model>-w<workers>-a<army>[-tank].md
    model in {v2f (ollama:neon-brass-gemma-v2f, think:false),
              qwen35 (ollama:qwen3.5:9b)}
    workers in {6,10,14}, army in {6,10,15}, mix infantry-only or tank-leaning
  Stage C define-bot doctrines (v2f think:false seat):
    wide2-bot-economy-max, wide2-bot-timing-attack, wide2-bot-harassment

Strategy text states the floor/timing/mix explicitly and stays under the
game's 600-char prompt cap. Run on the Thor from system/:
  python3 gen_profiles_wide2.py            # writes into ./profiles
Then validate every file with harness/profiles.py validate.
"""
from pathlib import Path

SYS = Path.home() / "neon-brass-thor/system"
PROFILES = SYS / "profiles"

MODELS = {
    "v2f": ("ollama:neon-brass-gemma-v2f", "think: false\n",
            "Gemma4 E2B SFT v2f c360 think:false"),
    "qwen35": ("ollama:qwen3.5:9b", "", "Qwen3.5 9B"),
}


def cell_text(w, a, tank):
    if tank:
        mix = ("Build a barracks early, a depot, then a factory as soon as "
               "you can afford it. Once it is up, at least half of your new "
               "army units must be tanks, the rest infantry. ")
    else:
        mix = ("Build a barracks early and a depot for population. Train "
               "infantry steadily. Do not build a factory and do not train "
               "tanks: infantry only. ")
    text = (
        f"Worker target: {w}. Train workers before army units until you have "
        f"{w} workers gathering brass, then stop training workers and spend "
        f"brass on your army. If workers die, replace them back up to {w}. "
        + mix +
        f"Keep your whole army together near your hq and defend if attacked. "
        f"Do not attack until your army has at least {a} units; as soon as it "
        f"reaches {a}, attack their hq with your whole army. Replace losses, "
        f"keep {w} workers, and keep training."
    )
    assert len(text) <= 600, (len(text), text)
    return text


BOTS = {
    "wide2-bot-economy-max": (
        "define-bot doctrine: economy-max (v2f think:false)",
        "Economy above everything. Train workers first until you have 16 "
        "workers gathering brass; only then build a barracks and a depot. "
        "Keep 16 workers at all times and replace any that die immediately. "
        "Then build a factory, train infantry and tanks steadily, and add a "
        "second barracks. Keep your army at your hq and defend. Attack their "
        "hq only when your army has at least 18 units, with everything. "
        "Never stop training workers back to 16 or army units."),
    "wide2-bot-timing-attack": (
        "define-bot doctrine: timing-attack (v2f think:false)",
        "Hit a timing. Keep exactly 8 workers gathering brass. Build a "
        "barracks immediately and a depot, then train infantry nonstop and "
        "nothing else: no factory, no tanks, no extra workers. The moment "
        "your army reaches 8 infantry, attack their hq with all of it and "
        "keep attacking. Behind the attack keep training infantry and send "
        "every new unit to their hq. If your army is wiped out, rebuild to 8 "
        "and attack again. Replace dead workers back to 8."),
    "wide2-bot-harassment": (
        "define-bot doctrine: harassment (v2f think:false)",
        "Harass their economy. Keep 10 workers gathering brass, build a "
        "barracks early and a depot, and train infantry steadily; no factory, "
        "no tanks. As soon as you have 4 infantry, send them to attack their "
        "workers and brass line, not their hq. Keep sending small groups of "
        "4-6 infantry at their workers whenever you have them, and pull back "
        "if a bigger army comes. Defend your own workers if attacked. Only "
        "attack their hq when your army has at least 12 units."),
}


def main():
    PROFILES.mkdir(parents=True, exist_ok=True)
    written = []
    for model, (mid, extra, mdesc) in MODELS.items():
        for w in (6, 10, 14):
            for a in (6, 10, 15):
                for tank in (False, True):
                    name = f"wide2-{model}-w{w}-a{a}" + ("-tank" if tank else "")
                    desc = (f"Wave 2 strategy cell: {mdesc}, worker target {w}, "
                            f"attack at army {a}, "
                            f"{'tank-leaning mix' if tank else 'infantry only'}.")
                    body = (f"---\nname: {name}\nmodel: {mid}\n{extra}"
                            f"description: {desc}\n---\n{cell_text(w, a, tank)}\n")
                    (PROFILES / f"{name}.md").write_text(body)
                    written.append(name)
    mid, extra, _ = MODELS["v2f"]
    for name, (desc, text) in BOTS.items():
        assert len(text) <= 600, (name, len(text))
        body = (f"---\nname: {name}\nmodel: {mid}\n{extra}"
                f"description: Wave 2 {desc}.\n---\n{text}\n")
        (PROFILES / f"{name}.md").write_text(body)
        written.append(name)
    print(f"wrote {len(written)} profiles")
    for n in written:
        print(n)


if __name__ == "__main__":
    main()
