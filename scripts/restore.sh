#!/usr/bin/env bash
# REEMPLAZA la base del `postgres` de docker-compose por un backup de ./backups. Desde la raíz:
#   ./scripts/restore.sh backups/oikos_20260822_030000.sql.gz
#   ./scripts/restore.sh --remote oikos_20260822_030000.sql.gz   # lo baja antes de la nube
#
# Valida el archivo, pide confirmación, guarda un volcado del estado actual, detiene el backend y
# restaura en una sola transacción: si algo falla, la base queda como estaba. Ver docs/BACKUPS.md.
# Prueba: scripts/backup/test_backups.sh.
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-./backups}"
EN_CONTENEDOR=/tmp/oikos_restore.sql

fallar() {
    echo "ERROR: $*" >&2
    exit 1
}

# Un volcado cortado puede ser un .gz correcto: lo que prueba que está entero es la línea final
# que escribe pg_dump.
es_valido() {
    gzip -t "$1" 2>/dev/null &&
        gunzip -c "$1" | tail -n 20 | grep -q '^-- PostgreSQL database dump complete'
}

consultar() {
    docker compose exec -T postgres psql -X -q -At -v ON_ERROR_STOP=1 -U oikos -d oikos -c "$1" </dev/null
}

resumen() {
    consultar "SELECT count(*) || ' movimientos, el último registrado el ' || coalesce(max(created_at)::date::text, '-') FROM transactions" 2>/dev/null ||
        echo "sin tabla de movimientos"
}

if [ "${1:-}" = "--remote" ]; then
    [ $# -eq 2 ] || fallar "Uso: $0 --remote <nombre-del-archivo.sql.gz>"
    REMOTE="${BACKUP_REMOTE:-oikos-crypt:oikos-backups}"
    RCLONE_CONFIG="${RCLONE_CONFIG_PATH:-./rclone.conf}"
    BACKUP_FILE="${BACKUP_DIR}/$2"
    [ -f "$RCLONE_CONFIG" ] || fallar "No existe ${RCLONE_CONFIG}: configura rclone primero (docs/BACKUPS.md)."
    echo "Descargando $2 desde ${REMOTE}..."
    mkdir -p "$BACKUP_DIR"
    rclone --config "$RCLONE_CONFIG" copy "${REMOTE}/$2" "$BACKUP_DIR/"
else
    [ $# -eq 1 ] || fallar "Uso: $0 <ruta-al-backup.sql.gz>
      $0 --remote <nombre-del-archivo.sql.gz>  (para bajarlo antes de la nube)"
    BACKUP_FILE="$1"
fi

[ -f "$BACKUP_FILE" ] || fallar "No existe el archivo: ${BACKUP_FILE}"
es_valido "$BACKUP_FILE" || fallar "${BACKUP_FILE} está vacío, dañado o incompleto. No se tocó la base."
consultar "SELECT 1" >/dev/null || fallar "Postgres no responde. Levántalo con: docker compose up -d postgres"

echo
echo "Vas a REEMPLAZAR todos los datos de Oikos."
echo "  Base:    $(docker compose ps --format '{{.Name}}' postgres)"
echo "  Ahora:   $(resumen)"
echo "  Archivo: ${BACKUP_FILE} ($(du -h "$BACKUP_FILE" | cut -f1))"
read -r -p "Escribe \"restaurar\" para continuar: " respuesta || true
[ "${respuesta:-}" = "restaurar" ] || fallar "Cancelado. No se tocó la base."

backend_detenido=0
previo_tmp=""
al_salir() {
    [ -z "$previo_tmp" ] || rm -f "$previo_tmp"
    docker compose exec -T postgres rm -f "$EN_CONTENEDOR" </dev/null >/dev/null 2>&1 || true
    if [ "$backend_detenido" = 1 ]; then
        echo "Arrancando el backend otra vez..."
        docker compose start backend </dev/null || echo "No arrancó. Hazlo a mano: docker compose up -d" >&2
    fi
}
trap al_salir EXIT
trap 'exit 130' INT TERM

if [ -n "$(docker compose ps --status running -q backend)" ]; then
    echo "Deteniendo el backend..."
    backend_detenido=1
    docker compose stop backend </dev/null
fi

# Fuera del patrón `oikos_*`: ni se rota, ni se sube, ni cuenta como backup reciente.
previo="${BACKUP_DIR}/antes_de_restaurar_$(date +%Y%m%d_%H%M%S).sql.gz"
echo "Guardando el estado actual en ${previo}..."
mkdir -p "$BACKUP_DIR"
previo_tmp="${previo}.tmp"
docker compose exec -T postgres pg_dump -U oikos oikos </dev/null | gzip >"$previo_tmp"
es_valido "$previo_tmp" || fallar "No se pudo guardar el estado actual. No se tocó la base."
mv "$previo_tmp" "$previo"

echo "Restaurando ${BACKUP_FILE}..."
# Se copia entero al contenedor antes de abrir la transacción: leyéndolo por una tubería, un corte
# a mitad (Ctrl-C) le parecería a psql el final del archivo y confirmaría media restauración.
gunzip -c "$BACKUP_FILE" | docker compose exec -T postgres sh -c "cat > $EN_CONTENEDOR"
[ "$(gunzip -c "$BACKUP_FILE" | wc -c)" = "$(docker compose exec -T postgres stat -c %s "$EN_CONTENEDOR" </dev/null | tr -d '\r')" ] ||
    fallar "El archivo no llegó entero al contenedor. No se tocó la base."

# El esquema se recrea con el dueño y los permisos que Postgres le pone de fábrica.
docker compose exec -T postgres psql -X -q -o /dev/null -v ON_ERROR_STOP=1 --single-transaction -U oikos -d oikos \
    -c "SET lock_timeout = '30s'" \
    -c "DROP SCHEMA public CASCADE" \
    -c "CREATE SCHEMA public AUTHORIZATION pg_database_owner" \
    -c "GRANT USAGE ON SCHEMA public TO PUBLIC" \
    -f "$EN_CONTENEDOR" </dev/null ||
    fallar "La restauración falló y se deshizo entera: la base sigue como estaba."

echo "Datos restaurados: $(resumen)"

if [ "$backend_detenido" = 1 ]; then
    echo "Arrancando el backend, que aplica las migraciones que falten..."
    backend_detenido=0
    docker compose up -d --no-deps --no-recreate --no-build --wait backend </dev/null ||
        fallar "Los datos se restauraron, pero el backend no arrancó. Mira: docker compose logs backend"
fi

echo "Restauración completada desde: ${BACKUP_FILE}"
echo "El estado anterior quedó en: ${previo}"
