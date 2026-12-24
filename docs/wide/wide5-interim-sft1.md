# Wave 5 interim — sft1 coaching block (24/24 replay-verified, vs scripted:normal)

| cell | W-D-L | surv med | workers@4000 | mil train ok | army_max med | rej | valid | compliance |
|---|---|---|---|---|---|---|---|---|
| twin | 0-0-6 | 8556.5 | 11.0 | 5 (1/6) | 0 | 0.1316 | 0.793 | pseudo in standings |
| mil | 0-0-6 | 8222.5 | 10.0 | 14 (1/6) | 0 | 0.1153 | 0.845 | 0.278 |
| eco | 0-0-6 | 8029.5 | 12.5 | 5 (1/6) | 0 | 0.1108 | 0.846 | 1.0 |
| comb | 0-0-6 | 8179.5 | 10.5 | 0 (0/6) | 0 | 0.1048 | 0.847 | 1.0 |

Sharpest test answer so far: coach orders do NOT supply military conversion
to wide4-gemma3-sft1. Pre-registered mil gate (>=3/6 matches with military
train, army_max med >=3) failed cleanly: 1/6, army_max med 0 in every cell.
Coaching raised valid rate (0.79 -> 0.85) and lowered rejection, eco raised
workers@4000 +1.5, but survival fell in all coached cells. Eco/comb
compliance 1.0 is gather-dominated; twin pseudo-compliance in
results/wide5-standings.json is the baseline. v2f block running.
