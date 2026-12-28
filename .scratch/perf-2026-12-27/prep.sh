# Datos por sesión: tokens de renovación y usuarios nuevos del onboarding
for n in 100 1000 10000; do docker exec -w /app -e PYTHONPATH=/app oikos-perf-be-$n python /bench/refresh.py > $CLAUDE_JOB_DIR/tmp/out/ref-$n.json; done
docker exec -w /app -e PYTHONPATH=/app oikos-perf-be-10000 python /bench/newuser.py > $CLAUDE_JOB_DIR/tmp/out/onb.json
