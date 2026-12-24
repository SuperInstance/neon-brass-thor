import torch,time,copy,json
from pathlib import Path
from transformers import AutoModelForImageTextToText, AutoTokenizer
from peft import LoraConfig,get_peft_model
BASE=Path.home()/"neon-brass-thor/system/wide4/base-bf16"
SYS=Path.home()/"neon-brass-thor/system"
tok=AutoTokenizer.from_pretrained(BASE)
rows=[json.loads(l) for l in open(SYS/"wide4/sft-rows-iter1.jsonl")][:3]
def prefix_str(system): return f"<start_of_turn>user\n{system}<end_of_turn>\n<start_of_turn>user\n"
def suffix_str(user): return f"{user}<end_of_turn>\n<start_of_turn>model\n"
pre=tok(prefix_str(rows[0]["system"]),add_special_tokens=True)["input_ids"]
print("prefix len",len(pre),flush=True)
for r in rows:
    full=tok(prefix_str(r["system"])+suffix_str(r["user"]),add_special_tokens=True)["input_ids"]
    suf=tok(suffix_str(r["user"]),add_special_tokens=False)["input_ids"]
    print("boundary exact",full==pre+suf,len(full),len(suf),flush=True)
m=AutoModelForImageTextToText.from_pretrained(BASE,dtype=torch.bfloat16,device_map="cuda",attn_implementation="sdpa")
cfg=LoraConfig(r=16,lora_alpha=32,task_type="CAUSAL_LM",target_modules=r".*language_model.*\.(q_proj|k_proj|v_proj|o_proj|gate_proj|up_proj|down_proj)$")
m=get_peft_model(m,cfg); core=m.base_model.model; tm=core.model.language_model; head=core.lm_head
with torch.no_grad():
    base_past=tm(input_ids=torch.tensor([pre],device="cuda"),use_cache=True).past_key_values
print("base cache done",flush=True)
for trial,r in enumerate(rows):
    suf=tok(suffix_str(r["user"]),add_special_tokens=False)["input_ids"]
    target=torch.randint(100,200000,(1,80),device="cuda")
    torch.cuda.synchronize(); t0=time.time()
    past=copy.deepcopy(base_past)
    with torch.no_grad():
        pos=torch.arange(len(pre),len(pre)+len(suf),device="cuda").unsqueeze(0)
        out=tm(input_ids=torch.tensor([suf],device="cuda"),past_key_values=past,position_ids=pos,use_cache=True)
        past=out.past_key_values
    torch.cuda.synchronize(); print(f"trial{trial} clone+suffix prefill {time.time()-t0:.2f}s",flush=True)
    pos=torch.arange(len(pre)+len(suf),len(pre)+len(suf)+80,device="cuda").unsqueeze(0)
    h=tm(input_ids=target,past_key_values=past,position_ids=pos,use_cache=False).last_hidden_state
    loss=head(h[0]).float().mean(); loss.backward(); torch.cuda.synchronize()
    print(f"trial{trial} target+bwd done mem {torch.cuda.max_memory_allocated()/1e9:.1f}GB",flush=True)
    m.zero_grad(set_to_none=True)
