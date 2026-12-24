#!/usr/bin/env python3
"""Wave 4 LoRA SFT: base gemma3:4b (unsloth/gemma-3-4b-it bf16) on
rejection-filtered donor rows, text protocol. LoRA r16/alpha32 (PM-AR
effective-rank evidence), language-model modules only, prompt masked.
Rendering replicates the Ollama gemma3 template exactly:
  <bos><start_of_turn>user\\n{system}<end_of_turn>\\n
       <start_of_turn>user\\n{user}<end_of_turn>\\n<start_of_turn>model\\n
  {PLAN}\\n<tool_call>{...}</tool_call>...<end_of_turn>
Ambient GPU work: refuses while a league match is live; portal courtesy
check between epochs (pause while portal slow = Casey interactive)."""
import argparse, json, math, subprocess, sys, time, urllib.request
from pathlib import Path
import torch
from torch.utils.data import Dataset
from transformers import AutoModelForImageTextToText, AutoTokenizer, get_cosine_schedule_with_warmup
from peft import LoraConfig, get_peft_model, PeftModel

SYS = Path.home() / "neon-brass-thor/system"
BASE = SYS / "wide4/base-bf16"
MAX_LEN = 7168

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

def render_prompt(system, user):
    return (f"<start_of_turn>user\n{system}<end_of_turn>\n"
            f"<start_of_turn>user\n{user}<end_of_turn>\n"
            f"<start_of_turn>model\n")

def render_target(plan, calls):
    parts = [plan.strip()]
    for c in calls:
        args = {k: v for k, v in c.items() if k != "tool"}
        parts.append("<tool_call>" + json.dumps(
            {"name": c["tool"], "arguments": args}, ensure_ascii=False) + "</tool_call>")
    return "\n".join(parts) + "<end_of_turn>"

class Rows(Dataset):
    def __init__(self, tok, paths):
        self.data = []
        lens = []
        for path in paths:
            for line in open(path):
                r = json.loads(line)
                prompt = render_prompt(r["system"], r["user"])
                target = render_target(r["plan"], r["calls"])
                pids = tok(prompt, add_special_tokens=True)["input_ids"]  # adds <bos>
                tids = tok(target, add_special_tokens=False)["input_ids"]
                if len(pids) + len(tids) > MAX_LEN:
                    continue  # never train on a truncated target
                ids = pids + tids
                labels = [-100] * len(pids) + tids
                self.data.append((ids, labels))
                lens.append(len(ids))
        lens.sort()
        print(f"dataset: {len(self.data)} rows, len med {lens[len(lens)//2]} "
              f"p90 {lens[int(len(lens)*0.9)]} max {lens[-1]}", flush=True)
    def __len__(self):
        return len(self.data)
    def __getitem__(self, i):
        return self.data[i]

def collate(batch, pad_id):
    m = max(len(x[0]) for x in batch)
    input_ids, labels, attn = [], [], []
    for ids, lab in batch:
        p = m - len(ids)
        input_ids.append(ids + [pad_id] * p)
        labels.append(lab + [-100] * p)
        attn.append([1] * len(ids) + [0] * p)
    return torch.tensor(input_ids), torch.tensor(labels), torch.tensor(attn)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--init-adapter", default=None)
    ap.add_argument("--micro-bs", type=int, default=1)
    ap.add_argument("--accum", type=int, default=8)
    a = ap.parse_args()
    # Match-aware ambient training: harvest match-free gaps, pause while
    # any league match is live (decision latency feeds cost_ticks).
    while match_live():
        print("waiting: league match live", flush=True)
        time.sleep(30)
    portal_wait()
    tok = AutoTokenizer.from_pretrained(BASE)
    ds = Rows(tok, a.rows)
    model = AutoModelForImageTextToText.from_pretrained(
        BASE, dtype=torch.bfloat16, device_map="cuda", attn_implementation="sdpa")
    model.config.use_cache = False
    if a.init_adapter:
        model = PeftModel.from_pretrained(model, a.init_adapter, is_trainable=True)
    else:
        cfg = LoraConfig(
            r=16, lora_alpha=32, lora_dropout=0.0, task_type="CAUSAL_LM",
            target_modules=r".*language_model.*\.(q_proj|k_proj|v_proj|o_proj|gate_proj|up_proj|down_proj)$")
        model = get_peft_model(model, cfg)
    model.print_trainable_parameters()
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    model.enable_input_require_grads()
    # target-only logits: 262k vocab x 6k positions is the memory bomb;
    # only ~80 target positions/row carry loss.
    core = model.base_model.model  # Gemma3ForConditionalGeneration
    text_model = core.model.language_model
    lm_head = core.lm_head
    steps = math.ceil(len(ds) / (a.micro_bs * a.accum)) * a.epochs
    opt = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), lr=a.lr)
    sched = get_cosine_schedule_with_warmup(opt, int(0.03 * steps), steps)
    pad_id = tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    step = 0; t0 = time.time(); losses = []
    for epoch in range(a.epochs):
        if epoch > 0:
            portal_wait()
            if match_live():
                print("PAUSING 300s: league match live between epochs", flush=True)
                while match_live():
                    time.sleep(60)
        dl = torch.utils.data.DataLoader(
            ds, batch_size=a.micro_bs, shuffle=True,
            collate_fn=lambda b: collate(b, pad_id))
        for i, (ids, lab, attn) in enumerate(dl):
            while match_live():
                print(f"paused at step {step}: league match live", flush=True)
                while match_live():
                    time.sleep(20)
                time.sleep(5)
                print(f"resumed at step {step}", flush=True)
            ids, lab, attn = ids.cuda(), lab.cuda(), attn.cuda()
            hidden = text_model(input_ids=ids, attention_mask=attn).last_hidden_state
            shift_lab = lab[:, 1:]
            mask = shift_lab != -100
            sel = hidden[:, :-1][mask]
            logits = lm_head(sel).float()
            loss = torch.nn.functional.cross_entropy(logits, shift_lab[mask])
            (loss / a.accum).backward()
            losses.append(loss.item())
            if (i + 1) % a.accum == 0 or i == len(dl) - 1:
                torch.nn.utils.clip_grad_norm_(
                    (p for p in model.parameters() if p.requires_grad), 1.0)
                opt.step(); sched.step(); opt.zero_grad(); step += 1
                if step % 5 == 0:
                    print(f"epoch {epoch} step {step}/{steps} loss "
                          f"{sum(losses[-80:])/len(losses[-80:]):.4f} "
                          f"elapsed {time.time()-t0:.0f}s", flush=True)
                if step % 200 == 0:
                    model.save_pretrained(out / f"ckpt-{step}")
        model.save_pretrained(out / f"epoch{epoch+1}")
        print(f"epoch {epoch+1} done elapsed {time.time()-t0:.0f}s", flush=True)
    model.save_pretrained(out / "final")
    tok.save_pretrained(out / "final")
    meta = dict(rows=a.rows, epochs=a.epochs, lr=a.lr, r=16, alpha=32,
                micro_bs=a.micro_bs, accum=a.accum, steps=step,
                wall_s=round(time.time() - t0), final_loss=round(sum(losses[-80:]) / len(losses[-80:]), 4),
                init_adapter=a.init_adapter)
    (out / "train-meta.json").write_text(json.dumps(meta, indent=1))
    print("TRAIN-DONE", json.dumps(meta), flush=True)
    return 0

if __name__ == "__main__":
    sys.exit(main())
