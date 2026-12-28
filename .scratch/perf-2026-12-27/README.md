# Arnés de la auditoría de rendimiento (2026-12-27)

Scripts usados para `docs/PERFORMANCE.md`. Todo corre contra contenedores `oikos-perf-*` desechables, nunca contra producción.

1. `export CLAUDE_JOB_DIR=<dir temporal>`; crear `tmp/bench` (copiar aquí estos archivos), `tmp/out` y `tmp/src` (`git archive HEAD | tar -x -C tmp/src`).
2. Construir desde `tmp/src`: `docker build -t oikos-perf-backend backend` y `docker build --build-arg NEXT_PUBLIC_API_URL=https://oikos.test -t oikos-perf-frontend frontend`.
3. `bash up.sh`: red, Postgres, tres backends (100, 1.000 y 10.000 transacciones), frontend, Caddy y datos.
4. En cada contenedor `oikos-perf-be-N`, `python /bench/refresh.py > out/ref-N.json`; en el de 10.000, además `newuser.py > out/onb.json`.
5. En `lib.mjs`, cambiar el hash SPKI por el del `intermediate.crt` de Caddy (cambia al recrearlo) y la ruta de Playwright si hace falta. Con certificado no confiable Chrome no cachea y la medición con caché no vale.
6. Navegador: `node load.mjs '[["dash",10000,"/","fresh"]]' 5 salida`, `interact.mjs`, `login.mjs`, `renders.mjs`, `leak.mjs`. API: `api_bench.py`, `conc.py`. Dentro del contenedor: `sqlcount.py`, `prof.py`, `push.py`, `extra.py` (requieren httpx en `PYTHONPATH`).
7. Limpiar: `docker rm -fv $(docker ps -aq --filter name=oikos-perf-) && docker network rm oikos-perf`.

Antes de medir, comprobar el reloj: comparar `CLOCK_MONOTONIC` con `CLOCK_MONOTONIC_RAW`. En esta máquina difería un 9 % (ver `docs/PERFORMANCE.md`).

## Añadido en la Fase 50

Para comparar dos versiones con las mismas bases: construir ambas imágenes con etiqueta (`oikos-perf-backend:<tag>`, `oikos-perf-frontend:<tag>`), `bash swap.sh <tag>`, `bash prep.sh` (renueva tokens) y `bash all.sh <salida>`. `env.sh` calcula el SPKI del paso 5.

- `push_http.py`: latencia por HTTP real con un servicio push simulado. `u6.mjs`: del fin del POST al aviso, dentro de la página.
- `jsini.mjs`: JS inicial por página. `iconos.mjs`: íconos de categorías. `verif.mjs`: comprobaciones funcionales y capturas.
- `rt.py` y `suite.py`: cronometran un comando y la suite con `CLOCK_MONOTONIC_RAW`. `prof10.py`: perfil de `suggestions`.
- Antes de repetir `login.mjs`, borrar las transacciones de los usuarios `onb*`: el flujo crea una por usuario.
- `resultados/`: salida cruda de la medición antes (`b9b5495`) y después de la fase (`2758976`), sin las líneas de log. `imagen-frontend.txt`: builds alternados, `a` antes y `b` después.
