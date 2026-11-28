"""Drive the diagnostic bridge with a static IMU and frames; print PROBE lines (db size per frame)."""
import subprocess
import sys

import cv2
import numpy as np
BR = sys.argv[1]; CFG = sys.argv[2]; fa, fb = sys.argv[3], sys.argv[4]
a = cv2.imread(fa, cv2.IMREAD_GRAYSCALE); b = cv2.imread(fb, cv2.IMREAD_GRAYSCALE)
p = subprocess.Popen([BR, CFG, "640", "400"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
t = 0.0
def imu(n, t0):
    s = []
    for i in range(n):
        tt = t0 + i / 200.0
        s.append(f"I {tt:.6f} 0 0 0 0 0 9.81\n")
    p.stdin.write("".join(s).encode())
for k, img in enumerate([a, b, a, b, a]):
    imu(10, t); t += 0.05
    tt = t
    data = np.ascontiguousarray(img, dtype=np.uint8).tobytes()
    p.stdin.write(f"C {tt:.6f} {len(data)}\n".encode() + data); p.stdin.flush()
    line = p.stdout.readline().decode().strip()
    print("frame", k, "reply:", line[:60])
p.stdin.write(b"Q\n"); p.stdin.flush(); p.wait(timeout=30)
err = p.stderr.read().decode()
for ln in err.splitlines():
    if "PROBE" in ln or "error" in ln.lower():
        print(ln[:160])
