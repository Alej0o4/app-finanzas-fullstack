#!/usr/bin/env bash
# Reproduce los comandos de backup.sh/restore.sh SOLO contra oikos_test_qa7 (no ejecuta esos scripts).
# Antes: docker run -d --rm --name oikos-qa-pg -e POSTGRES_PASSWORD=test -p 127.0.0.1:55432:5432 --tmpfs /var/lib/postgresql/data postgres:16-alpine
#        docker exec oikos-qa-pg createdb -U postgres oikos_test_qa7
W="$(cd "$(dirname "$0")/../.." && pwd)/backend"
T="$(mktemp -d)"
DB=oikos_test_qa7
export DATABASE_URL=postgresql://postgres:test@127.0.0.1:55432/$DB SECRET_KEY=qa
ALEMBIC="/home/alejo/proyecto-finanzas/backend/venv/bin/python -m alembic"
Q() { docker exec -i oikos-qa-pg psql -U postgres -d $DB -At -v ON_ERROR_STOP=1 "$@"; }
reset() { Q -c "drop schema public cascade; create schema public;" >/dev/null 2>&1; }
cd $W
seed() {
Q <<SQL >/dev/null
insert into users(email,full_name,password_hash,weekly_summary_enabled,email_verified) values ('a@x.com','a','x',true,true);
insert into accounts(name,type,currency,balance,opening_balance,user_id) values ('A','cash','COP',900,1000,1);
insert into categories(name,type,user_id) values ('c','expense',1);
insert into transactions(amount,type,currency,date,user_id,account_id,category_id,description)
 values (100,'expense','COP','2026-10-10T17:00Z',1,1,1,'antes del backup');
SQL
}
rec() { Q -c "select 'saldo guardado='||a.balance||' saldo por filas='||(a.opening_balance-coalesce((select sum(amount) from transactions t where t.account_id=a.id and deleted_at is null),0)) from accounts a"; }

echo "=== A) restaurar sobre la base en uso (mismo esquema) ==="
reset; $ALEMBIC upgrade head >/dev/null 2>&1; seed
docker exec oikos-qa-pg pg_dump -U postgres $DB | gzip > $T/a.sql.gz
Q <<SQL >/dev/null
insert into transactions(amount,type,currency,date,user_id,account_id,category_id,description) values (50,'expense','COP','2026-10-11T17:00Z',1,1,1,'despues del backup');
update accounts set balance=850;
SQL
gunzip -c $T/a.sql.gz | docker exec -i oikos-qa-pg psql -U postgres $DB >$T/a.out 2>$T/a.err; echo "exit psql=$?"
echo "errores: $(grep -c '^ERROR' $T/a.err)"; grep '^ERROR' $T/a.err | grep -i duplicate | head -3
Q -c "select id,amount,description from transactions order by id"; rec
echo "secuencia transactions: $(Q -c 'select last_value from transactions_id_seq')"
Q -c "insert into transactions(amount,type,currency,date,user_id,account_id,category_id) values (1,'expense','COP',now(),1,1,1)" 2>&1 | head -2

echo "=== B) backup de revision anterior sobre la base en head ==="
reset; $ALEMBIC upgrade d1f5b9c3e847 >/dev/null 2>&1; seed
docker exec oikos-qa-pg pg_dump -U postgres $DB | gzip > $T/b.sql.gz
$ALEMBIC upgrade head >/dev/null 2>&1
gunzip -c $T/b.sql.gz | docker exec -i oikos-qa-pg psql -U postgres $DB >$T/b.out 2>$T/b.err; echo "exit psql=$?"
echo "alembic_version:"; Q -c "select * from alembic_version"
$ALEMBIC upgrade head >$T/b.alembic 2>&1; echo "exit alembic upgrade=$?"; tail -3 $T/b.alembic

echo "=== C) restaurar sobre una base vacia creada por el arranque del backend (volumen nuevo) ==="
reset; $ALEMBIC upgrade head >/dev/null 2>&1
gunzip -c $T/a.sql.gz | docker exec -i oikos-qa-pg psql -U postgres $DB >$T/c.out 2>$T/c.err; echo "exit psql=$? errores=$(grep -c '^ERROR' $T/c.err)"
Q -c "select 'users='||(select count(*) from users)||' tx='||(select count(*) from transactions)||' versiones='||(select count(*) from alembic_version)"

echo "=== D) control: base realmente vacia ==="
reset
gunzip -c $T/a.sql.gz | docker exec -i oikos-qa-pg psql -U postgres $DB >$T/d.out 2>$T/d.err; echo "exit psql=$? errores=$(grep -c '^ERROR' $T/d.err)"; rec

echo "=== E) cadena de migraciones con datos: a34 -> head -> a34 -> head ==="
reset; $ALEMBIC upgrade a34c0de1b7f2 >/dev/null 2>&1; seed
Q -c "insert into transactions(amount,type,currency,date,user_id,account_id,category_id) values (7,'expense','COP','2026-09-01T00:00Z',1,1,1); update accounts set balance=893"
for paso in "upgrade head" "downgrade a34c0de1b7f2" "upgrade head"; do
  $ALEMBIC $paso >$T/e.log 2>&1; echo "$paso exit=$?"; rec; Q -c "select string_agg(date::text,' | ' order by id) from transactions"
done
reset
