# Cambia las imágenes de backend y frontend por las de otra etiqueta, con las mismas bases: bash swap.sh <tag>
set -e
B=$CLAUDE_JOB_DIR/tmp/bench
docker rm -f oikos-perf-fe oikos-perf-be-100 oikos-perf-be-1000 oikos-perf-be-10000 >/dev/null 2>&1 || true
for n in 100 1000 10000; do
  docker run -d --name oikos-perf-be-$n --network oikos-perf -p 127.0.0.1:$((8100 + ${#n} - 2)):8000 -v $B:/bench:ro \
    -e DATABASE_URL=postgresql://oikos:perf@oikos-perf-pg:5432/perf_$n -e SECRET_KEY=perf-only-secret-key-0123456789abcdef \
    -e ALLOWED_ORIGINS=https://oikos.test -e COOKIE_SECURE=true -e EMAIL_PROVIDER=console oikos-perf-backend:$1 >/dev/null
done
docker run -d --name oikos-perf-fe --network oikos-perf -p 127.0.0.1:3100:3000 oikos-perf-frontend:$1 >/dev/null
for n in 100 1000 10000; do until curl -sf localhost:$((8100 + ${#n} - 2))/ >/dev/null; do sleep .3; done; done
until curl -sf localhost:3100/login >/dev/null; do sleep .3; done
docker restart oikos-perf-caddy >/dev/null; echo "activo: $1"
