import re, statistics

gpu, tj, vgpu, vin, ram, swap = [], [], [], [], [], []
oc2, oc3 = [], []
pat_gpu = re.compile(r"gpu@([\d.]+)C")
pat_tj = re.compile(r"tj@([\d.]+)C")
pat_vgpu = re.compile(r"VDD_GPU (\d+)mW")
pat_vin = re.compile(r" VIN (\d+)mW")
pat_ram = re.compile(r"RAM (\d+)/125686MB")
pat_swap = re.compile(r"SWAP (\d+)/49152MB")
pat_oc2 = re.compile(r"oc2_event_cnt (\d+)")
pat_oc3 = re.compile(r"oc3_event_cnt (\d+)")

n = 0
for line in open("tegrastats-20261219.log"):
    m = pat_gpu.search(line)
    if not m:
        continue
    n += 1
    gpu.append(float(m.group(1)))
    tj.append(float(pat_tj.search(line).group(1)))
    vgpu.append(int(pat_vgpu.search(line).group(1)) / 1000)
    vin.append(int(pat_vin.search(line).group(1)) / 1000)
    ram.append(int(pat_ram.search(line).group(1)) / 1000)
    swap.append(int(pat_swap.search(line).group(1)) / 1000)
    oc2.append(int(pat_oc2.search(line).group(1)))
    oc3.append(int(pat_oc3.search(line).group(1)))

def med(xs):
    return statistics.median(xs)

def p90(xs):
    xs = sorted(xs)
    k = (len(xs) - 1) * 0.9
    f = int(k)
    c = min(f + 1, len(xs) - 1)
    return xs[f] + (xs[c] - xs[f]) * (k - f)

print(f"samples={n} hours={n/3600:.1f}")
for name, xs, unit in [("gpu_temp_C", gpu, "C"), ("tj_temp_C", tj, "C"), ("VDD_GPU_W", vgpu, "W"), ("VIN_W", vin, "W"), ("RAM_GB", ram, "GB"), ("SWAP_GB", swap, "GB")]:
    print(f"{name} med={med(xs):.1f} p90={p90(xs):.1f} max={max(xs):.1f} min={min(xs):.1f}")
print(f"oc2 first={oc2[0]} last={oc2[-1]} oc3 first={oc3[0]} last={oc3[-1]}")
chunks = [gpu[i:i+3600] for i in range(0, len(gpu), 3600)]
print("hourly_gpu_temp_medians:", ", ".join(f"{med(c):.1f}" for c in chunks))
