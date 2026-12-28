"""Suite completa cronometrada con CLOCK_MONOTONIC_RAW: suite.py <n> (desde backend/)."""
import subprocess, sys, time, re
R = lambda: time.clock_gettime(time.CLOCK_MONOTONIC_RAW); v = []
for _ in range(int(sys.argv[1])):
    t = R(); r = subprocess.run(["./venv/bin/pytest", "-q", "--durations=10"], capture_output=True, text=True); v.append(round(R() - t, 1))
    print(r.stdout[-1500:], r.returncode, v[-1], flush=True)
print("mediana", sorted(v)[(len(v) - 1) // 2], "peor", max(v))
