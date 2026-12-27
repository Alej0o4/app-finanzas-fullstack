"""Plugin externo: cuenta bcrypt y suma fases. PERF_ROUNDS=4 baja el coste; PERF_OUT=json."""
import json, os, time, collections
import pytest
# freezegun reemplaza time.* en los modulos: el reloj real va dentro de una lista
_R = [time.perf_counter]
def clk(): return _R[0]()
phase = {"now": "fuera"}
bc = collections.defaultdict(lambda: [0, 0.0])
ph = collections.defaultdict(float); fx = collections.defaultdict(lambda: [0, 0.0]); res = {}
per = collections.defaultdict(dict); t0 = clk()
mark = {}
def _wrap(ctx, name):
    orig = getattr(ctx, name)
    def f(*a, **k):
        s = clk()
        try: return orig(*a, **k)
        finally:
            c = bc[f"{name}/{phase['now']}"]; c[0] += 1; c[1] += clk() - s
    setattr(ctx, name, f)
def pytest_collection_finish(session):
    from app.core import security
    r = os.environ.get("PERF_ROUNDS")
    if r: security.pwd_context.update(bcrypt__rounds=int(r))
    _wrap(security.pwd_context, "hash"); _wrap(security.pwd_context, "verify")
    mark["coleccion"] = clk() - t0
@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_runtest_setup(item):
    phase["now"]="setup"; s = clk(); yield
    d = clk() - s; ph["setup"] += d; per[item.nodeid]["setup"] = d; phase["now"]="fuera"
@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_runtest_call(item):
    phase["now"]="call"; s = clk(); yield
    d = clk() - s; ph["call"] += d; per[item.nodeid]["call"] = d; phase["now"]="fuera"
@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_runtest_teardown(item):
    phase["now"]="teardown"; s = clk(); yield
    d = clk() - s; ph["teardown"] += d; per[item.nodeid]["teardown"] = d; phase["now"]="fuera"
@pytest.hookimpl(hookwrapper=True)
def pytest_fixture_setup(fixturedef, request):
    s = clk(); yield
    c = fx[fixturedef.argname]; c[0] += 1; c[1] += clk() - s
def pytest_runtest_logreport(report):
    if report.when == "call" or report.outcome != "passed": res[report.nodeid] = report.outcome
def pytest_sessionfinish(session):
    byf = collections.defaultdict(float)
    for n, d in per.items(): byf[n.split("::")[0]] += sum(d.values())
    json.dump({"rounds": os.environ.get("PERF_ROUNDS"), "coleccion_s": mark.get("coleccion"), "total_s": clk()-t0,
      "fases": ph, "bcrypt": bc, "fixtures": dict(sorted(fx.items(), key=lambda x:-x[1][1])[:15]),
      "por_archivo": dict(sorted(byf.items(), key=lambda x:-x[1])), "tests": per}, open(os.environ["PERF_OUT"], "w"), indent=1)
