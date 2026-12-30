# 02 — Backups y restauración

Status: resolved
Flujo: corto. Scripts y docs, sin tocar la app.
Hallazgos: QA-043, QA-050 y dos sospechas de la sección 3 del informe.

**Nunca se prueba contra la base real.** Solo contenedores y bases desechables. Los `.env` los edita el dueño.

## Qué hacer

- **QA-043, `scripts/restore.sh`:** pedir confirmación; validar el archivo (`gzip -t` y que no esté vacío) antes de tocar
  nada; sacar un volcado del estado actual; detener el backend; recrear el esquema `public` y restaurar con
  `psql -v ON_ERROR_STOP=1 --single-transaction`; volver a arrancar el backend. Recrear el esquema va dentro de la misma
  transacción, para que un fallo deje la base como estaba. Solo anuncia éxito si todo salió bien.
- **QA-050, `scripts/backup/entrypoint.sh`:** volcar a `.tmp`, validar y renombrar al final. Subir todo lo local que falte
  en el remoto, también cuando no toca un volcado nuevo.
- **Rotación:** no borrar backups viejos, ni en local ni en la nube, si el volcado nuevo es mucho más pequeño que el
  anterior. Así una base vacía no desplaza a los backups buenos.

## Necesita al dueño

Sospecha: el backup no corre al reiniciar el portátil, porque `backup` tiene `restart: "no"` y la app `unless-stopped`.
Pedirle la lista con fechas de `./backups/` en la máquina de producción. Si se confirma, arreglarlo aquí; si no puede mirarlo
ahora, el resto del ticket no espera.

## Verificación

- Los cuatro escenarios de la tabla de QA-043, partiendo de `.scratch/qa-2026-12-29/restore_sim.sh` (en la rama
  `qa/reproducciones-2026-12-29`), más un archivo corrupto y un error a mitad de la restauración.
- Volcado que falla a mitad: no queda un `.sql.gz`, y la corrida siguiente lo reintenta.
- Subida fallida que se completa en la corrida siguiente, con un remoto de rclone local.

## Docs

`docs/BACKUPS.md`.
