#!/usr/bin/env python3
"""Wave 4 LoRA SFT trainer v2 — prefix-cache (detached prompt) training.

Why: full-sequence training at seq ~5-6.8k blows up on the Thor stack
(measured: RSS 59-63GB, GPU util 0, box memory-thrash reboot 2026-12-23;
inference prefill of the same sequence is 1.58s / 10GB). The prompt is
~4,299 tokens of identical system text + ~600-2,500 tokens of state.
Route: cache the system-prefix KV once, per row clone it, prefill the
state suffix under no_grad, then forward/backward only the ~80 target
tokens attending to the detached cache. LoRA gradients flow through
every layer at target positions; prompt encoding is detached (truncated
gradient, recorded deviation). Measured 0.24s suffix prefill + ~0.25s
target fwd/bwd per row, 10.8GB.
Rendering replicates the Ollama gemma3 template exactly; token boundary
at the second <start_of_turn>user verified exact.
Match-aware ambient: pauses while any league match is live; portal
courtesy between epochs."""
import argparse, copy, json, math, subprocess, sys, time, urllib.request
from pathlib import Path
import torch
from transformers import AutoModelForImageTextToText, AutoTokenizer, get_cosine_schedule_with_warmup
from peft import LoraConfig, get_peft_model, PeftModel

SYS = Path.home() / "neon-brass-thor/system"
BASE = SYS / "wide4/base-bf16"

def match_live():
    return subprocess.run(["pgrep", "-f", r"cli_main\.gd -- --matc[h]="],
                          capture_output=True).returncode == 0

def portal_wait():
    for attempt in range(10):
        try:
            t0 = time.time()
            with urllib.request.urlopen("http://127.0.0.1:8190/", timeout=10) as r:
                r.read(64)
            dt = time.time() - t0
        except Exception as e:
            print(f"portal check failed ({e}); proceeding", flush=True)
            return
        if dt < 1.5:
            print(f"portal ok {dt:.2f}s", flush=True)
            return
        print(f"portal slow {dt:.2f}s; pausing 120s ({attempt+1}/10)", flush=True)
        time.sleep(120)

def prefix_str(system):
    return f"<start_of_turn>user\n{system}<end_of_turn>\n<start_of_turn>user\n"

def suffix_str(user):
    return f"{user}<end_of_turn>\n<start_of_turn>model\n"

def render_target(plan, calls):
    parts = [plan.strip()]
    for c in calls:
        args = {k: v for k, v in c.items() if k != "tool"}
        parts.append("<tool_call>" + json.dumps(
            {"name": c["tool"], "arguments": args}, ensure_ascii=False) + "</tool_call>")
    return "\n".join(parts) + "<end_of_turn>"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--init-adapter", default=None)
    ap.add_argument("--accum", type=int, default=8)
    a = ap.parse_args()
    while match_live():
        print("waiting: league match live", flush=True)
        time.sleep(30)
    portal_wait()
    tok = AutoTokenizer.from_pretrained(BASE)
    rows = []
    system0 = None
    for path in a.rows:
        for line in open(path):
            r = json.loads(line)
            if system0 is None:
                system0 = r["system"]
            assert r["system"] == system0, "rows must share one system prompt"
            suf = tok(suffix_str(r["user"]), add_special_tokens=False)["input_ids"]
            tgt = tok(render_target(r["plan"], r["calls"]),
                      add_special_tokens=False)["input_ids"]
            rows.append((suf, tgt))
    pre = tok(prefix_str(system0), add_special_tokens=True)["input_ids"]
    print(f"dataset: {len(rows)} rows, prefix {len(pre)} tok, "
          f"suffix med {sorted(len(s) for s,_ in rows)[len(rows)//2]} tok", flush=True)
    model = AutoModelForImageTextToText.from_pretrained(
        BASE, dtype=torch.bfloat16, device_map="cuda", attn_implementation="sdpa")
    model.config.use_cache = True
    if a.init_adapter:
        model = PeftModel.from_pretrained(model, a.init_adapter, is_trainable=True)
    else:
        cfg = LoraConfig(
            r=16, lora_alpha=32, lora_dropout=0.0, task_type="CAUSAL_LM",
            target_modules=r".*language_model.*\.(q_proj|k_proj|v_proj|o_proj|gate_proj|up_proj|down_proj)$")
        model = get_peft_model(model, cfg)
    model.print_trainable_parameters()
    core = model.base_model.model
    tm = core.model.language_model
    head = core.lm_head
    with torch.no_grad():
        base_past = tm(input_ids=torch.tensor([pre], device="cuda"),
                       use_cache=True).past_key_values
    print("system-prefix KV cached", flush=True)
    steps = math.ceil(len(rows) / a.accum) * a.epochs
    opt = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), lr=a.lr)
    sched = get_cosine_schedule_with_warmup(opt, int(0.03 * steps), steps)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    step = 0; t0 = time.time(); losses = []; paused_s = 0.0
    import random
    for epoch in range(a.epochs):
        if epoch > 0:
            portal_wait()
        order = list(range(len(rows)))
        random.Random(1234 + epoch).shuffle(order)
        for i, idx in enumerate(order):
            while match_live():
                print(f"paused at step {step}: league match live", flush=True)
                tp = time.time()
                while match_live():
                    time.sleep(20)
                time.sleep(5)
                paused_s += time.time() - tp
                print(f"resumed at step {step}", flush=True)
            suf, tgt = rows[idx]
            past = copy.deepcopy(base_past)
            with torch.no_grad():
                pos = torch.arange(len(pre), len(pre) + len(suf) - 1,
                                   device="cuda").unsqueeze(0)
                past = tm(input_ids=torch.tensor([suf[:-1]], device="cuda"),
                          past_key_values=past, position_ids=pos,
                          use_cache=True).past_key_values
            train_in = [suf[-1]] + tgt[:-1]
            pos = torch.arange(len(pre) + len(suf) - 1,
                               len(pre) + len(suf) - 1 + len(train_in),
                               device="cuda").unsqueeze(0)
            h = tm(input_ids=torch.tensor([train_in], device="cuda"),
                   past_key_values=past, position_ids=pos,
                   use_cache=False).last_hidden_state
            logits = head(h[0]).float()
            loss = torch.nn.functional.cross_entropy(
                logits, torch.tensor(tgt, device="cuda"))
            (loss / a.accum).backward()
            losses.append(loss.item())
            if (i + 1) % a.accum == 0 or i == len(order) - 1:
                torch.nn.utils.clip_grad_norm_(
                    (p for p in model.parameters() if p.requires_grad), 1.0)
                opt.step(); sched.step(); opt.zero_grad(); step += 1
                if step % 10 == 0:
                    print(f"epoch {epoch} step {step}/{steps} loss "
                          f"{sum(losses[-80:])/len(losses[-80:]):.4f} "
                          f"elapsed {time.time()-t0:.0f}s paused {paused_s:.0f}s",
                          flush=True)
                if step % 200 == 0:
                    model.save_pretrained(out / f"ckpt-{step}")
        model.save_pretrained(out / f"epoch{epoch+1}")
        print(f"epoch {epoch+1} done elapsed {time.time()-t0:.0f}s", flush=True)
    model.save_pretrained(out / "final")
    tok.save_pretrained(out / "final")
    meta = dict(rows=a.rows, epochs=a.epochs, lr=a.lr, r=16, alpha=32,
                accum=a.accum, steps=step, wall_s=round(time.time() - t0),
                paused_s=round(paused_s),
                final_loss=round(sum(losses[-80:]) / len(losses[-80:]), 4),
                init_adapter=a.init_adapter,
                method="prefix-cache detached-prompt LoRA (system KV cached)")
    (out / "train-meta.json").write_text(json.dumps(meta, indent=1))
    print("TRAIN-DONE", json.dumps(meta), flush=True)
    return 0

if __name__ == "__main__":
    sys.exit(main())
