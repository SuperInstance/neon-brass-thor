import torch,time,sys
from pathlib import Path
from transformers import AutoModelForImageTextToText
from peft import LoraConfig,get_peft_model
BASE=Path.home()/"neon-brass-thor/system/wide4/base-bf16"
ckpt = sys.argv[1]=="ckpt"
m=AutoModelForImageTextToText.from_pretrained(BASE,dtype=torch.bfloat16,device_map="cuda",attn_implementation="sdpa")
cfg=LoraConfig(r=16,lora_alpha=32,task_type="CAUSAL_LM",target_modules=r".*language_model.*\.(q_proj|k_proj|v_proj|o_proj|gate_proj|up_proj|down_proj)$")
t0=time.time(); m=get_peft_model(m,cfg); print("peft wrap",time.time()-t0,flush=True)
if ckpt:
    m.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant":False}); m.enable_input_require_grads()
core=m.base_model.model; tm=core.model.language_model; head=core.lm_head
for L in (512,6144,6144):
    ids=torch.randint(100,200000,(1,L),device="cuda")
    torch.cuda.synchronize(); t0=time.time()
    h=tm(input_ids=ids).last_hidden_state
    sel=h[0,-80:]; loss=head(sel).float().mean()
    torch.cuda.synchronize(); print(f"L{L} fwd {time.time()-t0:.2f}",flush=True)
    t0=time.time(); loss.backward(); torch.cuda.synchronize(); print(f"L{L} bwd {time.time()-t0:.2f} mem {torch.cuda.max_memory_allocated()/1e9:.1f}GB",flush=True)
    m.zero_grad(set_to_none=True)
