"""Cronometra un comando con CLOCK_MONOTONIC_RAW (no afectado por el desfase): rt.py <n> cmd…"""
import subprocess, sys, time
n = int(sys.argv[1]); v = []
for _ in range(n):
    t = time.clock_gettime(time.CLOCK_MONOTONIC_RAW); r = subprocess.run(sys.argv[2:], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); v.append(round(time.clock_gettime(time.CLOCK_MONOTONIC_RAW) - t, 1)); assert r.returncode == 0, r.returncode
print("mediana", sorted(v)[(n - 1) // 2], "peor", max(v), v)
