# Medición completa en serie: bash all.sh <salida>. Requiere up.sh/swap.sh y prep.sh.
cd $CLAUDE_JOB_DIR/tmp/bench; . ./env.sh; O=$CLAUDE_JOB_DIR/tmp/out/$1; mkdir -p $O
T10=$(cat $CLAUDE_JOB_DIR/tmp/out/tok-10000.json)
ex() { docker exec -w /app -e PYTHONPATH=/app:/bench/lib oikos-perf-be-10000 python "$@"; }
ex /bench/push_http.py "$T10" > $O/push.txt 2>&1
ex /bench/sqlcount.py "$T10" > $O/sql.txt 2>&1
ex /bench/extra.py "$T10" > $O/extra.txt 2>&1
python3 api_bench.py > $O/api.txt 2>&1
node load.mjs '[["login",10000,"/login","none"],["register",10000,"/register","none"],["dash",10000,"/","fresh"],["dash-exp",10000,"/","expired"],["dash-warm",10000,"/","fresh",true],["dash-warm-exp",10000,"/","expired",true],["capture",10000,"/capture","fresh"],["budgets",10000,"/budgets","fresh"],["transactions",10000,"/transactions","fresh"],["analytics",10000,"/analytics","fresh"],["recurring",10000,"/recurring","fresh"]]' 5 load-$1 > $O/load.txt 2>&1
node interact.mjs 5 > $O/interact.txt 2>&1
node login.mjs > $O/login.txt 2>&1
node renders.mjs > $O/renders.txt 2>&1
node leak.mjs > $O/leak.txt 2>&1
echo FIN > $O/fin
