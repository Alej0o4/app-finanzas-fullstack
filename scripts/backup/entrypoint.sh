#!/usr/bin/env bash
# Corre dentro del servicio `backup` de docker-compose.yml, en cada `docker compose up` (en vez
# de un cron del host, que no sirve si la máquina no está prendida 24/7; ver docs/BACKUPS.md):
#   1. genera un volcado si el último válido tiene más de BACKUP_MIN_INTERVAL_HOURS;
#   2. sube a la nube (rclone crypt) todo lo local que falte allá, aunque no haya volcado nuevo;
#   3. borra los viejos, salvo que el volcado nuevo sea sospechosamente pequeño.
# Sale con error si el volcado o la subida fallan. Prueba: scripts/backup/test_backups.sh.
set -euo pipefail

BACKUP_DIR="/backups"
RCLONE_CONFIG="/config/rclone.conf"
REMOTE="${BACKUP_REMOTE:-oikos-crypt:oikos-backups}"
REMOTE_NAME="${REMOTE%%:*}"
MIN_INTERVAL_HOURS="${BACKUP_MIN_INTERVAL_HOURS:-20}"
RETENTION_DAYS_LOCAL="${BACKUP_RETENTION_DAYS_LOCAL:-7}"
RETENTION_DAYS_REMOTE="${BACKUP_RETENTION_DAYS_REMOTE:-30}"

rclone_() { rclone --config "$RCLONE_CONFIG" "$@"; }

# Un volcado cortado puede ser un .gz correcto: lo que prueba que está entero es la línea final
# que escribe pg_dump.
es_valido() {
    gzip -t "$1" 2>/dev/null &&
        gunzip -c "$1" | tail -n 20 | grep -q '^-- PostgreSQL database dump complete'
}

mkdir -p "$BACKUP_DIR"
# Una corrida a la vez: `backup.sh` puede coincidir con el servicio que arrancó con la app.
exec 9>"$BACKUP_DIR/.lock"
flock 9
rm -f "$BACKUP_DIR"/oikos_*.sql.gz.tmp # de una corrida interrumpida
FALLO=0

# Más reciente y más grande entre los volcados válidos.
validos=()
ultimo=""
ultimo_epoch=0
mayor=0
shopt -s nullglob
for f in "$BACKUP_DIR"/oikos_*.sql.gz; do
    if ! es_valido "$f"; then
        echo "ADVERTENCIA: $(basename "$f") está incompleto o dañado; no cuenta como backup." >&2
        continue
    fi
    validos+=("$(basename "$f")")
    epoch="$(stat -c %Y "$f")"
    if [ "$epoch" -gt "$ultimo_epoch" ]; then ultimo="$f" ultimo_epoch="$epoch"; fi
    tam="$(stat -c %s "$f")"
    if [ "$tam" -gt "$mayor" ]; then mayor="$tam"; fi
done

nuevo=""
edad_horas=$((($(date +%s) - ultimo_epoch) / 3600))
if [ -n "$ultimo" ] && [ "$edad_horas" -lt "$MIN_INTERVAL_HOURS" ]; then
    echo "Último backup local tiene ${edad_horas}h (mínimo configurado: ${MIN_INTERVAL_HOURS}h): no hace falta otro todavía."
else
    archivo="oikos_$(date +%Y%m%d_%H%M%S).sql.gz"
    tmp="${BACKUP_DIR}/${archivo}.tmp"
    echo "Generando backup: ${archivo}"
    # El nombre final solo aparece cuando el volcado está entero: así uno fallido no cuenta como
    # reciente y la próxima corrida lo reintenta.
    if pg_dump -h postgres -U oikos oikos | gzip >"$tmp" && es_valido "$tmp"; then
        mv "$tmp" "${BACKUP_DIR}/${archivo}"
        nuevo="$archivo"
        validos+=("$archivo")
    else
        rm -f "$tmp"
        echo "ERROR: el volcado falló. No se guardó nada; la próxima corrida lo reintenta." >&2
        FALLO=1
    fi
fi

nube=0
if [ -f "$RCLONE_CONFIG" ] && rclone_ listremotes | grep -qx "${REMOTE_NAME}:"; then
    if [ "${#validos[@]}" -gt 0 ]; then
        # `copy` solo transfiere lo que falta en el remoto: recupera subidas que fallaron antes.
        echo "Subiendo a ${REMOTE} lo que falte (cifrado por rclone crypt)..."
        if printf '%s\n' "${validos[@]}" | rclone_ copy "$BACKUP_DIR" "$REMOTE" --files-from -; then
            nube=1
            echo "La nube está al día."
        else
            echo "ERROR: la subida falló. Los backups siguen en ./backups; la próxima corrida la reintenta." >&2
            FALLO=1
        fi
    fi
else
    echo "ADVERTENCIA: remoto rclone '${REMOTE_NAME}' sin configurar: los backups quedan SOLO en ./backups." >&2
    echo "Ver docs/BACKUPS.md para configurar la subida cifrada a Google Drive." >&2
fi

# Rotación, solo tras un volcado nuevo. Si pesa menos de la mitad que el mayor que se conserva, la
# base pudo perder datos: no se borra nada. Se compara con el mayor y no con el anterior porque,
# si no, el segundo volcado de una base vacía ya se vería normal y desplazaría a los buenos.
if [ -n "$nuevo" ]; then
    if [ "$nube" = 1 ]; then
        if tams="$(rclone_ lsf --files-only --format s --include 'oikos_*.sql.gz' "$REMOTE")"; then
            for tam in $tams; do
                if [ "$tam" -gt "$mayor" ]; then mayor="$tam"; fi
            done
        else
            nube=0 # sin saber qué hay en la nube, no se borra nada de ella
        fi
    fi
    tam_nuevo="$(stat -c %s "${BACKUP_DIR}/${nuevo}")"
    if [ $((tam_nuevo * 2)) -lt "$mayor" ]; then
        echo "ADVERTENCIA: ${nuevo} pesa ${tam_nuevo} bytes y el mayor que se conserva, ${mayor}. No se borra ningún backup viejo." >&2
        echo "Si la reducción es normal, borra a mano los backups grandes (docs/BACKUPS.md, \"Rotación\")." >&2
    else
        find "$BACKUP_DIR" -name "oikos_*.sql.gz" -mtime "+${RETENTION_DAYS_LOCAL}" -delete
        if [ "$nube" = 1 ]; then
            rclone_ delete "$REMOTE" --min-age "${RETENTION_DAYS_REMOTE}d" ||
                echo "ADVERTENCIA: no se pudieron borrar los backups viejos de la nube." >&2
        fi
    fi
    echo "Listo: ${BACKUP_DIR}/${nuevo}"
fi

exit "$FALLO"
