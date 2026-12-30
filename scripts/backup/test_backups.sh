#!/usr/bin/env bash
# Prueba backup y restauración de punta a punta en un proyecto de compose desechable
# (`oikos-prueba-backups`, base en memoria, sin puertos). No toca producción, dev ni ./backups.
# Uso, desde cualquier carpeta: scripts/backup/test_backups.sh
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.." || exit 1

PRUEBA_DIR="$(mktemp -d)"
export PRUEBA_DIR
export COMPOSE_PROJECT_NAME=oikos-prueba-backups
export COMPOSE_FILE=docker-compose.yml:scripts/backup/compose.test.yml
export COMPOSE_PROGRESS=quiet
export COMPOSE_ENV_FILES=/dev/null # nunca el .env de la máquina
export POSTGRES_PASSWORD=prueba SECRET_KEY=prueba BACKUP_REMOTE=nube:oikos
export BACKUP_DIR="$PRUEBA_DIR/backups"
REVISION_ANTERIOR=d1f5b9c3e847

fallos=0
ok() { if [ "$2" = "$3" ]; then echo "  ok     $1"; else
    echo "  FALLA  $1: esperado «$2», obtenido «$3»"
    fallos=$((fallos + 1))
fi; }
contiene() { if grep -q -- "$2" "$SALIDA"; then echo "  ok     $1"; else
    echo "  FALLA  $1: la salida no dice «$2»"
    sed 's/^/         | /' "$SALIDA"
    fallos=$((fallos + 1))
fi; }
SALIDA="$PRUEBA_DIR/salida"

limpiar() {
    # Los archivos de ./backups los crea root dentro del contenedor.
    en_backup 'rm -rf /backups/* /backups/.lock /nube/*' >/dev/null 2>&1
    docker compose down -v --remove-orphans >/dev/null 2>&1
    rm -rf "$PRUEBA_DIR"
}
trap limpiar EXIT

sql() { docker compose exec -T postgres psql -X -q -At -v ON_ERROR_STOP=1 -U oikos -d oikos "$@"; }
vaciar() { sql -c "SET client_min_messages = error; DROP SCHEMA public CASCADE; CREATE SCHEMA public AUTHORIZATION pg_database_owner; GRANT USAGE ON SCHEMA public TO PUBLIC" </dev/null; }
migrar() { docker compose run --rm -T --no-deps backend alembic upgrade "$1" </dev/null >/dev/null 2>&1; }
sembrar() {
    sql <<'SQL'
insert into users(email,full_name,password_hash,weekly_summary_enabled,email_verified) values ('a@x.com','a','x',true,true);
insert into accounts(name,type,currency,balance,opening_balance,user_id) values ('A','cash','COP',900,1000,1);
insert into categories(name,type,user_id) values ('c','expense',1);
SQL
    gasto antes
}
gasto() { sql -c "insert into transactions(amount,type,currency,date,updated_at,user_id,account_id,category_id,description) values (100,'expense','COP','2026-10-10T17:00Z','2026-10-10T17:00Z',1,1,1,'$1')" </dev/null 2>&1; }
movimientos() { sql -c "select string_agg(description, ',' order by id) from transactions" </dev/null 2>&1; }
revision() { sql -c "select string_agg(version_num, ',') from alembic_version" </dev/null 2>&1; }
restaurar() { printf '%b\n' "${2-restaurar}" | ./scripts/restore.sh "$1" >"$SALIDA" 2>&1; }
# Sin el archivo de una tabla, pg_dump escribe el esquema y falla al llegar a sus filas.
romper() {
    sql -c checkpoint </dev/null
    docker compose exec -T postgres sh -c "rm \"\$PGDATA/$(sql -c "select pg_relation_filepath('transactions')" </dev/null)\"" </dev/null
}
volcar() { docker compose exec -T postgres pg_dump -U oikos oikos </dev/null | gzip >"$1"; }

correr_backup() { docker compose run --rm -T --no-deps -e BACKUP_MIN_INTERVAL_HOURS="${1:-20}" backup </dev/null >"$SALIDA" 2>&1; }
en_backup() { docker compose run --rm -T --no-deps --entrypoint bash backup -c "$1" </dev/null; }
locales() { find "$BACKUP_DIR" -name 'oikos_*.sql.gz' | wc -l; }
en_nube() { find "$PRUEBA_DIR/nube" -path '*/oikos/*' -type f | wc -l; }

mkdir -p "$PRUEBA_DIR/nube" # `backups` la crea Docker, de root, como en una máquina nueva
printf '[nube]\ntype = alias\nremote = /nube\n' >"$PRUEBA_DIR/rclone.conf"

echo "Preparando el entorno desechable..."
docker compose build -q backend backup && docker compose up -d --wait postgres >/dev/null 2>&1 || exit 1
migrar "$REVISION_ANTERIOR" && sembrar && volcar "$PRUEBA_DIR/anterior.sql.gz"
migrar head
HEAD="$(revision)"
volcar "$PRUEBA_DIR/bueno.sql.gz"
docker compose up -d --wait backend >/dev/null 2>&1 || echo "el backend de prueba no arrancó"

echo "Restaurar sobre la base en uso"
gasto despues
restaurar "$PRUEBA_DIR/bueno.sql.gz"
ok "termina bien" 0 $?
ok "pisa lo posterior al backup" antes "$(movimientos)"
contiene "dice cuántos movimientos hay antes" "Ahora: .*2 movimientos, último cambio: 2026-10-10 17:00 UTC"
contiene "dice cuántos quedaron" "Datos restaurados: 1 movimientos, último cambio: 2026-10-10 17:00 UTC"
ok "las secuencias permiten registrar" "" "$(gasto nuevo)"
ok "el backend queda arriba" backend "$(docker compose ps --status running --services backend)"
previo="$(ls "$BACKUP_DIR"/antes_de_restaurar_*.sql.gz)"
restaurar "$previo"
ok "el volcado previo se puede restaurar" antes,despues "$(movimientos)"

echo "Restaurar un backup de una revisión anterior"
restaurar "$PRUEBA_DIR/anterior.sql.gz"
ok "termina bien" 0 $?
ok "queda migrado a la última revisión" "$HEAD" "$(revision)"
ok "conserva los datos" antes "$(movimientos)"

echo "Restaurar en un volumen nuevo, con el backend ya arrancado"
docker compose stop backend >/dev/null 2>&1
vaciar
docker compose up -d --wait backend >/dev/null 2>&1
ok "la base arranca sin datos" "" "$(movimientos)"
restaurar "$PRUEBA_DIR/bueno.sql.gz"
ok "termina bien" 0 $?
ok "recupera los datos" antes "$(movimientos)"

echo "Restaurar en una base vacía, con el backend apagado"
docker compose stop backend >/dev/null 2>&1
vaciar
restaurar "$PRUEBA_DIR/bueno.sql.gz"
ok "termina bien" 0 $?
ok "recupera los datos" antes "$(movimientos)"
ok "no arranca un backend que estaba apagado" "" "$(docker compose ps --status running --services backend)"

echo "Archivos y errores que no deben tocar la base"
gasto intacto
docker compose start backend >/dev/null 2>&1
echo -n | gzip >"$PRUEBA_DIR/vacio.sql.gz"
head -c 3000 "$PRUEBA_DIR/bueno.sql.gz" >"$PRUEBA_DIR/cortado.sql.gz"
gunzip -c "$PRUEBA_DIR/bueno.sql.gz" | head -n 200 | gzip >"$PRUEBA_DIR/a_medias.sql.gz"
for malo in vacio cortado a_medias; do
    restaurar "$PRUEBA_DIR/$malo.sql.gz"
    ok "rechaza el archivo $malo" 1 $?
done
restaurar "$PRUEBA_DIR/bueno.sql.gz" no
ok "sin confirmar no hace nada" 1 $?
ok "la base sigue igual" antes,intacto "$(movimientos)"
gunzip -c "$PRUEBA_DIR/bueno.sql.gz" | sed 's/^COPY public.transactions .*/SELECT 1\/0;\n&/' | gzip >"$PRUEBA_DIR/error.sql.gz"
restaurar "$PRUEBA_DIR/error.sql.gz"
ok "un error a mitad sale con error" 1 $?
contiene "dice que se deshizo" "se deshizo entera"
ok "la base queda como estaba" antes,intacto "$(movimientos)"
ok "el backend vuelve a arrancar" backend "$(docker compose ps --status running --services backend)"

echo "Cancelar a mitad"
gunzip -c "$PRUEBA_DIR/bueno.sql.gz" | sed 's/^COPY public.transactions .*/SELECT pg_sleep(8);\n&/' | gzip >"$PRUEBA_DIR/lento.sql.gz"
echo restaurar >"$PRUEBA_DIR/respuesta"
./scripts/restore.sh "$PRUEBA_DIR/lento.sql.gz" <"$PRUEBA_DIR/respuesta" >"$SALIDA" 2>&1 &
proceso=$!
for _ in $(seq 60); do
    [ "$(sql -c "select count(*) from pg_stat_activity where query like 'SELECT pg_sleep(8)%'" </dev/null)" = 0 ] || break
    sleep 0.5
done
kill -TERM "$proceso"
wait "$proceso"
ok "sale como cancelado" 130 $?
sleep 9 # si psql hubiera sobrevivido, ya habría confirmado
ok "la base queda como estaba" antes,intacto "$(movimientos)"
ok "el backend vuelve a arrancar" backend "$(docker compose ps --status running --services backend)"

for espera in 0.05 0.3 0.8; do
    ./scripts/restore.sh "$PRUEBA_DIR/bueno.sql.gz" <"$PRUEBA_DIR/respuesta" >"$SALIDA" 2>&1 &
    proceso=$!
    for _ in $(seq 600); do
        ! grep -q '^Restaurando' "$SALIDA" || break
        sleep 0.05
    done
    sleep "$espera"
    kill -TERM "$proceso"
    wait "$proceso"
    estado=$?
    sleep 3
    # Según el momento, puede haberse confirmado ya. Lo que diga tiene que ser verdad.
    if grep -qE 'YA es la del backup|^Datos restaurados' "$SALIDA"; then queda=antes; else queda=antes,intacto; fi
    ok "cancelar a los ${espera}s de empezar dice cómo quedó la base" "130 $queda" "$estado $(movimientos)"
    [ "$queda" = antes,intacto ] || gasto intacto
done

echo "Backend en bucle por una migración rota"
sql -c "update alembic_version set version_num = 'no_existe'" </dev/null
docker compose restart backend >/dev/null 2>&1
sleep 6
restaurar "$PRUEBA_DIR/bueno.sql.gz"
ok "termina bien" 0 $?
ok "el backend queda arriba" "$HEAD backend" "$(revision) $(docker compose ps --status running --services backend)"

echo "Base sin el esquema public"
sql -c "drop schema public cascade" </dev/null >/dev/null 2>&1
restaurar "$PRUEBA_DIR/bueno.sql.gz"
ok "la restaura" "0 antes" "$? $(movimientos)"

echo "Postgres se cae a mitad"
# Un bloqueo ajeno retiene la restauración en su primer paso, para tumbar Postgres antes de que confirme. Es
# compartido para que no frene el volcado previo.
sql -c "begin; lock table transactions in access share mode; select pg_sleep(60)" </dev/null >/dev/null 2>&1 &
./scripts/restore.sh "$PRUEBA_DIR/bueno.sql.gz" <"$PRUEBA_DIR/respuesta" >"$SALIDA" 2>&1 &
proceso=$!
docker compose exec -T postgres sh -c 'until psql -U oikos -d oikos -At -c "select 1 from pg_stat_activity where wait_event_type = '"'Lock'"'" | grep -q 1; do sleep 0.2; done' </dev/null
docker compose kill postgres >/dev/null 2>&1
wait "$proceso"
ok "termina con error" 1 $?
contiene "dice que no pudo comprobar la base" "no se pudo comprobar cómo quedó la base"
# Los datos de esta base están en memoria y se perdieron con ella.
docker compose up -d --wait postgres >/dev/null 2>&1
restaurar "$PRUEBA_DIR/bueno.sql.gz"
ok "al volver Postgres se puede restaurar" "0 antes" "$? $(movimientos)"

echo "Base actual dañada"
romper
restaurar "$PRUEBA_DIR/bueno.sql.gz"
ok "sin la segunda confirmación no sigue" 1 $?
contiene "explica por qué" "No se pudo guardar el estado actual"
restaurar "$PRUEBA_DIR/bueno.sql.gz" "restaurar\nsin copia"
ok "con ella restaura" "0 antes" "$? $(movimientos)"

echo "Backup automático"
en_backup 'rm -f /backups/*'
correr_backup
ok "genera y sube el primero" "0 1 1" "$? $(locales) $(en_nube)"
restaurar --remote
ok "--remote sin archivo explica el uso" 1 $?
en_backup 'mv /backups/oikos_* /tmp/'
BAJAR="$(basename "$(find "$PRUEBA_DIR/nube" -name 'oikos_*.gz')")"
echo restaurar | ./scripts/restore.sh --remote "$BAJAR" >"$SALIDA" 2>&1
ok "--remote lo baja y restaura" "0 1" "$? $(locales)"
correr_backup
ok "no repite uno reciente" "0 1 1" "$? $(locales) $(en_nube)"

en_backup 'rm -f /backups/oikos_*'
correr_backup 0 &
docker compose run --rm -T --no-deps backup </dev/null >"$PRUEBA_DIR/otra" 2>&1
otra=$?
wait $!
ok "dos corridas a la vez no se estorban" "0 0 1" "$? $otra $(($(locales) > 0))"

echo "Volcado que falla a mitad"
en_backup 'rm -f /backups/*'
docker compose stop backend >/dev/null 2>&1
romper
correr_backup
ok "sale con error y no deja ningún archivo" "1 0" "$? $(find "$BACKUP_DIR" -name '*.gz*' | wc -l)"
en_backup 'gzip </dev/null > /backups/oikos_20260101_000000.sql.gz' # lo que dejaba el script viejo
docker compose stop postgres >/dev/null 2>&1 # la base está en memoria: vuelve vacía
docker compose up -d --wait postgres >/dev/null 2>&1
migrar head && sembrar
correr_backup
ok "la corrida siguiente lo reintenta aunque haya uno fallido reciente" "0 2" "$? $(locales)"
contiene "hace un volcado nuevo" "Generando backup"
contiene "avisa del archivo inservible" "incompleto o dañado"

echo "Subida fallida"
en_backup 'rm -rf /backups/* /nube/* && touch /nube/oikos'
correr_backup
ok "sale con error pero conserva el local" "1 1" "$? $(locales)"
en_backup 'rm /nube/oikos'
correr_backup
ok "la siguiente lo sube sin volcar de nuevo" "0 1 1" "$? $(locales) $(en_nube)"

echo "Rotación"
viejos='for d in /backups /nube/oikos; do cp /backups/base $d/oikos_20250101_000000.sql.gz; touch -d "2025-01-01 00:00" $d/oikos_20250101_000000.sql.gz; done'
en_backup "cd /backups && mv oikos_* base && mkdir -p /nube/oikos && rm -rf /nube/oikos/* && $viejos"
correr_backup 0
ok "con un volcado normal borra los viejos" "0 1 1" "$? $(locales) $(en_nube)"
en_backup "rm -rf /backups/oikos_* /nube/oikos/* && $viejos"
vaciar
correr_backup 0
ok "con la base vacía no borra los buenos" "0 2 2" "$? $(locales) $(en_nube)"
contiene "lo avisa" "No se borra ningún backup viejo"
sleep 1
correr_backup 0
ok "tampoco en la segunda corrida" "0 3 3" "$? $(locales) $(en_nube)"
en_backup 'rm -f /backups/oikos_*'
correr_backup 0
ok "ni si se perdieron los locales" "0 4" "$? $(en_nube)"

echo
if [ "$fallos" -eq 0 ]; then echo "Todo bien."; else echo "$fallos comprobaciones fallaron."; fi
exit "$((fallos > 0))"
