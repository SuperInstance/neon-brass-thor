import torch,time
from pathlib import Path
from transformers import AutoModelForImageTextToText
BASE=Path.home()/"neon-brass-thor/system/wide4/base-bf16"
m=AutoModelForImageTextToText.from_pretrained(BASE,dtype=torch.bfloat16,device_map="cuda",attn_implementation="sdpa")
tm=m.model.language_model
print("attn impl",tm.config._attn_implementation,flush=True)
for L in (2048,4096,6144):
    ids=torch.randint(100,200000,(1,L),device="cuda")
    with torch.no_grad():
        torch.cuda.synchronize(); t0=time.time()
        h=tm(input_ids=ids).last_hidden_state
        torch.cuda.synchronize(); print(f"infer L{L} {time.time()-t0:.2f}s mem {torch.cuda.max_memory_allocated()/1e9:.1f}GB",flush=True)
