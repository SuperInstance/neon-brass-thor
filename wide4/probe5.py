import torch,time
from pathlib import Path
from transformers import AutoModelForImageTextToText
from peft import LoraConfig,get_peft_model
BASE=Path.home()/"neon-brass-thor/system/wide4/base-bf16"
m=AutoModelForImageTextToText.from_pretrained(BASE,dtype=torch.bfloat16,device_map="cuda",attn_implementation="sdpa")
cfg=LoraConfig(r=16,lora_alpha=32,task_type="CAUSAL_LM",target_modules=r".*language_model.*\.(q_proj|k_proj|v_proj|o_proj|gate_proj|up_proj|down_proj)$")
m=get_peft_model(m,cfg)
core=m.base_model.model; tm=core.model.language_model; head=core.lm_head
for trial in range(3):
    prompt=torch.randint(100,200000,(1,5800),device="cuda")
    target=torch.randint(100,200000,(1,80),device="cuda")
    torch.cuda.synchronize(); t0=time.time()
    with torch.no_grad():
        out=tm(input_ids=prompt,use_cache=True)
        past=out.past_key_values
    torch.cuda.synchronize(); print(f"trial{trial} prefill {time.time()-t0:.2f}s past={type(past).__name__}",flush=True)
    pos=torch.arange(5800,5880,device="cuda").unsqueeze(0)
    torch.cuda.synchronize(); t0=time.time()
    h=tm(input_ids=target,past_key_values=past,position_ids=pos,use_cache=False).last_hidden_state
    loss=head(h[0]).float().mean()
    torch.cuda.synchronize(); print(f"trial{trial} target fwd {time.time()-t0:.2f}s",flush=True)
    t0=time.time(); loss.backward(); torch.cuda.synchronize()
    print(f"trial{trial} bwd {time.time()-t0:.2f}s mem {torch.cuda.max_memory_allocated()/1e9:.1f}GB",flush=True)
    m.zero_grad(set_to_none=True)
