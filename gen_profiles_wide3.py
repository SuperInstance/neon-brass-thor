#!/usr/bin/env python3
"""Wave 3 profile generator (neon-brass-wide lane).

One profile per (model, think-cap) cell into system/profiles/:
  wide3-<model>-cap<500|1000|2000|4000|uncapped>.md
  models: qwen35 (ollama:qwen3.5:9b, think absent = lite default false,
          Wave 1 serving), gemma (ollama:neon-brass-gemma = v2g q4_0,
          think: true explicit — the serving contrast), llama32
          (ollama:llama3.2:3b, think absent, Wave 1 serving).
Strategy text is the wide-balanced text verbatim for every cell: Wave 3
varies cap (and Gemma think), not prompt. Uncapped = max_think_ms 20000
(harness default, named explicitly).

Cap-500 note: the profile parser (game/ai/bot_profiles.gd
MAX_THINK_RANGE) floors max_think_ms at 1000, so cap500 profiles carry
no max_think_ms field; wide3_runner.py sets 500 in the generated
batch.json controller config (the value the controller actually reads)
and asserts it before running. All other caps are in the profile and
asserted the same way.

Run on the Thor from system/:  python3 gen_profiles_wide3.py
Then validate every file with harness/profiles.py validate.
"""
from pathlib import Path

SYS = Path.home() / "neon-brass-thor/system"
PROFILES = SYS / "profiles"

BALANCED = (
    "Play a balanced game. Keep 10 workers gathering brass, build a "
    "barracks early, a depot for population, then a factory. Train "
    "infantry steadily and add tanks once the factory is up. Keep your "
    "army together near your hq, defend if attacked, and attack their "
    "hq when your army has at least 10 units. Replace losses and keep "
    "training."
)
assert len(BALANCED) <= 600

MODELS = {
    "qwen35": ("ollama:qwen3.5:9b", "", "Qwen3.5 9B"),
    "gemma": ("ollama:neon-brass-gemma", "think: true\n",
              "Gemma4 E2B SFT v2g q4_0 think:true"),
    "llama32": ("ollama:llama3.2:3b", "", "Llama 3.2 3B"),
}
CAPS = [500, 1000, 2000, 4000, 20000]


def main():
    PROFILES.mkdir(parents=True, exist_ok=True)
    written = []
    for model, (ref, extra, label) in MODELS.items():
        for cap in CAPS:
            tag = "uncapped" if cap == 20000 else str(cap)
            name = f"wide3-{model}-cap{tag}"
            cap_line = "" if cap == 500 else f"max_think_ms: {cap}\n"
            cap_note = ("cap 500 set in batch config (parser floor 1000)"
                        if cap == 500 else
                        f"max_think_ms {cap}" + (" (uncapped default)"
                                                 if cap == 20000 else ""))
            text = (f"---\nname: {name}\nmodel: {ref}\n{extra}{cap_line}"
                    f"description: Wave 3 think-cap cell: {label}, "
                    f"{cap_note}, wide-balanced.\n---\n{BALANCED}\n")
            (PROFILES / f"{name}.md").write_text(text)
            written.append(name)
    print(f"wrote {len(written)} profiles: {written}")


if __name__ == "__main__":
    main()
