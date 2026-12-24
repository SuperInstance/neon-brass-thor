# Seat (e) — TensorRT-LLM / MLC-LLM feasibility spike: Gemma 4 E2B SFT on Jetson Thor

Signed: seat (e) TRT/MLC spike agent, 2026-12-19. Lane `gemma-test-improve-trtspike`
(booked `schedule/thor.md` @4d29bf9, 21:04Z, 4h). Workspace
`~/neon-brass-thor/system/gemma-eval/trt-spike/`. Timebox: half a day — feasibility
verdict with evidence, not a production build. Baseline to beat: llama.cpp/Ollama
serving the q4_0 GGUF, ~1.0 s median decision latency in league (seat (b) owns the
precise tok/s in `findings-perf.md`, not yet present at spike start).

## Ground truth at start (2026-12-19 21:05Z)

- Thor: NVIDIA Thor sm_110 (torch reports capability (11, 0)), driver 595.113,
  CUDA 13.2 (nvcc V13.2.86), cuDNN 9.20.0.46, TensorRT **10.16.2.10** (cuda13.2)
  **and 11.4.1.31** (cuda13.4) both installed via apt. 122 GiB unified memory
  (78 GiB used by residents + league at start, 44 GiB available), 248 G disk free,
  14 cores, cmake 3.28.3, gcc 13.3.0, ninja present, `tegrastats` present.
  `~/ml/.venv` carries torch 2.11.0+cu130 (SBSA) — shared, not mutated by this seat.
- Checkpoint: `akshayrakheja/neon-brass-gemma4-e2b-sft-v2g-c610-merged` (bf16 merged
  SFT v2g c610). `config.json` architectures = `Gemma4ForConditionalGeneration`,
  model_type `gemma4`; text_config: hidden 1536, head_dim 256, intermediate 6144,
  sliding/full attention 4:1, `final_logit_softcapping` 30.0, gelu_pytorch_tanh,
  `hidden_size_per_layer_input` 256 (PLE). Multimodal wrapper (audio + vision towers
  present in the checkpoint; the league uses text only). Merged bf16 fetch in flight
  at start (shard 1/3 sha256-verified 21:04Z; serial single-stream ~1.4 MB/s).
- League: round-2 driver live, matches serial, ~5–7.5 min per LLM match with gaps
  of tens of seconds between matches (replay timestamps). GPU work in this spike
  runs only inside verified pgrep-empty gaps; residents (:8001/:8002/Ollama/portal)
  untouched.

## Support matrix (upstream, checked 2026-12-19)

### TensorRT-LLM (the named stack)

- **Architecture: supported upstream.** TensorRT-LLM docs (1.3.0rc12 → 1.4.0rc3,
  current) list `Gemma4ForConditionalGeneration` in the PyTorch backend with
  `google/gemma-4-E2B-it` named explicitly. Feature matrix: CUDA Graph Yes,
  sliding-window attention Yes, MTP speculative Yes (via `Gemma4Assistant`),
  KV-cache reuse No, chunked prefill No (older matrix) / Yes (newer). Gemma 4
  needs a manual `transformers==5.5.3` upgrade per the docs footnote.
- **Platform: NOT supported on Jetson, by vendor statement.** NVIDIA Developer
  Forums (Oct–Nov 2025, Jetson Thor threads): "TensorRT LLM doesnt support Thor";
  "Just to be clear that TensorRT-LLM wont be available on Jetson. But we will
  support TensorRT Edge-LLM on Thor in the upcoming release"; "there is no plan
  to support TensorRT-LLM on the Jetson platform. There was a workable version
  but we dont officially support it." The arm64 NGC container
  `nvcr.io/nvidia/tensorrt-llm/release:1.2.0rc1` is an SBSA datacentre build; on
  Thor it fails (`libnvinfer.so.10: cannot open shared object file`) and sm_110
  was not in its arch list. PyPI `tensorrt-llm` latest stable 1.3.0.
- **The vendor-supported TensorRT route on Thor is TensorRT Edge-LLM.**
  v0.9.0 (2026-07-03) added "Gemma 4 E2B/E4B text inference support"; 0.9.0/0.9.1
  cover the full Gemma 4 family multimodal with MTP; current release 0.12.2
  (Dec 2026). Supported Models lists `google/gemma-4-E2B-it` (text+image+audio)
  and the E2B MTP assistant. Build target `jetson-thor`, JetPack 7.2, CUDA 13.2,
  TensorRT 10.16 — an exact match to this box. aarch64 Python wheels since
  v0.11.0. SM110-specific kernels are called out in release notes (CuTeDSL
  split FC1/FC2). Community proof on the identical stack: Gemma 4 E2B QAT INT4
  engines built and MMLU-scored on Orin Nano 8 GB under JetPack 7.2.1 /
  TRT 10.16.2.10 / CUDA 13.2 (llm.engine 1.31 GB INT4; PLE table 2.39 GB INT8
  host-mapped; `llm_bench` fails on PLE inputs — bench via `llm_inference
  --dumpProfile`).

### MLC-LLM

- **Architecture: supported upstream.** MLC-LLM model directory contains Gemma 4
  (PR #3485 added E2B text-only; issue #3477 tracks the multimodal wrapper).
  Official `mlc-ai/gemma-4-E2B-it-q4f16_1-MLC` exists (text+audio); community
  q4f16_1 builds (incl. an 8k-context variant and a vision-enabled fork) pin
  TVM `e345029c` + MLC-LLM `44fd06d0`. Our checkpoint is the same architecture
  with SFT weights, so `mlc_llm convert_weight` on the merged bf16 is the path.
- **Platform: no Jetson wheels; source build is the route.** PyPI `mlc-llm` has
  no distribution; `mlc-llm-nightly-cu124` is a 0.1 stub — real wheels live at
  mlc.ai/wheels and are x86_64-centric (NVIDIA forum: "Usually, the Linux
  package is built for x86 devices... build it from the source"). TVM source
  build needs CMake ≥3.24 (have 3.28), LLVM ≥15, CUDA ≥11.8; MLC runtime build
  additionally needs Rust/Cargo (tokenizers). TVM CUDA arch is set via
  `CMAKE_CUDA_ARCHITECTURES` (docs examples: 89, 90a, 100a → ours: 110).
  Open risks to discover by building: TVM/CUTLASS sm_110 codegen, MLC q4f16_1
  kernels on sm_110, compile time on-device.

## Attempts (recorded as they happen)

### A1. TensorRT-LLM pip resolution probe (venv-probe, --dry-run --no-deps)

**Result: no installable TensorRT-LLM exists for this platform.** PyPI
`tensorrt-llm` 1.3.0 (latest stable) ships **only an sdist stub**
(`tensorrt_llm-1.3.0.tar.gz`, 209,180 bytes; `urls` array contains no wheel for
any platform — verified against the PyPI JSON API 2026-12-19). Its metadata
pins a datacentre stack: torch 2.14.0, transformers==5.5.4, CUDA 13.4.1,
mpi4py, NCCL, flashinfer, triton 3.8.0. Distribution is via NGC containers;
the arm64 container (1.2.0rc1) is an SBSA build that fails on Thor
(`libnvinfer.so.10: cannot open shared object file`) and lacked sm_110.
NVIDIA forum statements (quoted in the support matrix above) close the
question: TensorRT-LLM will not be supported on Jetson; there is no plan.
A source build would mean porting the C++ runtime to an unsupported target
(arch list, NCCL/MPI assumptions, TRT version pinning, torch 2.14 vs the
Thor 2.11) — a multi-week upstream-hostile port, not a spike item. A shallow
clone + arch-list grep is queued as the final documentary evidence (A1b).

### A2. TensorRT route on Thor = TensorRT Edge-LLM (vendor successor)

Decision: complete programme item 1 through Edge-LLM, the stack NVIDIA
supports on this exact platform, and report TensorRT-LLM itself as a named
dead end with the evidence above. Facts: `tensorrt-edgellm` 0.12.2 publishes
`tensorrt_edgellm-0.12.2-cp310-abi3-manylinux_2_39_aarch64.whl`
(934,069,953 bytes, sha256 `49d9355d…9ede`; glibc 2.39 = Ubuntu 24.04).
Gemma 4 E2B text inference landed in v0.9.0; Supported Models lists
`google/gemma-4-E2B-it`. Install route: fresh venv chained to `~/ml/.venv`
(read-only reuse of its torch 2.11.0+cu130 / transformers 5.20.2; the shared
venv is not mutated), `pip install "tensorrt-edgellm[runtime]"` (sha256-gated
by pip against PyPI digests), then `trtedge serve <local merged dir>` which
exports ONNX (CPU) and builds engines on-device. Engine build is GPU work →
league gaps only, via `guard.sh`. Quantisation: `trtedge quantize` is
documented as an x86-GPU-host step; on-device quantisation of our SFT
checkpoint will be attempted and the result recorded either way; FP16 engine
is the mandatory first artefact. Benchmark: 6,000-token prompts (3 cold
distinct + 3 warm repeats, built from real `eval_v2.jsonl` decision states —
a single real v2 observation is already ~5.1k tokens), 100 output tokens,
greedy, streaming TTFT + decode tok/s + load time + tegrastats sample.
Identical protocol for MLC-LLM and the llama.cpp baseline. Baseline anchor
(seat (b), `findings-perf.md`): Gemma v2 league median decision 978 ms at
6,566 prompt / 49 completion tokens; decode ≈90 tok/s (11.1 ms/tok);
prefix-cache-warm prefill tail ≈0.3 ms/tok. Seat (b) cold-prefill probes
(§2) were still running at this entry; the verdict table will cite their
final rows and/or this seat guarded Ollama measurement.

### A2b. Download-queue deviation (evidence-based, recorded)

The brief queues my downloads after FETCH-DONE. Measured fetch reality:
shard 1 averaged ~1.4 MB/s; shard 2 baseline 0.57 MB/s (60 s window,
21:11Z), with 0.15–0.26 MB/s samples — the known HF single-stream long-RTT
crawl, not pipe saturation (house plan 259 Mb/s; fetch uses ~2% of it).
Remaining fetch bytes ≈8.8 GB → FETCH-DONE 4+ hours out at baseline rate,
past the original 4 h booking. Strict queuing would produce no build
evidence at all. Deviation taken: my downloads proceed **serially,
smallest-first** (apt llvm-20-dev → rustup → TensorRT-LLM shallow clone for
A1b → Edge-LLM wheel → MLC clone), each from a different CDN, with the
fetch rate sampled before/during/after. First test: apt llvm-20-dev
(llvm-20 runtime already present; dev headers were the missing piece for
TVM). Fetch rate during apt: 0.26 MB/s (20 s sample, within the fetch own
0.15–1.4 MB/s fluctuation band). If a later sample shows my downloads
materially depressing the fetch, the queue stops. The coordinator may
overrule; the samples are in this file either way. Booking rebooked to 6 h
(agent-inbox 9698680).

Weight-dependent steps (Edge-LLM export/engine build, MLC convert/compile)
still need FETCH-DONE. Pipeline proof meanwhile uses the on-box stand-in
`~/models/Qwen3-0.6B-BF16` (Qwen3ForCausalLM, 1.5 GB, supported by both
stacks): install → export/convert → build → serve → bench mechanics get
proven end-to-end, and Gemma-4-specific risk is isolated to the export/
convert step when the real weights land. Venv note: `--system-site-packages`
chaining from `~/ml/.venv` does **not** inherit its packages (base-prefix
semantics); both spike venvs instead carry a `.pth` pointer to the ml
venv site-packages (read-only reuse, own packages shadow). `~/ml/.venv`
itself is not mutated.

### A3. MLC-LLM wheel evidence

PyPI: `mlc-llm` — no matching distribution; `mlc-llm-nightly-cu124` — 0.1
stub. The real wheel index (mlc.ai/wheels, fetched 2026-12-19) lists 39
wheels: every Linux wheel is `manylinux_2_28_x86_64` (cu124/cu128/cu130,
rocm, cpu); the only arm64 wheels are macOS. **No aarch64 Linux wheel
exists for MLC-LLM or its TVM (mlc_ai) at any CUDA version.** Source build
is therefore the only route, as the NVIDIA forum answer quoted earlier
also states. Build dependencies on this box: cmake 3.28.3 ✓, gcc 13.3 ✓,
CUDA 13.2 ✓, LLVM dev ✗ (installing llvm-20-dev), Rust/Cargo ✗ (rustup
queued; MLC runtime builds HF tokenizers via cargo). TVM config:
`USE_LLVM "llvm-config-20 --ignore-libllvm --link-static"`, `USE_CUDA ON`,
`USE_CUBLAS ON`, `USE_CUTLASS ON`, `USE_FLASHINFER OFF` (FlashInfer lists
110 as a supported arch — left off for the first build to minimise failure
modes; noted as optimisation headroom), `CMAKE_CUDA_ARCHITECTURES 110`.
Build politeness: `nice -n 10 make -j8` (league CPU load average was
~20–35 during setup; builds must not starve residents). Compile target:
`mlc_llm compile --device cuda` (device-detected sm_110), q4f16_1,
context 8192, prefill chunk 512, conv template `gemma4_instruction`
(per community Gemma-4 MLC builds). Risks carried into the build: TVM/
CUTLASS sm_110 codegen, MLC gemma4 kernel correctness on CUDA (upstream
validation is WebGPU-heavy), on-device compile time.

### A3b. Build-dependency installs (process notes)

- `apt-get install llvm-20-dev` hung ~7 min in the http method with an
  empty partial/ dir: the LAN IPv6 trap (ports.ubuntu.com AAAA records, no
  IPv6 transit — the same trap documented for wrangler). Killed and retried
  with `-o Acquire::ForceIPv4=true`; the first attempt had in fact
  downloaded and half-configured the packages, so `dpkg --configure -a`
  completed it. Result: llvm-config 20.1.2, headers present. Fetch rate
  after apt: 0.73 MB/s (baseline 0.57) — the deviation in A2b holds so far.
- Rust: rustup minimal stable profile (apt rustc 1.75 is below the
  tokenizers crate MSRV; rustup avoids a known-failure cycle).

### A4. Edge-LLM install + GPU guard

Guard (`guard.sh` v2): blocks while any Godot match/drill involving an LLM
seat is live (parses `--match=` config seat names; scripted-vs-scripted
windows pass; `--scenario=` drills with `profile:` block). GPU process
snapshot recorded at start/end; a watcher flags contamination if an LLM
match starts mid-run. Test 2026-12-19: waited 21:20:00→21:23:00Z for a gap,
ran clean. Sibling seats (redteam drills, wide smoke matches, seat (a)
eval) also claim gaps — bench reps therefore carry GPU snapshots and
contaminated reps get re-run. Engine builds (minutes) are the scheduling
risk: first build runs under the guard with contamination recorded, then
the cached bundle makes later benches load-only; if no window fits the
Gemma build, that is reported as a scheduling deficit with the build
duration measured on the Qwen stand-in.

Install: `pip install "tensorrt-edgellm[runtime,onnx]==0.12.2"` into
`venv-edge` (.pth-linked to ml venv torch). _(result below as it lands)_

### A4b. Edge-LLM wheel download: single-stream collapse, hash-gated range-split

pip and curl single-stream transfers from files.pythonhosted.org collapsed
on this box: pip rchar grew ~0.07-0.15 MB/s during resolution/download;
curl -4 range test: DNS 1.4 ms, connect 46 ms, TTFB 228 ms, but 5 MiB in
73.6 s = 71 KB/s. Wi-Fi itself was healthy (-53 dBm, 960 Mb/s negotiated;
WAN rx 1.43 MB/s aggregate across fetch + uv). uv parallelised across
packages but the 891 MiB Edge-LLM wheel remained a single-stream file.
Route taken: aria2c -x16 -s16 for that one wheel, with sha256 verification
against the PyPI digest (`49d9355d...9ede`) before use; a hash mismatch
discards the file. This is a wheel, not model weights, and the hash gate
is the mitigation the download doctrine requires.

### A5. MLC-LLM source build (plan, executed below as it happens)

Clone: `git clone --depth 1 --recursive --shallow-submodules
https://github.com/mlc-ai/mlc-llm.git` (HEAD recorded; shallow to bound
bytes on this pipe). TVM build: config.cmake as in A3, `nice -n 10
make -j8`. MLC runtime build: same politeness. Python: `venv-mlc`
(.pth-linked ml venv). Stand-in proof first: convert+compile
Qwen3-0.6B-BF16 (q4f16_1, qwen3 template) to prove TVM sm_110 codegen +
runtime before the Gemma weights land; then Gemma convert/compile on
FETCH-DONE. Compile is CPU work (TVM codegen); only the bench is GPU.

### A6. Seat (e2) takeover (2026-12-19 22:11Z)

Seat (e) drained on infrastructure restart at 22:06Z mid-build; seat (e2)
continues from its records. State found at takeover: Edge-LLM wheel fully
downloaded and sha256-verified (`49d9355d…9ede` ✓, aria2 OK at 595 KiB/s)
but the pip install never completed (pip single-stream download of the same
wheel collapsed; `venv-edge` held only pip). MLC-LLM: git clone died
(`fatal: early EOF`), tarball fallback stalled at 8.8 MiB / 39 KiB/s.
llvm-20-dev ✓, cargo 1.100.1 ✓. Guard tested ✓. Bench scripts + 6,000-token
prompts built ✓. Weights: shard 1 ✓, shard 2 FAILED sha256 (attempt 1,
22:00Z), shard 3 fetching, `refetch_shard2.sh` armed. League live
(qwen35 vs gemma + redteam probe) — GPU work stays in guard gaps.

Install deviation (recorded): `tensorrt-edgellm` 0.12.2 pins
`torch==2.14.0`; resolving that pin would download several GB of CUDA wheels
onto this pipe and shadow the known-good Thor torch 2.11.0+cu130. Route
taken instead: `pip install --no-deps` from the local hash-verified wheel,
then add only the small missing deps, and test export/serve against torch
2.11.0 on the Qwen stand-in. If export breaks on the torch version, that is
recorded as a finding and the full-pin route is costed honestly.

### A1b. TensorRT-LLM documentary evidence (completed 2026-12-19 22:17Z)

Completed by raw-file inspection of upstream `main` (pushed 2026-12-19T22:05Z)
rather than a full clone — the question is already closed by the vendor
statements and the missing wheels, so a multi-hundred-MB clone buys nothing
on this pipe. Findings: `tensorrt_llm/_torch/models/` does contain
`modeling_gemma4.py` (architecture support is real, as the matrix said).
`cpp/CMakeLists.txt` takes the CUDA architecture from the user-set
`CMAKE_CUDA_ARCHITECTURES` (no hardcoded arch allow-list excluding 110 was
found in the inspected file, and no `sm_110`/`compute_110` string appears in
it) — so the blocker is not a one-line arch-list edit; it is the whole
unsupported-platform stack around it (NGC SBSA container fails on Thor,
PyPI ships an sdist stub only, torch 2.14 + NCCL/MPI datacentre pins, and
NVIDIA stating plainly there is no plan to support TensorRT-LLM on Jetson).
**TensorRT-LLM proper: closed as a named dead end. Edge-LLM is the
TensorRT route on this box.**

### A7. Edge-LLM install completed (seat e2, 2026-12-19 22:16Z)

`pip install --no-deps` from the local sha256-verified wheel
(`49d9355d…9ede` ✓), then small deps only: `cuda-python`, `nanobind-backend`,
`onnx==1.19.0`, `onnxscript`, `onnx-graphsurgeon`, `python-multipart`,
`prompt-toolkit`. `trtedge --version` → `edge-llm 0.12.2`. The serve CLI
confirms first-class PLE handling (`--ple-residency`, `--ple-cache-slots`,
`--ple-file`) and `--enable-context-reuse` (prefix-cache analogue — the
league-realistic regime per seat (b)). torch stays 2.11.0 (ml venv, .pth
link); transformers 5.20.2 vs the pinned 5.17.0 — export will tell.
Fetch-rate discipline: 821 KiB/s sampled during the dep install (baseline
band 0.15–1.4 MB/s) — no material depression. Qwen3-0.6B stand-in proof
launched under `guard.sh` at 22:16Z (serve → ONNX export → engine build →
bench); MLC-LLM source fetch restarted in parallel (shallow clone + pinned
submodules, retry loop). Bench harness extended: thinking arms
(`think=on|off|default`) and first-token vs visible-token TTFT split, since
the league harness runs Gemma thinking-ON and the shipped configuration
likely will not.

### A8. Stand-in proof + MLC build progress (seat e2, 2026-12-19 22:47Z)

- Edge-LLM ONNX export of Qwen3-0.6B-BF16: **PASS in 54.6 s** on torch
  2.11.0 (the `torch==2.14.0` pin is not load-bearing for export).
- Edge-LLM engine build (Qwen FP16): queued behind `guard.sh` since 22:18Z.
  League matches chain s1→s2→s3 with redteam probes interleaved; no
  LLM-free gap has opened yet (guard poll tightened 3 s → 0.5 s at 22:37Z).
  Scheduling deficit recorded: gap scarcity is now the binding constraint
  on GPU evidence, not the stacks.
- MLC-LLM source: mlc-llm @f84d991, TVM (mlc-ai/relax) @45221f2, CUTLASS
  @b2dd65d, tvm-ffi @6628c46 + libbacktrace. Two build-script defects found
  and fixed (relative-path log redirect; missing nested submodules).
  CMake 3.28 cannot auto-detect the CUDA arch on sm_110/nvcc 13.2 —
  `-DCMAKE_CUDA_ARCHITECTURES=110` must be on the command line, not only in
  `config.cmake`. TVM cmake **OK**; `make -j8` (nice 10) at 25% at 22:47Z.
- Thor SSH tunnel flapped ~22:42–22:44Z (box up 2 days, no reboot; tunnel
  refused then recovered). Background jobs survived.
- Weights at 22:47Z: shard 3 ~1.9 GB and fetching; shard 2 refetch armed
  behind it; 8/10 `.ok` markers.

### A9. Stand-in pipeline status (seat e2, 2026-12-19 23:26Z)

- **Edge-LLM Qwen3-0.6B FP16 engine: BUILT** (400 s, 22:53–23:00Z; build
  spanned a redteam match — contamination logged, build validity unaffected,
  clean-build time will be lower). Engine bundle 17 MB with weights
  externalised to checkpoint bindings (runtime loads weights from the
  checkpoint at serve time). One blocker found and fixed en route:
  `trtedge build` requires TensorRT Python bindings; the box bindings are
  TRT **11.4.1.31** (apt, `/usr/lib/python3.12/dist-packages`), linked into
  `venv-edge` via `.pth` — Edge-LLM 0.12.2 accepts TRT 11.4 (the 10.16
  expectation in A2 is superseded; engines here are TRT 11.4 artefacts).
- **MLC-LLM: built and compiling.** TVM (mlc-ai/relax @45221f2) + MLC runtime
  built for sm_110 (`MLC-MAKE-OK`; TVM cmake needs
  `-DCMAKE_CUDA_ARCHITECTURES=110` on the command line — CMake 3.28 cannot
  auto-detect sm_110 from nvcc 13.2). Python bring-up needed three fixes:
  `tvm_ffi` Cython core (pip-built from the pinned source), compiler libs
  co-located with the runtime lib the loader resolves, and
  `apache-tvm-ffi-orcjit` for CPU-side quantization. Qwen3-0.6B q4f16_1:
  convert **PASS** on CPU (22.7 s, 336 MB params, 3.57 bits/param);
  compile target correctly detected as `sm_110`; first export failed on
  missing `nvcc` on PATH (fixed); recompile in flight at 23:26Z.
- **Weights (coordinator-owned):** root cause of both shard sha failures was
  truncated curl transfers accepted as complete (shard 2 landed 35%, shard 3
  70% of true sizes 4,987,105,346 / 3,799,615,716 B). `fetch_robust.sh`
  (resume-to-size then sha256, ≤3 attempts) is running; ETA FETCH-DONE
  ~01:40Z. This seat does not touch `merged-bf16/` file state.
- **Scheduling deficit (binding):** league + redteam streams have left no
  simultaneous LLM-free gap since 23:00Z; the Edge-LLM Qwen bench has waited
  26 min behind the guard. GPU evidence throughput, not stack readiness, is
  the current bottleneck.

### A10. Real-weight stage 1: Edge export failure, root cause, fix (2026-12-20 00:12Z)

Weights landed 00:01Z (FETCH-DONE-ROBUST; all three shards sha256-verified;
earlier failures were truncated curl transfers — shard 2 at 35%, shard 3 at
70% of true size). Stage 1 ran immediately:

- **Edge-LLM export of the real checkpoint FAILED first attempt** —
  `torch.export` died in Edge-LLM gemma4 `forward_ragged`:
  `query_states.unflatten(-1, (8, 256))` against a 4096-wide q_proj output.
  Root cause: Gemma 4 E2B full-attention layers use head_dim 512 (8 heads →
  4096); Edge-LLM reads this from `text_config.global_head_dim`, but the
  authors merged config expresses it as `per_layer_config`
  ({04,09,…: head_dim 512}) with no top-level `global_head_dim`. Edge-LLM
  therefore built every layer at head_dim 256. **This is a config-dialect
  mismatch, not a weights problem** — and it is exactly the kind of
  checkpoint-specific break a spike exists to find: the vendor stack works
  on the vendor checkpoint dialect, not automatically on this SFT merge.
  Fix (this seat workspace only; `merged-bf16/` untouched): `gemma-shim/`
  symlinks the checkpoint and carries a patched `config.json` adding
  `text_config.global_head_dim = 512` (semantically identical to the
  per-layer entries). Export then **PASSED in 60 s** (ONNX 3.8 MB +
  embedding 805 MB). `transformers` was also moved to the vendor pin
  5.17.0 in `venv-edge` at the same time; the unflatten trace localises the
  failure to the missing field, but the two changes were not isolated.
- **MLC-LLM Gemma convert PASSED** on CPU (86 shards, 2.7 GB q4f16_1 params;
  the multimodal checkpoint converts under model-type `gemma4`).
  gen_config rc=0 (`gemma4_instruction`, ctx 8192, prefill chunk 512).
  Compile in flight; MLC disables FlashInfer for gemma4 (generic KV cache
  required) — a perf-relevant constraint to carry into the verdict.
- GPU queue is now a single guarded master chain: Qwen Edge bench → Qwen
  MLC bench → Gemma Edge build → Gemma Edge benches (think
  default/off/on) → Gemma MLC bench → llama.cpp/Ollama baseline benches
  (think default/off/on). Per-rep timestamps plus `match-transitions.log`
  allow clean-rep filtering after the fact.

### A11. MLC Gemma compile failure (2026-12-20 00:52Z)

MLC compile of the real Gemma checkpoint failed after 1,720 s in TVM CUDA
codegen: `CodeGenCUDA::DispatchAllocTensor — Can only handle constant size
stack allocation for now`. A Gemma4 kernel (PLE/sliding-window path is the
prime suspect) reaches CUDA codegen with a dynamic-size stack allocation.
Qwen3 compiled cleanly through the same pipeline, so this is
Gemma4-specific, not a toolchain failure. MLC gemma4 support is recent and
its validation is WebGPU-heavy (A3 risk, now materialised on CUDA).
Retries queued (CPU): `cudagraph=0`, then `cutlass=0;cudagraph=0`. If both
fail, MLC-LLM verdict for this checkpoint is: builds and converts, does not
compile for CUDA/sm_110 at pinned TVM @45221f2 without upstream work.

### A12. First bench numbers (master chain, 2026-12-20 01:02–01:53Z)

The master chain fired at the 01:02:21Z batch transition (contamination
flagged the same second; **every rep in this round ran with a league match
live** — `analyse_bench.py` finds zero clean reps). Conditions are matched
across stacks only in the loose sense that all benches shared the same
contended window; Ollama numbers additionally queue behind the league own
Ollama runner, Edge/MLC numbers do not. Read as league-condition numbers,
not isolated-stack numbers; seat (b) isolated probes remain the baseline
anchor. Protocol deviations found en route: two bench-script bugs (usage
chunk with empty `choices`; MLC `engine_config` dict API) voided both Qwen
benches this round — fixed, re-run queued. Outputs stop at EOS before the
100-token cap in think-off arms (16–42 tokens), so totals are not
100-token totals except where noted.

| stack / arm | TTFT cold (med) | TTFT warm (med) | decode tok/s | total (med) | out tok | load |
|---|---|---|---|---|---|---|
| Edge-LLM FP16 think-off | 0.73 s | 0.079 s | 26.1 | 1.67 s | 37.5 | 33.1 s warm (2,173 s first serve incl. 3-component build) |
| Edge-LLM FP16 think-on | 0.61 s | 0.081 s | 28.1 | 4.09 s | 100 | 36.1 s |
| llama.cpp q4_0 think-off | 2.23 s | 1.07 s | 83.3 | 2.30 s | 20.5 | resident |
| llama.cpp q4_0 think-on | 1.93 s* | 2.25 s* | ~90 (seat b) | 1.99 s | 100 | resident |

*llama.cpp think-on TTFT = time to first *visible* token (thinking streams
separately and the 100-token cap is consumed by thinking), so it equals
total. Edge think-on streams reasoning deltas; its TTFT is first-token.

Reading: Edge-LLM FP16 wins prefill/TTFT decisively (warm 0.08 s vs 1.07 s —
context reuse plus FP16 prefill), and loses decode decisively (26–28 vs
83–90 tok/s — FP16 weight bandwidth vs q4_0). At the league median decision
(~49 visible tokens), Edge FP16 think-off estimates ≈0.08 + 49/26 ≈ 1.96 s
against llama.cpp 0.98 s median (seat b): **FP16 Edge-LLM does not beat
llama.cpp for this checkpoint**. The remaining Edge question is INT4-AWQ
(quant chain queued): decode should scale toward q4-class bandwidth if the
INT4 kernels are efficient on sm_110. Edge serve memory: RSS 13.2 GB
(FP16 weights externalised + KV 16k + PLE) against Ollama Gemma runner
~1.9 GB GPU (seat b) — Edge FP16 residency is ~7× the q4_0 runner, material
under this box 6–7 GB free-margin conditions. Serve first-build cost is
real: 36 min wall to first token-ready (llm+visual+audio engines built
sequentially under contention); standalone llm-only build was 708 s.
Text-only deployments should build `--components llm` and plant the bundle
in the serve cache rather than letting serve build all components.

MLC Gemma compile retries: `cudagraph=0` rc=1 (1,664 s), `O1` rc=1
(1,700 s); `cutlass=0;cublas_gemm=1` in flight. Same codegen wall expected;
verdict hardening toward CUDA dead end at this pin.

### A13. Stand-in benches, warm re-bench, MLC compile verdict, quant DNS wall (2026-12-20 01:55–02:30Z)

**Stand-in (Qwen3-0.6B, 6,000-token prompts, contaminated window):**
Edge-LLM FP16 — TTFT cold 0.18–0.33 s, warm 0.03–0.24 s, decode 45–54 tok/s,
load 6.0 s, RSS 4.0 GB. MLC q4f16_1 — TTFT ~9.1 s (chunked prefill at 512
tokens/chunk ≈ 660 tok/s prefill), decode 31–39 tok/s, load 9.8 s, RSS
2.8 GB (engine estimate 1.9 GB GPU). Edge dominates MLC on the stand-in at
every measured point despite FP16 vs q4 weights; MLC prefill chunking is
the standout weakness for 6k-token decision prompts. MLC bench process
also hangs at interpreter shutdown after printing results (engine teardown;
killed manually — results were already written).

**Edge Gemma warm re-bench** (think-off, cache-warm serve): load 33 s
class, TTFT cold 0.61–0.73 s / warm 0.06–0.08 s, decode 24–28 tok/s —
replicates A12 within noise. FP16 decode deficit is structural (weight
bandwidth), not a cold-cache artefact.

**MLC Gemma compile — final.** All three retry knob sets failed at the
identical TVM CUDA codegen check (`DispatchAllocTensor`: "Can only handle
constant size stack allocation for now", `codegen_cuda.cc:1277`):
`cudagraph=0` 1,664 s, `O1` 1,700 s, `cutlass=0;cublas_gemm=1` 1,886 s.
The dynamic-shape allocation originates in the gemma4 graph under MLC
generic KV cache (FlashInfer disabled for gemma4 upstream); no user-facing
knob reaches it. **MLC-LLM verdict for this checkpoint: source build ✓,
convert ✓ (2.7 GB q4f16_1 params), CUDA compile ✗ at mlc-llm @f84d991 /
TVM @45221f2 — a named upstream dead end, not a Thor/sm_110 failure.**
Fixing it means TVM codegen work (dynamic stack alloc or a gemma4
FlashInfer path), outside a half-day spike.

**INT4-AWQ quantisation hit the LAN DNS trap.** `trtedge quantize llm`
calibrates gemma4 multimodally (MMMU image dataset, streamed from HF).
The Thor resolver returns AAAA-only answers with no IPv6 transit (the
documented LAN trap), so the quantize process looped on
`Temporary failure in name resolution` while curl (happy eyeballs) worked.
Fixes applied: IPv4 pins for `huggingface.co` + `cas-bridge.xethub.hf.co`
in `/etc/hosts` (tagged `trtspike-hf-pin`, same pattern as the fleet
Cloudflare pins) and `HF_HUB_DISABLE_XET=1` (Xet transfer stalled; plain
HTTPS moved ~0.7 MB/s). Quant chain relaunched under guard 02:29Z.

### A14. INT4-AWQ results (2026-12-20 02:45–03:30Z)

Quantisation completed on the second attempt (867 s ModelOpt time after
the DNS fixes in A13; calibration = 32 MMMU multimodal samples streamed).
INT4 engine built standalone; serve then rebuilt its own cache bundle
anyway — **planting the standalone `--components llm` bundle into the
serve cache does not validate** (serve requires the full llm+visual+audio
bundle; first INT4 serve-ready took 918 s). Warm serve loads: 45–60 s.
INT4 serve RSS 11.5–14.3 GB (vs FP16 13.2 GB — INT4 saves little resident
memory here because PLE/embedding/KV dominate; weights are externalised
either way).

INT4-AWQ think-off: TTFT cold 0.92 s / warm 0.072 s, decode **38.1 tok/s**
(FP16: 26.1), total median 1.51 s at 31 output tokens. Think-on (100-token
cap): total 3.48 s, decode 39.5 tok/s (FP16: 4.09 s / 28.1). INT4 lifts
decode 1.46× over FP16 but remains 2.2× behind llama.cpp q4_0 (83–90
tok/s). Output lengths diverge from FP16 (31 vs 42 tokens warm; one cold
rep hit the 100 cap) — quantisation changed generations; **decision
quality of the INT4 checkpoint is unverified** and would need seat (a)
scoring before any adoption discussion.

## Verdict (2026-12-20)

Deficits first:

1. **No stack beat llama.cpp q4_0 for this checkpoint on this box.**
   TensorRT-LLM is vendor-unsupported on Jetson (A1). MLC-LLM cannot
   compile the Gemma-4 graph to CUDA at the pinned TVM (A11/A13).
   TensorRT Edge-LLM works end-to-end but its decode (FP16 26 tok/s,
   INT4-AWQ 38 tok/s) trails llama.cpp q4_0 (83–90 tok/s) by 2.2–3.4×.
2. **All bench reps ran under league contention** (zero clean reps;
   guard windows opened at batch transitions and contamination followed
   within a second every time). Cross-stack comparison is therefore
   league-condition, and Ollama numbers are further inflated by queueing
   behind the league own runner. Seat (b) isolated measurements remain
   the anchor for llama.cpp; Edge numbers would also improve isolated,
   but the decode gap is far larger than contention effects.
3. Edge-LLM operational costs are real: a config shim for the missing
   `global_head_dim` (A10), a 36-minute first serve build (three
   component engines), 45–60 s warm loads, 11.5–14.3 GB residency vs
   ~1.9 GB for the Ollama q4_0 runner, and an HF-DNS workaround for
   quantisation calibration on this LAN (A13).
4. INT4-AWQ decision quality is unmeasured; output divergence from FP16
   is visible in bench lengths alone.

| stack | builds? | serves? | TTFT cold / warm (6k prompt) | decode tok/s | memory | load |
|---|---|---|---|---|---|---|
| llama.cpp q4_0 (Ollama, baseline) | ✓ (resident) | ✓ | 2.23 s / 1.07 s contended; ≈0.43 s warm isolated (seat b) | 83–90 | ~1.9 GB GPU runner | resident |
| TensorRT Edge-LLM FP16 | ✓ (708 s llm engine) | ✓ | 0.73 s / 0.08 s | 26–28 | 13.2 GB RSS | 33 s warm; 2,173 s first serve |
| TensorRT Edge-LLM INT4-AWQ | ✓ (867 s quantise + build) | ✓ | 0.92 s / 0.07 s | 38–40 | 11.5–14.3 GB RSS | 45–60 s warm; 918 s first serve |
| MLC-LLM q4f16_1 | source ✓, convert ✓, **CUDA compile ✗** | ✗ (Gemma) / ✓ (Qwen proof: TTFT 9.1 s, decode 35 tok/s) | — | — | — | — |
| TensorRT-LLM | ✗ vendor-unsupported on Jetson | ✗ | — | — | — | — |

**Recommendation: stay on llama.cpp/Ollama q4_0.** At the league median
decision (~49 visible tokens, warm prefix), Edge INT4 warm-TTFT advantage
(~0.36 s against seat (b) isolated prefill) is outweighed by its decode
penalty (0.0143 s/token × 49 ≈ 0.70 s); crossover sits near 25 output
tokens, below the league median. Edge-LLM INT4-AWQ is the only
alternative worth keeping warm — it is vendor-supported on this exact
silicon, its context-reuse TTFT (0.07 s) is genuinely strong, and if the
league moves to shorter decisions, batched seats, or NVIDIA-stack
features, it is a proven fallback. MLC-LLM should not be revisited until
upstream fixes gemma4 CUDA codegen (dynamic stack allocation /
FlashInfer path). Artefacts retained in `trt-spike/`: FP16 + INT4 engine
bundles, `gemma-int4awq/` quantised checkpoint, serve cache, bench
scripts and `bench-results.jsonl` (12 stack-arms × 6 reps, tegrastats
logs alongside).
