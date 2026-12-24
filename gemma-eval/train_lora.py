#!/usr/bin/env python3
"""LoRA correction fine-tune for the Gemma SFT checkpoint (Phase 2 step 7).
Plain PyTorch + PEFT (no trl). Trains on gemma-sft-rows.jsonl: league-format
messages -> PLAN + native tool calls, prompt tokens masked. Mirrors the
authors stage recipe: LoRA r32 alpha64, lr 5e-5, 1 epoch.
Gated: refuses to start while a league match is live; checkpoints per 100 steps."""
import json, math, os, subprocess, sys, time
from pathlib import Path
import torch
from torch.utils.data import Dataset
from transformers import AutoModelForCausalLM, AutoTokenizer, get_cosine_schedule_with_warmup
from peft import LoraConfig, get_peft_model

BASE = Path.home()/"neon-brass-thor/system/gemma-eval"
MODEL_DIR = BASE/"merged-bf16"
ROWS = BASE/"sft/gemma-sft-rows.jsonl"
TOOLS = json.loads((BASE/"halo-src/competition/neon_brass/halo_task/tools_v2.json").read_text())
OUT = BASE/"lora-out"
MAX_LEN = 8192
LR = 5e-5; EPOCHS = 1; MICRO_BS = 2; ACCUM = 4

def match_live():
    return subprocess.run(["pgrep","-f","cli_main.gd -- --match="],capture_output=True).returncode==0

def call_text(c):
    # Gemma4 native: <|tool_call>call:NAME{k:v}<tool_call|>; build via JSON-ish body
    def val(v):
        if isinstance(v,str): return "<|\"|>"+v+"<|\"|>"
        if isinstance(v,bool): return "true" if v else "false"
        if isinstance(v,(int,float)): return str(int(v) if float(v).is_integer() else v)
        if isinstance(v,list): return "["+",".join(val(x) for x in v)+"]"
        return json.dumps(v)
    args=",".join(f"{k}:{val(v)}" for k,v in c.items() if k!="tool")
    return f"<|tool_call>call:{c[chr(116)+chr(111)+chr(111)+chr(108)]}{{{args}}}<tool_call|>"

class Rows(Dataset):
    def __init__(self, tok):
        self.tok=tok; self.data=[]
        for line in open(ROWS):
            r=json.loads(line)
            prompt=tok.apply_chat_template(r["messages"], tools=TOOLS, tokenize=False, add_generation_prompt=True)
            target=(r["plan"].strip()+"\n"+"".join(call_text(c) for c in r["calls"])).strip()
            pids=tok(prompt, add_special_tokens=False)["input_ids"]
            tids=tok(target, add_special_tokens=False)["input_ids"]+[tok.eos_token_id]
            ids=(pids+tids)[:MAX_LEN]
            labels=([-100]*len(pids)+tids)[:MAX_LEN]
            if sum(1 for x in labels if x!=-100)<3: continue
            self.data.append((ids,labels))
        print(f"dataset: {len(self.data)} rows")
    def __len__(self): return len(self.data)
    def __getitem__(self,i): return self.data[i]

def collate(batch, pad_id):
    m=max(len(x[0]) for x in batch)
    input_ids=[]; labels=[]; attn=[]
    for ids,lab in batch:
        p=m-len(ids)
        input_ids.append(ids+[pad_id]*p); labels.append(lab+[-100]*p); attn.append([1]*len(ids)+[0]*p)
    return (torch.tensor(input_ids), torch.tensor(labels), torch.tensor(attn))

def main():
    if match_live():
        print("REFUSING: league match live"); return 2
    tok=AutoTokenizer.from_pretrained(MODEL_DIR)
    ds=Rows(tok)
    model=AutoModelForCausalLM.from_pretrained(MODEL_DIR, dtype=torch.bfloat16, device_map="cuda")
    model.config.use_cache=False
    cfg=LoraConfig(r=32, lora_alpha=64, lora_dropout=0.0, task_type="CAUSAL_LM",
                   target_modules=["q_proj","k_proj","v_proj","o_proj","gate_proj","up_proj","down_proj"])
    model=get_peft_model(model,cfg); model.print_trainable_parameters()
    steps=math.ceil(len(ds)/(MICRO_BS*ACCUM))*EPOCHS
    opt=torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), lr=LR)
    sched=get_cosine_schedule_with_warmup(opt, int(0.03*steps), steps)
    pad_id=tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id
    dl=torch.utils.data.DataLoader(ds,batch_size=MICRO_BS,shuffle=True,collate_fn=lambda b: collate(b,pad_id))
    OUT.mkdir(exist_ok=True); step=0; t0=time.time()
    for epoch in range(EPOCHS):
        for i,(ids,lab,attn) in enumerate(dl):
            ids,lab,attn=ids.cuda(),lab.cuda(),attn.cuda()
            out=model(input_ids=ids,attention_mask=attn,labels=lab)
            (out.loss/ACCUM).backward()
            if (i+1)%ACCUM==0 or i==len(dl)-1:
                torch.nn.utils.clip_grad_norm_((p for p in model.parameters() if p.requires_grad),1.0)
                opt.step(); sched.step(); opt.zero_grad(); step+=1
                if step%20==0: print(f"step {step}/{steps} loss {out.loss.item():.4f} elapsed {time.time()-t0:.0f}s",flush=True)
                if step%100==0: model.save_pretrained(OUT/f"ckpt-{step}")
    model.save_pretrained(OUT/"final"); tok.save_pretrained(OUT/"final")
    print(f"TRAIN-DONE steps={step} elapsed={time.time()-t0:.0f}s")
    return 0
if __name__=="__main__": sys.exit(main())
