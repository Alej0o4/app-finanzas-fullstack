# Arnés de la auditoría de rendimiento (2026-12-27)

Scripts usados para `PERFORMANCE.md`. Todo corre contra contenedores `oikos-perf-*` desechables, nunca contra producción.

1. `export CLAUDE_JOB_DIR=<dir temporal>`; crear `tmp/bench` (copiar aquí estos archivos), `tmp/out` y `tmp/src` (`git archive HEAD | tar -x -C tmp/src`).
2. Construir desde `tmp/src`: `docker build -t oikos-perf-backend backend` y `docker build --build-arg NEXT_PUBLIC_API_URL=https://oikos.test -t oikos-perf-frontend frontend`.
3. `bash up.sh`: red, Postgres, tres backends (100, 1.000 y 10.000 transacciones), frontend, Caddy y datos.
4. En cada contenedor `oikos-perf-be-N`, `python /bench/refresh.py > out/ref-N.json`; en el de 10.000, además `newuser.py > out/onb.json`.
5. En `lib.mjs`, cambiar el hash SPKI por el del `intermediate.crt` de Caddy (cambia al recrearlo) y la ruta de Playwright si hace falta. Con certificado no confiable Chrome no cachea y la medición con caché no vale.
6. Navegador: `node load.mjs '[["dash",10000,"/","fresh"]]' 5 salida`, `interact.mjs`, `login.mjs`, `renders.mjs`, `leak.mjs`. API: `api_bench.py`, `conc.py`. Dentro del contenedor: `sqlcount.py`, `prof.py`, `push.py`, `extra.py` (requieren httpx en `PYTHONPATH`).
7. Limpiar: `docker rm -fv $(docker ps -aq --filter name=oikos-perf-) && docker network rm oikos-perf`.

Antes de medir, comprobar el reloj: comparar `CLOCK_MONOTONIC` con `CLOCK_MONOTONIC_RAW`. En esta máquina difería un 9 % (ver `PERFORMANCE.md`).
