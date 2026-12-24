#!/usr/bin/env python3
"""Wave 6 local HF acquisition. Doctrine: serial, smallest-first, courtesy
throttle (~21 Mb/s), sha256 hash-gate vs HF LFS oid before serving tree,
3 attempts/day/file then stop and say why. Total <40 GB.
Manifest: results/wide6local-acquisition.json (runner consumes verified)."""
import hashlib, json, subprocess, sys, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path
SYS=Path.home()/"neon-brass-thor/system"; RESULTS=SYS/"results"
DEST=Path.home()/"models/wide6local"; DEST.mkdir(parents=True,exist_ok=True)
MANIFEST=RESULTS/"wide6local-acquisition.json"; LOGF=RESULTS/"wide6local-acquire.log"
RATE="2621440"  # bytes/s ~21 Mb/s courtesy cap
MODELS=[
 {"slug":"functiongemma","profile":"wide6-functiongemma","alias":"functiongemma-270m-it",
  "repo":"ggml-org/functiongemma-270m-it-GGUF","file":"functiongemma-270m-it-q8_0.gguf",
  "why":"Google function-calling specialist 270M; tiny tool-call seat, SFT-friendly"},
 {"slug":"hermes14","profile":"wide6-hermes14","alias":"hermes-4-14b",
  "repo":"bartowski/NousResearch_Hermes-4-14B-GGUF","file":"NousResearch_Hermes-4-14B-Q4_K_M.gguf",
  "why":"Hermes-4 14B agent/tool-use tune on Qwen3-14B; SFT-friendly base class"},
 {"slug":"gptoss20","profile":"wide6-gptoss20","alias":"gpt-oss-20b",
  "repo":"ggml-org/gpt-oss-20b-GGUF","file":"gpt-oss-20b-MXFP4.gguf",
  "why":"OpenAI gpt-oss-20b, strong native tool use, MXFP4 fits Thor easily"},
 {"slug":"glm47flash","profile":"wide6-glm47flash","alias":"glm-4.7-flash",
  "repo":"unsloth/GLM-4.7-Flash-GGUF","file":"GLM-4.7-Flash-UD-Q4_K_XL.gguf",
  "why":"GLM-4.7-Flash 30B-A3B agent/coding MoE; biggest new local brain in budget"},
]
def now(): return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def log(m):
    line=f"{now()} {m}"; print(line,flush=True)
    with open(LOGF,"a") as f: f.write(line+"\n")
def load():
    if MANIFEST.exists():
        try: return json.loads(MANIFEST.read_text())
        except Exception: pass
    return {"models":[],"total_bytes":0,"updated_at":None}
def save(m):
    m["updated_at"]=now(); MANIFEST.write_text(json.dumps(m,indent=1))
def hf_meta(repo,file):
    req=urllib.request.Request(f"https://huggingface.co/api/models/{repo}?blobs=true",
                               headers={"User-Agent":"neon-brass-wide6-local"})
    d=json.load(urllib.request.urlopen(req,timeout=60))
    for s in d.get("siblings",[]):
        if s["rfilename"]==file:
            return s.get("size"),(s.get("lfs") or {}).get("sha256")
    return None,None
def sha256(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for chunk in iter(lambda:f.read(8<<20),b""): h.update(chunk)
    return h.hexdigest()
def main():
    man=load(); by={m["slug"]:m for m in man["models"]}
    for spec in MODELS:
        e=by.get(spec["slug"],{**spec,"status":"pending","attempts":[]})
        by[spec["slug"]]=e
    man["models"]=[by[s["slug"]] for s in MODELS]; save(man)
    total=0
    for spec in MODELS:  # already smallest-first
        e=by[spec["slug"]]
        if e.get("status")=="verified":
            total+=e.get("size") or 0; log(f"{spec['slug']} already verified"); continue
        size,oid=hf_meta(spec["repo"],spec["file"])
        e["size"]=size; e["sha256_expected"]=oid
        if not size or not oid:
            e["status"]="failed"; e["error"]="HF metadata missing size/lfs sha256"; save(man)
            log(f"{spec['slug']} FAILED metadata"); continue
        if total+size>40_000_000_000:
            e["status"]="failed"; e["error"]="would exceed 40GB acquisition budget"; save(man)
            log(f"{spec['slug']} SKIPPED budget"); continue
        dest=DEST/spec["file"]; part=DEST/(spec["file"]+".part")
        e["path"]=str(dest)
        today=datetime.now(timezone.utc).strftime("%Y-%m-%d")
        attempts_today=sum(1 for a in e["attempts"] if a["at"].startswith(today))
        ok=False
        while attempts_today<3 and not ok:
            attempts_today+=1
            att={"at":now(),"n":attempts_today}; e["attempts"].append(att); e["status"]="downloading"; save(man)
            url=f"https://huggingface.co/{spec['repo']}/resolve/main/{spec['file']}"
            log(f"{spec['slug']} download attempt {attempts_today} {size/1e9:.2f}GB rate<={RATE}B/s")
            t0=time.time()
            r=subprocess.run(["curl","-fL","--limit-rate",RATE,"-C","-","--retry","2",
                              "--retry-delay","30","-o",str(part),url],
                             capture_output=True,text=True,timeout=6*3600)
            att["seconds"]=round(time.time()-t0); att["curl_rc"]=r.returncode
            if r.returncode!=0:
                att["error"]=(r.stderr or "")[-300:]; save(man)
                log(f"{spec['slug']} curl rc={r.returncode}; partial kept {part.stat().st_size if part.exists() else 0}B")
                time.sleep(60); continue
            got=sha256(part); e["sha256_actual"]=got
            if got!=oid:
                att["error"]=f"sha256 mismatch got {got}"; save(man)
                log(f"{spec['slug']} HASH MISMATCH got={got} expected={oid}; quarantining")
                part.rename(DEST/(spec["file"]+".bad-"+today)); continue
            part.rename(dest); e["status"]="verified"; e["verified_at"]=now(); ok=True
            total+=size; save(man)
            log(f"{spec['slug']} VERIFIED sha256={got[:16]}... {size/1e9:.2f}GB in {att['seconds']}s")
        if not ok and e.get("status")!="verified":
            e["status"]="failed"
            e["error"]=e.get("error") or "3 attempts/day exhausted; stop per doctrine"
            save(man); log(f"{spec['slug']} FAILED: {e['error']}")
    man["total_bytes"]=sum(m.get("size") or 0 for m in man["models"] if m.get("status")=="verified")
    save(man); log(f"acquisition DONE verified_total={man['total_bytes']/1e9:.2f}GB")
    (RESULTS/"wide6local-acquire.done").write_text(now()+"\n")
if __name__=="__main__": main()
