import json, statistics, re, sys

rows = [json.loads(l) for l in open("probe-rows.jsonl")]

def med(xs):
    return statistics.median(xs) if xs else float("nan")

def p90(xs):
    if not xs:
        return float("nan")
    xs = sorted(xs)
    k = (len(xs) - 1) * 0.9
    f = int(k)
    c = min(f + 1, len(xs) - 1)
    return xs[f] + (xs[c] - xs[f]) * (k - f)

def gap(r):
    fts = [x for x in [r.get("ttft_ms"), r.get("ttft_think_ms")] if x is not None]
    if not fts or r.get("prompt_eval_ms") is None:
        return None
    return min(fts) - ((r.get("load_ms") or 0) + r["prompt_eval_ms"])

def filt(rs, cache):
    out = []
    for r in rs:
        if r.get("contaminated"):
            continue
        g = gap(r)
        if g is not None and g > 400:
            continue
        pe = r.get("prompt_eval_ms")
        pt = r.get("prompt_tokens")
        if cache == "rotate" and pe is not None and pe > 6000:
            continue
        if cache == "nonce" and pe and pt and (pt / pe * 1000) < 300:
            continue
        out.append(r)
    return out

def show(variant):
    print("==", variant)
    for level, cache in [("full", "rotate"), ("full", "nonce"), ("mid3k", "rotate"), ("min1k", "rotate")]:
        rs = [r for r in rows if r.get("variant") == variant and r.get("level") == level and r.get("cache") == cache]
        fs = filt(rs, cache)
        if not fs:
            print(level, cache, "raw", len(rs), "filt 0")
            continue
        pe = [r["prompt_eval_ms"] for r in fs]
        tt = [r["ttft_ms"] for r in fs if r.get("ttft_ms") is not None]
        dec = [r["eval_ms"] / r["completion_tokens"] for r in fs if r.get("eval_ms") and r.get("completion_tokens")]
        wall = [r["wall_ms"] for r in fs]
        pt = [r["prompt_tokens"] for r in fs]
        ct = [r["completion_tokens"] for r in fs]
        rate = [r["prompt_tokens"] / r["prompt_eval_ms"] * 1000 for r in fs if r.get("prompt_eval_ms")]
        ts0 = min(r["ts"] for r in fs)
        ts1 = max(r["ts"] for r in fs)
        er = sum(1 for r in fs if r.get("eval_runner"))
        tc = max((r.get("thinking_chars") or 0) for r in fs)
        print(f"{level} {cache} raw={len(rs)} n={len(fs)} ptok_med={med(pt):.1f} peval_med={med(pe):.1f} peval_p90={p90(pe):.1f} ttft_med={med(tt):.1f} dec_med={med(dec):.1f} wall_med={med(wall):.1f} ctok_med={med(ct):.1f} rate_med={med(rate):.1f} ms_per_tok={1000/med(rate):.2f} ts={ts0}..{ts1} evalrunner={er}/{len(fs)} thinkchars_max={tc}")
    tv = variant + "-thinkon"
    rs = [r for r in rows if r.get("variant") == tv]
    fs = filt(rs, "rotate")
    if fs:
        wall = [r["wall_ms"] for r in fs]
        pe = [r["prompt_eval_ms"] for r in fs]
        ev = [r["eval_ms"] for r in fs if r.get("eval_ms") is not None]
        dec = [r["eval_ms"] / r["completion_tokens"] for r in fs if r.get("eval_ms") and r.get("completion_tokens")]
        ct = [r["completion_tokens"] for r in fs]
        cap = sum(1 for c in ct if c >= 384)
        ts0 = min(r["ts"] for r in fs)
        ts1 = max(r["ts"] for r in fs)
        print(f"thinkon raw={len(rs)} n={len(fs)} ctok_med={med(ct):.1f} atcap={cap}/{len(ct)} wall_med={med(wall):.1f} wall_p90={p90(wall):.1f} peval_med={med(pe):.1f} eval_med={med(ev):.1f} dec_med={med(dec):.1f} ts={ts0}..{ts1}")

for v in ["c-fa-on-f16-ctx8k", "c-quant-q8_0", "c-quant-q5_k_m", "c-quant-q4_k_m"]:
    show(v)

# excluded-row detail for q4
print("== q4 excluded detail")
for level, cache in [("full", "rotate"), ("full", "nonce"), ("mid3k", "rotate"), ("min1k", "rotate")]:
    rs = [r for r in rows if r.get("variant") == "c-quant-q4_k_m" and r.get("level") == level and r.get("cache") == cache]
    fs = filt(rs, cache)
    ex = [r for r in rs if r not in fs]
    for r in ex:
        print(level, cache, "rep", r.get("rep"), "ts", r.get("ts"), "contam", r.get("contaminated"), "peval", r.get("prompt_eval_ms"), "gap", gap(r), "ctok", r.get("completion_tokens"))
