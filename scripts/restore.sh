#!/usr/bin/env bash
# REEMPLAZA la base del `postgres` de docker-compose por un backup. Desde la raíz del repo:
#   ./scripts/restore.sh backups/oikos_20260822_030000.sql.gz
#   ./scripts/restore.sh --remote oikos_20260822_030000.sql.gz   # lo baja antes de la nube
#
# Valida el archivo, pide confirmación, detiene el backend, guarda un volcado del estado actual y
# restaura en una sola transacción: si algo falla o lo cancelas, la base queda como estaba. Ver
# docs/BACKUPS.md. Prueba: scripts/backup/test_backups.sh.
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-./backups}" # la carpeta del host que el servicio `backup` monta en /backups
CONTENEDOR="oikos-restaurar-$$"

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

# Corre bash en la imagen `backup`: ve ./backups aunque sea de root, trae rclone, y su psql es de la
# misma versión que el pg_dump que hizo los backups. Con un cliente más viejo fallaría.
en_backup() {
    docker compose run --rm -T --no-deps --name "$CONTENEDOR" --entrypoint bash "${@:2}" backup \
        -euo pipefail -c "$1" </dev/null
}

consultar() {
    docker compose exec -T postgres psql -X -q -At -v ON_ERROR_STOP=1 -U oikos -d oikos -c "$1" </dev/null
}

resumen() {
    consultar "SELECT count(*) || ' movimientos, último cambio: ' || coalesce(to_char(max(updated_at) AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI') || ' UTC', '-') FROM transactions" 2>/dev/null ||
        echo "no se pudieron leer los movimientos"
}

if [ "${1:-}" = "--remote" ]; then
    [ $# -eq 2 ] || fallar "Uso: $0 --remote <nombre-del-archivo.sql.gz>"
    echo "Descargando $2 de la nube..."
    # shellcheck disable=SC2016 # las variables son del contenedor
    en_backup 'rclone --config /config/rclone.conf copy "$BACKUP_REMOTE/$ARCHIVO" /backups/' -e ARCHIVO="$2" ||
        fallar "No se pudo descargar. ¿Está configurado rclone? Ver docs/BACKUPS.md."
    BACKUP_FILE="${BACKUP_DIR}/$2"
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

# Cambia solo si la restauración se confirmó, porque recrea el esquema. Contar antes los movimientos hace
# esperar a que Postgres termine de cerrar la sesión de psql.
id_del_esquema() {
    resumen >/dev/null
    consultar "SELECT coalesce((SELECT oid::text FROM pg_namespace WHERE nspname = 'public'), 'ninguno')"
}

backend_detenido=0
en_curso=""
esquema_previo=""
al_salir() {
    # Quitar el contenedor corta la conexión de psql, y Postgres deshace lo que no se confirmó.
    docker rm -f "$CONTENEDOR" >/dev/null 2>&1 || true
    if [ -n "$en_curso" ]; then
        # Si se canceló antes de que Docker lo creara, hay que parar también a quien lo está creando.
        kill -TERM -- "-$en_curso" 2>/dev/null || true
        wait "$en_curso" 2>/dev/null || true
        docker rm -f "$CONTENEDOR" >/dev/null 2>&1 || true
    fi
    if [ -n "$esquema_previo" ]; then
        local esquema_ahora
        esquema_ahora="$(id_del_esquema || true)"
        if [ -z "$esquema_ahora" ]; then
            echo "Postgres no responde: no se pudo comprobar cómo quedó la base. Mira: docker compose logs postgres" >&2
        elif [ "$esquema_ahora" = "$esquema_previo" ]; then
            echo "La restauración se deshizo entera: la base sigue como estaba." >&2
        else
            echo "La restauración alcanzó a terminar: la base YA es la del backup." >&2
            [ -z "$previo" ] || echo "Para volver atrás, restaura ${BACKUP_DIR}/${previo}" >&2
        fi
    fi
    if [ "$backend_detenido" = 1 ]; then
        echo "Arrancando el backend otra vez..."
        docker compose start backend </dev/null || echo "No arrancó. Hazlo a mano: docker compose up -d" >&2
    fi
}
trap al_salir EXIT
trap 'echo "Cancelando..." >&2; exit 130' INT TERM

# `restarting`: un backend que no arranca (una migración rota) sigue reintentando cada pocos segundos.
if [ -n "$(docker compose ps --status running --status restarting -q backend)" ]; then
    echo "Deteniendo el backend..."
    backend_detenido=1
    docker compose stop backend </dev/null
fi

# En segundo plano y con `wait`, para que Ctrl-C se atienda en el momento y no al terminar. `set -m` le da
# su propio grupo de procesos, que `al_salir` puede parar entero.
esperar() {
    local estado=0
    set -m
    "$@" &
    en_curso=$!
    set +m
    wait "$en_curso" || estado=$?
    en_curso=""
    return "$estado"
}

# Fuera del patrón `oikos_*`: ni se rota, ni se sube, ni cuenta como backup reciente.
previo="antes_de_restaurar_$(date +%Y%m%d_%H%M%S).sql.gz"
echo "Guardando el estado actual en ${BACKUP_DIR}/${previo}..."
# shellcheck disable=SC2016
if ! esperar en_backup '
    trap "rm -f \"/backups/$PREVIO.tmp\"" EXIT
    pg_dump -h postgres -U oikos oikos | gzip >"/backups/$PREVIO.tmp"
    mv "/backups/$PREVIO.tmp" "/backups/$PREVIO"' -e PREVIO="$previo"; then
    previo=""
    echo "No se pudo guardar el estado actual: la base puede estar dañada (el motivo está arriba)." >&2
    echo "Si sigues, lo que hay ahora se pierde." >&2
    read -r -p "Escribe \"sin copia\" para restaurar igual: " respuesta || true
    [ "${respuesta:-}" = "sin copia" ] || fallar "Cancelado. No se tocó la base."
fi

esquema_previo="$(id_del_esquema)" || fallar "Postgres dejó de responder. No se tocó la base."
echo "Restaurando ${BACKUP_FILE}..."
# Se descomprime entero antes de abrir la transacción: leyéndolo por una tubería, un corte a mitad le
# parecería a psql el final del archivo y confirmaría media restauración. El esquema se recrea con el
# dueño y los permisos que Postgres le pone de fábrica.
esperar en_backup '
    gunzip -c /restaurar.sql.gz >/tmp/restaurar.sql
    psql -X -q -o /dev/null -v ON_ERROR_STOP=1 --single-transaction -h postgres -U oikos -d oikos \
        -c "SET lock_timeout = '"'30s'"'" \
        -c "SET client_min_messages = warning" \
        -c "DROP SCHEMA IF EXISTS public CASCADE" \
        -c "CREATE SCHEMA public AUTHORIZATION pg_database_owner" \
        -c "GRANT USAGE ON SCHEMA public TO PUBLIC" \
        -f /tmp/restaurar.sql' -v "$(realpath "$BACKUP_FILE"):/restaurar.sql.gz:ro" ||
    fallar "La restauración falló."
esquema_previo=""

echo "Datos restaurados: $(resumen)"

if [ "$backend_detenido" = 1 ]; then
    echo "Arrancando el backend, que aplica las migraciones que falten..."
    backend_detenido=0
    docker compose up -d --no-deps --no-recreate --no-build --wait backend </dev/null ||
        fallar "Los datos se restauraron, pero el backend no arrancó. Mira: docker compose logs backend"
fi

echo "Restauración completada desde: ${BACKUP_FILE}"
[ -z "$previo" ] || echo "El estado anterior quedó en: ${BACKUP_DIR}/${previo}"
