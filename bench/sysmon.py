"""CPU and memory sampler (no sudo): every second writes t, cpu_total_pct (from /proc/stat), mem_used_mb.
Usage: sysmon.py <out.csv>. Stopped by systemctl --user stop (SIGTERM)."""
import sys, time, signal
out = sys.argv[1]
stop = [False]
signal.signal(signal.SIGTERM, lambda *a: stop.__setitem__(0, True))

def cpu_times():
    f = open("/proc/stat").readline().split()[1:]
    v = [int(x) for x in f]
    idle = v[3] + v[4]
    return sum(v), idle

def mem_used_mb():
    d = {}
    for line in open("/proc/meminfo"):
        k, val = line.split(":", 1)
        d[k] = int(val.split()[0])
    return (d["MemTotal"] - d["MemAvailable"]) / 1024.0

with open(out, "w") as fh:
    fh.write("t,cpu_total_pct,mem_used_mb\n")
    tot0, idle0 = cpu_times()
    t0 = time.monotonic()
    while not stop[0]:
        time.sleep(1.0)
        tot1, idle1 = cpu_times()
        dt, di = tot1 - tot0, idle1 - idle0
        cpu = 100.0 * (dt - di) / dt if dt > 0 else 0.0
        fh.write(f"{time.monotonic()-t0:.1f},{cpu:.1f},{mem_used_mb():.0f}\n"); fh.flush()
        tot0, idle0 = tot1, idle1
