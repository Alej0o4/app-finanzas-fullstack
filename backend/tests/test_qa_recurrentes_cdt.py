"""QA área 3: recurrentes y CDT. Secuencias aleatorias contra un modelo + sondas de cruces."""

import random
from datetime import date, timedelta
from decimal import Decimal

import pytest
from freezegun import freeze_time

from app.core.rate_limit import limiter
from app.services import cdt as cdt_srv
from app.services import recurring as rec_srv

D = Decimal
R = "/api/v1/recurring/"
C = "/api/v1/cdts/"
SUMMARY = "/api/v1/dashboard/summary"


def _login(client, u):
    limiter.reset()
    r = client.post("/api/v1/auth/login", data={"username": u["email"], "password": u["password"]})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _ok(r, code=200):
    assert r.status_code == code, f"{r.status_code} {r.text}"
    return r.json() if code != 204 else None


def _cop(lista, moneda="COP"):
    return next((D(str(x["total"])) for x in lista if x["currency"] == moneda), D(0))


def _reconciliar(client, h, cuentas):
    for c in cuentas:
        r = _ok(client.post(f"/api/v1/accounts/{c}/reconcile", headers=h))
        assert D(str(r["discrepancy"])) == 0, r


def _fin_mes(d):
    return rec_srv.fin_de_mes(d)


# ------------------------------------------------------------------ recurrentes
@pytest.mark.parametrize("semilla", range(8))
def test_secuencia_recurrentes(semilla, client, register_and_login, make_account, make_category):
    rnd = random.Random(semilla)
    hoy = date(2024, 1, 30)
    with freeze_time(f"{hoy}T15:00:00Z"):
        u = register_and_login()
        h = u["headers"]
        cuentas = {
            "COP": make_account(h, balance="100000.00")["id"],
            "USD": make_account(h, currency="USD", balance="100000.00", name="usd")["id"],
        }
        cat = make_category(h)["id"]
        fondo = _ok(
            client.post(
                "/api/v1/funds/",
                json={"name": "s", "account_id": cuentas["COP"], "kind": "goal", "target_amount": "9999999"},
                headers=h,
            )
        )["id"]

    saldo = {k: D(100000) for k in cuentas}
    sobre = D(0)
    reglas = {}  # id -> dict(mon, monto, freq, start, next, status, fund, resueltas)
    log = []

    def pendiente_modelo():
        grupos = {}
        for r in reglas.values():
            if r["status"] != "active":
                continue
            n = len(rec_srv.ocurrencias_en(r["start"], r["freq"], r["next"], _fin_mes(hoy), 400))
            k = (r["mon"], r["fund"])
            grupos[k] = grupos.get(k, D(0)) + r["monto"] * n
        tot = {}
        for (m, f), v in grupos.items():
            tot[m] = tot.get(m, D(0)) + max(D(0), v - (sobre if f else D(0)))
        return tot

    def verificar(h):
        s = _ok(client.get(SUMMARY, headers=h))
        pm = pendiente_modelo()
        for m in cuentas:
            assert _cop(s["pending_recurring"], m) == pm.get(m, D(0)), (m, log, s["pending_recurring"], pm)
            assert _cop(s["accounts_total"], m) == saldo[m], (m, log)
            assert _cop(s["free_this_month"], m) == _cop(s["free_to_spend"], m) - _cop(s["pending_recurring"], m)
        assert _cop(s["committed"]) == sobre, log
        _reconciliar(client, h, cuentas.values())
        return s

    for _paso in range(45):
        hoy += timedelta(days=rnd.choice([0, 0, 1, 3, 9, 27, 31]))
        with freeze_time(f"{hoy}T15:00:00Z"):
            h = _login(client, u)
            antes = verificar(h)
            op = rnd.choice(["crear", "confirmar", "confirmar", "saltar", "enlazar", "pausa", "monto", "aporte"])
            if op == "crear" and len(reglas) < 5:
                mon = rnd.choice(["COP", "COP", "USD"])
                freq = rnd.choice(["weekly", "monthly", "monthly", "yearly"])
                start = rnd.choice(
                    [hoy, hoy - timedelta(days=rnd.randint(1, 200)), date(hoy.year, 1, 31), hoy + timedelta(days=5)]
                )
                if start < rec_srv.sumar_meses(hoy, -12):
                    start = hoy
                if hoy.year == 2024 and rnd.random() < 0.3 and hoy >= date(2024, 2, 29):
                    start, freq = date(2024, 2, 29), "yearly"
                usa = fondo if mon == "COP" and rnd.random() < 0.5 else None
                monto = D(rnd.randint(10, 500))
                r = _ok(
                    client.post(
                        R,
                        json={
                            "name": f"r{len(reglas)}",
                            "type": "expense",
                            "amount": str(monto),
                            "account_id": cuentas[mon],
                            "category_id": cat,
                            "frequency": freq,
                            "start_date": str(start),
                            "fund_id": usa,
                        },
                        headers=h,
                    )
                )
                reglas[r["id"]] = dict(
                    mon=mon,
                    monto=monto,
                    freq=freq,
                    start=start,
                    next=start,
                    status="active",
                    fund=usa,
                    resueltas=set(),
                )
                log.append(("crear", str(hoy), freq, str(start), str(monto), usa))
            elif op == "aporte":
                v = D(rnd.randint(1, 600))
                _ok(client.post(f"/api/v1/funds/{fondo}/contributions", json={"amount": str(v)}, headers=h))
                sobre += v
                log.append(("aporte", str(v)))
            elif reglas and op != "crear":
                rid = rnd.choice(list(reglas))
                r = reglas[rid]
                occ = r["next"]
                resolver = None
                if op in ("confirmar", "saltar"):
                    puede = r["status"] == "active" and occ <= hoy
                    body = {"occurrence_date": str(occ)}
                    importe = r["monto"]
                    if op == "confirmar" and rnd.random() < 0.3:
                        importe = D(rnd.randint(1, 700))
                        body["amount"] = str(importe)
                    resp = client.post(f"{R}{rid}/{'confirm' if op == 'confirmar' else 'skip'}", json=body, headers=h)
                    log.append((op, str(hoy), rid, str(occ), str(importe), resp.status_code))
                    assert resp.status_code == (200 if puede else 409), (resp.text, log)
                    if puede:
                        if op == "confirmar":
                            aplicado = min(importe, sobre) if r["fund"] else D(0)
                            sobre -= aplicado
                            saldo[r["mon"]] -= importe
                        resolver = occ
                        # doble envío
                        assert (
                            client.post(
                                f"{R}{rid}/{'confirm' if op == 'confirmar' else 'skip'}", json=body, headers=h
                            ).status_code
                            == 409
                        )
                elif op == "enlazar":
                    tx = _ok(
                        client.post(
                            "/api/v1/transactions/",
                            json={
                                "amount": str(r["monto"]),
                                "type": "expense",
                                "account_id": cuentas[r["mon"]],
                                "category_id": cat,
                                "date": str(hoy),
                            },
                            headers=h,
                        )
                    )
                    saldo[r["mon"]] -= r["monto"]
                    antes = None
                    puede = r["status"] == "active" and occ <= _fin_mes(hoy)
                    body = {"occurrence_date": str(occ), "transaction_id": tx["id"]}
                    resp = client.post(f"{R}{rid}/link", json=body, headers=h)
                    log.append((op, str(hoy), rid, str(occ), resp.status_code))
                    assert resp.status_code == (200 if puede else 409), (resp.text, log)
                    if puede:
                        resolver = occ
                elif op == "pausa":
                    nuevo = "paused" if r["status"] == "active" else "active"
                    _ok(client.put(f"{R}{rid}", json={"status": nuevo}, headers=h))
                    if nuevo == "active":
                        r["next"] = rec_srv.primera_desde(r["start"], r["freq"], max(r["next"], hoy))
                    r["status"] = nuevo
                    antes = None
                    log.append((op, str(hoy), rid, nuevo))
                elif op == "monto":
                    r["monto"] = D(rnd.randint(10, 500))
                    _ok(client.put(f"{R}{rid}", json={"amount": str(r["monto"])}, headers=h))
                    antes = None
                    log.append((op, rid, str(r["monto"])))
                if resolver:
                    assert resolver not in r["resueltas"], ("ocurrencia resuelta dos veces", log)
                    r["resueltas"].add(resolver)
                    r["next"] = rec_srv.siguiente_ocurrencia(r["start"], r["freq"], resolver)
            despues = verificar(h)
            # confirmar por el monto exacto de la regla (ocurrencia de este mes o atrasada) no mueve "libre"
            if op == "confirmar" and antes and log and log[-1][0] == "confirmar" and log[-1][-1] == 200:
                rid = log[-1][2]
                if D(log[-1][4]) == reglas[rid]["monto"]:
                    for m in cuentas:
                        assert _cop(antes["free_this_month"], m) == _cop(despues["free_this_month"], m), log


# ------------------------------------------------------------------ CDT
@pytest.mark.parametrize("semilla", range(8))
def test_secuencia_cdt(semilla, client, register_and_login, make_account):
    rnd = random.Random(semilla)
    hoy = date(2025, 6, 15)
    with freeze_time(f"{hoy}T15:00:00Z"):
        u = register_and_login()
        h = u["headers"]
        cuentas = [make_account(h, balance="1000000.00", name=f"c{i}")["id"] for i in range(2)]
        saldo = {c: D(1000000) for c in cuentas}
        ingresos = {}  # cdt -> (cuenta, monto, fecha)
        cdts = {}
        log = []

        def verificar():
            s = _ok(client.get(SUMMARY, headers=h))
            for c in cuentas:
                assert D(str(_ok(client.get(f"/api/v1/accounts/{c}", headers=h))["balance"])) == saldo[c], (c, log)
            activos = sum(
                (
                    x["principal"]
                    + cdt_srv.interes_causado(
                        x["principal"], D(10), cdt_srv.dias_transcurridos(x["opened"], x["maturity"], hoy)
                    )
                    for x in cdts.values()
                    if not x["redeemed"]
                ),
                D(0),
            )
            assert _cop(s["cdt_total"]) == activos, log
            assert _cop(s["net_worth"]) == sum(saldo.values()) + activos, log
            assert _cop(s["free_to_spend"]) == sum(saldo.values()), log
            del_mes = sum((v[1] for v in ingresos.values() if (v[2].year, v[2].month) == (hoy.year, hoy.month)), D(0))
            assert _cop(s["monthly_income_by_currency"]) == del_mes, (log, s["monthly_income_by_currency"])
            assert _cop(s["monthly_expense_by_currency"]) == 0
            _reconciliar(client, h, cuentas)

        for _ in range(50):
            op = rnd.choice(["crear", "editar", "redimir", "redimir", "undo", "borrar"])
            if op == "crear":
                p = D(rnd.randint(100, 5000))
                opened = hoy - timedelta(days=rnd.randint(-20, 400))
                mat = opened + timedelta(days=rnd.randint(1, 400))
                src = rnd.choice([None, *cuentas])
                r = _ok(
                    client.post(
                        C,
                        json={
                            "name": "x",
                            "principal": str(p),
                            "rate_ea": "10",
                            "opened_on": str(opened),
                            "maturity_on": str(mat),
                            "source_account_id": src,
                        },
                        headers=h,
                    )
                )
                if src:
                    saldo[src] -= p
                cdts[r["id"]] = dict(principal=p, opened=opened, maturity=mat, src=src, redeemed=False, dst=None)
                log.append(("crear", r["id"], str(p), str(opened), str(mat), src))
            elif cdts:
                i = rnd.choice(list(cdts))
                x = cdts[i]
                if op == "editar":
                    p = D(rnd.randint(100, 5000))
                    opened = x["opened"] - timedelta(days=rnd.randint(0, 30))
                    src = rnd.choice([None, *cuentas])
                    body = {"principal": str(p), "opened_on": str(opened)}
                    if src:
                        body["source_account_id"] = src
                    resp = client.put(f"{C}{i}", json=body, headers=h)
                    assert resp.status_code == (409 if x["redeemed"] else 200), (resp.text, log)
                    if not x["redeemed"]:
                        if x["src"]:
                            saldo[x["src"]] += x["principal"]
                        src = src or x["src"]
                        if src:
                            saldo[src] -= p
                        x.update(principal=p, opened=opened, src=src)
                    log.append(("editar", i, str(p), str(opened), src, resp.status_code))
                elif op == "redimir":
                    dst = rnd.choice([None, *cuentas])
                    extra = D(rnd.choice([0, 7, 123]))
                    puede = not x["redeemed"] and x["maturity"] <= hoy and x["opened"] <= hoy
                    fecha = x["maturity"] + timedelta(days=rnd.randint(0, max(0, (hoy - x["maturity"]).days)))
                    resp = client.post(
                        f"{C}{i}/redeem",
                        json={
                            "account_id": dst,
                            "final_amount": str(x["principal"] + extra),
                            "redeemed_on": str(fecha),
                        },
                        headers=h,
                    )
                    log.append(("redimir", i, str(fecha), dst, str(extra), resp.status_code))
                    if puede:
                        _ok(resp)
                        x.update(redeemed=True, dst=dst)
                        if dst:
                            saldo[dst] += x["principal"] + extra
                            if extra:
                                ingresos[i] = (dst, extra, fecha)
                    else:
                        assert resp.status_code in (409, 422), resp.text
                elif op == "undo":
                    resp = client.post(f"{C}{i}/undo-redeem", headers=h)
                    assert resp.status_code == (200 if x["redeemed"] else 409), (resp.text, log)
                    if x["redeemed"]:
                        if x["dst"]:
                            saldo[x["dst"]] -= x["principal"]
                        if i in ingresos:
                            saldo[ingresos[i][0]] -= ingresos.pop(i)[1]
                        x.update(redeemed=False, dst=None)
                    log.append(("undo", i, resp.status_code))
                elif op == "borrar":
                    bloqueado = x["redeemed"] and (x["src"] or x["dst"])
                    resp = client.delete(f"{C}{i}", headers=h)
                    assert resp.status_code == (409 if bloqueado else 204), (resp.text, log)
                    if not bloqueado:
                        if x["src"]:
                            saldo[x["src"]] += x["principal"]
                        del cdts[i]
                    log.append(("borrar", i, resp.status_code))
            verificar()


# ------------------------------------------------------------------ sondas de cruces
@pytest.fixture
def base(client, register_and_login, make_account, make_category):
    with freeze_time("2025-03-10T15:00:00Z"):
        u = register_and_login()
        h = u["headers"]
        cuenta = make_account(h, balance="10000000.00")["id"]
        cat = make_category(h, name="Vivienda")["id"]
        yield client, h, cuenta, cat


def _regla(client, h, cuenta, cat, **extra):
    body = {
        "name": "Arriendo",
        "type": "expense",
        "amount": "1500000",
        "account_id": cuenta,
        "category_id": cat,
        "frequency": "monthly",
        "start_date": "2025-01-05",
    }
    body.update(extra)
    return _ok(client.post(R, json=body, headers=h))


def test_sonda_pausar_y_reanudar_descarta_atrasadas(base):
    client, h, cuenta, cat = base
    r = _regla(client, h, cuenta, cat)
    antes = _ok(client.get(SUMMARY, headers=h))
    _ok(client.put(f"{R}{r['id']}", json={"status": "paused"}, headers=h))
    r2 = _ok(client.put(f"{R}{r['id']}", json={"status": "active"}, headers=h))
    despues = _ok(client.get(SUMMARY, headers=h))
    # comportamiento actual (D11): las 3 atrasadas desaparecen y "libre" sube 4,5 M
    assert r2["next_date"] == "2025-04-05"
    assert (_cop(antes["free_this_month"]), _cop(despues["free_this_month"])) == (D(5500000), D(10000000))


def test_sonda_redimir_cdt_constituido_sin_cuenta(base):
    client, h, cuenta, _ = base
    antes = _cop(_ok(client.get(SUMMARY, headers=h))["net_worth"])
    c = _ok(
        client.post(
            C,
            json={
                "name": "x",
                "principal": "5000000",
                "rate_ea": "10",
                "opened_on": "2024-03-10",
                "maturity_on": "2025-03-10",
                "source_account_id": cuenta,
            },
            headers=h,
        )
    )
    medio = _cop(_ok(client.get(SUMMARY, headers=h))["net_worth"])
    _ok(client.post(f"{C}{c['id']}/redeem", json={"redeemed_on": "2025-03-10"}, headers=h))
    despues = _cop(_ok(client.get(SUMMARY, headers=h))["net_worth"])
    # comportamiento actual (D11): el capital salió de la cuenta y no vuelve a ninguna parte
    assert (antes, medio, despues) == (D(10000000), D(10500000), D(5000000))


def test_sonda_sugerencia_descripcion_larga(base):
    """Aceptar una sugerencia crea la regla con el nombre recortado a 100."""
    client, h, cuenta, cat = base
    desc = "Seguro obligatorio " + "x" * 120
    for dia in ("2024-02-20", "2025-02-20"):
        _ok(
            client.post(
                "/api/v1/transactions/",
                json={
                    "amount": "500",
                    "type": "expense",
                    "account_id": cuenta,
                    "category_id": cat,
                    "date": dia,
                    "description": desc,
                },
                headers=h,
            )
        )
    s = _ok(client.get(f"{R}suggestions", headers=h))[0]
    _regla(client, h, cuenta, cat, name=s["name"], frequency="yearly", start_date=s["suggested_start_date"])
    assert _ok(client.get(f"{R}suggestions", headers=h)) == []


def test_sugerencia_vuelve_al_renombrar_la_regla(base):
    client, h, cuenta, cat = base
    for dia in ("2024-02-20", "2025-02-20"):
        _ok(
            client.post(
                "/api/v1/transactions/",
                json={
                    "amount": "600000",
                    "type": "expense",
                    "account_id": cuenta,
                    "category_id": cat,
                    "date": dia,
                    "description": "Seguro carro",
                },
                headers=h,
            )
        )
    s = _ok(client.get(f"{R}suggestions", headers=h))[0]
    r = _regla(client, h, cuenta, cat, name=s["name"], frequency="yearly", start_date=s["suggested_start_date"])
    assert _ok(client.get(f"{R}suggestions", headers=h)) == []
    _ok(client.put(f"{R}{r['id']}", json={"name": "SOAT"}, headers=h))
    # comportamiento actual (D15 compara por nombre): al renombrar vuelve a sugerirse
    assert [x["name"] for x in _ok(client.get(f"{R}suggestions", headers=h))] == ["Seguro carro"]


def test_limite_de_dia_local_y_cambio_de_zona(client, register_and_login, make_account, make_category):
    with freeze_time("2025-04-01T04:59:00Z"):  # 31-mar 23:59 en Bogotá
        u = register_and_login()
        h = u["headers"]
        cuenta = make_account(h, balance="1000.00")["id"]
        cat = make_category(h)["id"]
        r = _regla(client, h, cuenta, cat, amount="100", start_date="2025-01-31")
        for dia in ("2025-01-31", "2025-02-28", "2025-03-31"):
            _ok(client.post(f"{R}{r['id']}/confirm", json={"occurrence_date": dia}, headers=h))
    with freeze_time("2025-04-01T04:59:30Z"):  # el mes en curso excluye el instante "ahora"
        assert _cop(_ok(client.get(SUMMARY, headers=h))["pending_recurring"]) == 0
        assert _cop(_ok(client.get(SUMMARY, headers=h))["monthly_expense_by_currency"]) == 100
    with freeze_time("2025-04-01T05:00:00Z"):  # 1-abr 00:00
        s = _ok(client.get(SUMMARY, headers=h))
        assert _cop(s["pending_recurring"]) == 100  # la del 30-abr
        assert _cop(s["monthly_expense_by_currency"]) == 0
        _ok(client.patch("/api/v1/users/me/preferences", json={"timezone": "Asia/Tokyo"}, headers=h), 200)
        assert _cop(_ok(client.get(SUMMARY, headers=h))["pending_recurring"]) == 100
        nxt = _ok(client.get(R, headers=h))[0]["next_date"]
        assert nxt == "2025-04-30"
