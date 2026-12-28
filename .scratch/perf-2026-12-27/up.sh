set -e
TAG=${TAG:-latest}
B=$CLAUDE_JOB_DIR/tmp/bench
docker network create oikos-perf
docker run -d --name oikos-perf-pg --network oikos-perf -e POSTGRES_USER=oikos -e POSTGRES_PASSWORD=perf -e POSTGRES_DB=perf_admin postgres:16-alpine -c shared_preload_libraries=pg_stat_statements
until docker exec oikos-perf-pg pg_isready -h localhost -U oikos >/dev/null 2>&1; do sleep .5; done; sleep 1
for n in 100 1000 10000; do
  docker exec oikos-perf-pg createdb -U oikos perf_$n
  docker run -d --name oikos-perf-be-$n --network oikos-perf -p 127.0.0.1:$((8100 + ${#n} - 2)):8000 -v $B:/bench:ro \
    -e DATABASE_URL=postgresql://oikos:perf@oikos-perf-pg:5432/perf_$n -e SECRET_KEY=perf-only-secret-key-0123456789abcdef \
    -e ALLOWED_ORIGINS=https://oikos.test -e COOKIE_SECURE=true -e EMAIL_PROVIDER=console oikos-perf-backend:$TAG
done
docker run -d --name oikos-perf-fe --network oikos-perf -p 127.0.0.1:3100:3000 oikos-perf-frontend:$TAG
docker run -d --name oikos-perf-caddy --network oikos-perf -p 127.0.0.1:8441-8443:8441-8443 -v $B/Caddyfile:/etc/caddy/Caddyfile:ro caddy:2-alpine
for n in 100 1000 10000; do
  until curl -sf localhost:$((8100 + ${#n} - 2))/ >/dev/null; do sleep .5; done
  docker exec -w /app -e PYTHONPATH=/app oikos-perf-be-$n python /bench/topup.py $n | tail -1
  docker exec -w /app -e PYTHONPATH=/app oikos-perf-be-$n python /bench/mint.py > $CLAUDE_JOB_DIR/tmp/out/tok-$n.json
done
