"""QA área 1: movimientos y saldos. Los tests que fallan reproducen bugs."""

import random
import threading
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal

import pytest

API = "/api/v1"
D = Decimal


def _ok(r, code=200):
    assert r.status_code == code, f"{r.request.method} {r.request.url} -> {r.status_code} {r.text}"
    return r.json() if r.content else None


def _todos(client, h, ruta, limit, **params):
    items, skip = [], 0
    while True:
        p = _ok(client.get(f"{API}/{ruta}", headers=h, params={"skip": skip, "limit": limit, **params}))
        items += p["items"]
        skip += limit
        if skip >= p["total"]:
            assert len(items) == p["total"], (ruta, len(items), p["total"], params)
            return items


class Modelo:
    def __init__(self):
        self.cuentas = {}  # id -> (currency, opening)
        self.txs = {}  # id -> dict(account, type, amount, fund)
        self.trs = {}  # id -> dict(src, dst, out, inn)
        self.sobres = {}  # id -> account

    def saldo(self, a):
        s = self.cuentas[a][1]
        s += sum(t["amount"] if t["type"] == "income" else -t["amount"] for t in self.txs.values() if t["account"] == a)
        s += sum(t["inn"] for t in self.trs.values() if t["dst"] == a)
        s -= sum(t["out"] for t in self.trs.values() if t["src"] == a)
        return s


def verificar(client, h, m: Modelo, paso):
    cuentas = {c["id"]: c for c in _ok(client.get(f"{API}/accounts/", headers=h))}
    assert set(cuentas) == set(m.cuentas), paso
    total = defaultdict(D)
    for a, (mon, _) in m.cuentas.items():
        assert cuentas[a]["currency"] == mon, paso
        assert D(cuentas[a]["balance"]) == m.saldo(a), (paso, a, cuentas[a]["balance"], m.saldo(a))
        rec = _ok(client.post(f"{API}/accounts/{a}/reconcile", headers=h))
        assert D(rec["discrepancy"]) == 0, (paso, rec)
        total[mon] += m.saldo(a)
        ms = _ok(client.get(f"{API}/accounts/{a}/monthly-summary", headers=h))
        for tipo in ("income", "expense"):
            esperado = sum((t["amount"] for t in m.txs.values() if t["account"] == a and t["type"] == tipo), D(0))
            assert D(ms[f"monthly_{tipo}"]) == esperado, (paso, a, tipo, ms, esperado)
    resumen = {r["currency"]: D(r["total"]) for r in _ok(client.get(f"{API}/accounts/summary", headers=h))}
    assert resumen == dict(total), (paso, resumen, dict(total))

    movs = _todos(client, h, "movements/", 7)
    claves = [(x["kind"], x["id"]) for x in movs]
    assert len(claves) == len(set(claves)), (paso, "duplicados")
    assert set(claves) == {("transaction", i) for i in m.txs} | {("transfer", i) for i in m.trs}, paso
    assert [x["date"] for x in movs] == sorted([x["date"] for x in movs], reverse=True), paso
    for x in movs:
        if x["kind"] == "transaction":
            assert x["currency"] == m.cuentas[x["account_id"]][0], (paso, x)
        else:
            assert x["currency_out"] == m.cuentas[x["from_account_id"]][0], (paso, x)
            assert x["currency_in"] == m.cuentas[x["to_account_id"]][0], (paso, x)
    for a in m.cuentas:
        por_cuenta = _todos(client, h, "movements/", 3, account_id=a)
        assert {(x["kind"], x["id"]) for x in por_cuenta} == {
            ("transaction", i) for i, t in m.txs.items() if t["account"] == a
        } | {("transfer", i) for i, t in m.trs.items() if a in (t["src"], t["dst"])}, (paso, a)
    assert {x["id"] for x in _todos(client, h, "transactions/", 5)} == set(m.txs), paso

    sobres = _ok(client.get(f"{API}/funds/", headers=h))
    lista = sobres["items"] if isinstance(sobres, dict) else sobres
    for f in lista:
        assert D(f["balance"]) >= 0, (paso, f)
    for x in movs:
        if x["kind"] == "transaction" and x["fund_applied_amount"] is not None:
            assert x["type"] == "expense" and 0 <= D(x["fund_applied_amount"]) <= D(x["amount"]), (paso, x)


@pytest.mark.parametrize("semilla", [1, 7, 2026])
def test_secuencia_aleatoria_contra_modelo(client, auth_headers, make_account, make_category, semilla):
    h, rnd, m = auth_headers, random.Random(semilla), Modelo()
    cats = {t: make_category(h, name=f"c-{t}", type=t)["id"] for t in ("income", "expense")}
    for i, mon in enumerate(["COP", "COP", "USD", "EUR"]):
        c = make_account(h, name=f"a{i}", currency=mon, balance="100000.00")
        m.cuentas[c["id"]] = (mon, D("100000.00"))
    for c in _ok(client.get(f"{API}/accounts/", headers=h)):  # la cuenta que crea el registro
        m.cuentas.setdefault(c["id"], (c["currency"], D(c["opening_balance"])))
    for a in [a for a, (mon, _) in m.cuentas.items() if mon == "COP"]:
        f = _ok(
            client.post(
                f"{API}/funds/",
                headers=h,
                json={"name": f"s{a}", "kind": "goal", "account_id": a, "target_amount": "9999"},
            )
        )
        _ok(client.post(f"{API}/funds/{f['id']}/contributions", headers=h, json={"amount": "500"}))
        m.sobres[f["id"]] = a

    def monto():
        return D(rnd.randint(1, 500000)) / 100

    def sobre_para(a, tipo):
        op = [f for f, c in m.sobres.items() if c == a]
        return rnd.choice([*op, None]) if op and tipo == "expense" else None

    def cuerpo_tx():
        a, tipo = rnd.choice(list(m.cuentas)), rnd.choice(["income", "expense"])
        return a, tipo, monto(), sobre_para(a, tipo)

    def cuerpo_tr():
        src, dst = rnd.sample(list(m.cuentas), 2)
        out = monto()
        b = {"from_account_id": src, "to_account_id": dst, "amount_out": str(out)}
        ms, md = m.cuentas[src][0], m.cuentas[dst][0]
        inn = out
        if ms != md:
            if "COP" in (ms, md) and rnd.random() < 0.5:
                tasa = D(rnd.randint(100, 500000)) / 100
                b["exchange_rate"] = str(tasa)
                inn = (out / tasa if ms == "COP" else out * tasa).quantize(D("0.01"), ROUND_HALF_UP)
            else:
                inn = monto()
                b["amount_in"] = str(inn)
        return b, src, dst, out, inn

    from datetime import UTC, datetime

    ahora = datetime.now(UTC).replace(microsecond=0)
    misma = ahora.replace(day=1, hour=12, minute=0, second=0).isoformat()  # fechas iguales a propósito

    for paso in range(130):
        op = rnd.choice(["tx+", "tx+", "tx~", "tx~", "tx-", "tr+", "tr~", "tr~", "tr-", "cuenta"])
        if op == "tx+" or (op.startswith("tx") and not m.txs):
            a, tipo, mo, f = cuerpo_tx()
            body = {"account_id": a, "type": tipo, "amount": str(mo), "category_id": cats[tipo], "date": misma}
            if f:
                body["fund_id"] = f
            r = _ok(client.post(f"{API}/transactions/", headers=h, json=body))
            m.txs[r["id"]] = {"account": a, "type": tipo, "amount": mo}
        elif op == "tx~":
            i = rnd.choice(list(m.txs))
            a, tipo, mo, f = cuerpo_tx()
            body = {"account_id": a, "type": tipo, "amount": str(mo), "category_id": cats[tipo], "date": misma}
            body["fund_id"] = f
            _ok(client.put(f"{API}/transactions/{i}", headers=h, json=body))
            m.txs[i] = {"account": a, "type": tipo, "amount": mo}
        elif op == "tx-":
            i = rnd.choice(list(m.txs))
            _ok(client.delete(f"{API}/transactions/{i}", headers=h))
            del m.txs[i]
        elif op == "tr+" or (op.startswith("tr") and not m.trs):
            b, src, dst, out, inn = cuerpo_tr()
            r = client.post(f"{API}/transfers/", headers=h, json={**b, "date": misma})
            if inn <= 0:
                assert r.status_code == 422, r.text
            else:
                m.trs[_ok(r)["id"]] = {"src": src, "dst": dst, "out": out, "inn": inn}
        elif op == "tr~":
            i = rnd.choice(list(m.trs))
            b, src, dst, out, inn = cuerpo_tr()
            r = client.put(f"{API}/transfers/{i}", headers=h, json=b)
            if inn <= 0:
                assert r.status_code == 422, r.text
            else:
                _ok(r)
                m.trs[i] = {"src": src, "dst": dst, "out": out, "inn": inn}
        elif op == "tr-":
            i = rnd.choice(list(m.trs))
            _ok(client.delete(f"{API}/transfers/{i}", headers=h), 204)
            del m.trs[i]
        else:
            a = rnd.choice(list(m.cuentas))
            usada = (
                any(t["account"] == a for t in m.txs.values())
                or any(a in (t["src"], t["dst"]) for t in m.trs.values())
                or a in m.sobres.values()
            )
            if rnd.random() < 0.5:
                r = client.put(f"{API}/accounts/{a}", headers=h, json={"name": "x", "type": "debit", "currency": "USD"})
                if usada and m.cuentas[a][0] != "USD":
                    assert r.status_code == 400, r.text
                else:
                    _ok(r)
                    m.cuentas[a] = ("USD", m.cuentas[a][1])
            elif len(m.cuentas) > 2:
                r = client.delete(f"{API}/accounts/{a}", headers=h)
                if usada:
                    assert r.status_code in (400, 409), r.text
                else:
                    _ok(r)
                    del m.cuentas[a]
            else:
                c = make_account(h, name="n", currency=rnd.choice(["COP", "USD"]), balance="50.00")
                m.cuentas[c["id"]] = (c["currency"], D("50.00"))
        if rnd.random() < 0.3 and len(m.cuentas) < 4:
            c = make_account(h, name="n", currency=rnd.choice(["COP", "USD"]), balance="50.00")
            m.cuentas[c["id"]] = (c["currency"], D("50.00"))
        if paso % 5 == 0 or paso > 120:
            verificar(client, h, m, (semilla, paso, op))
    verificar(client, h, m, "final")


def test_cuenta_borrada_con_sobre_archivado(client, auth_headers, make_account):
    h = auth_headers
    make_account(h, name="queda", balance="10")
    a = make_account(h, name="se va", balance="1000")
    f = _ok(
        client.post(
            f"{API}/funds/", headers=h, json={"name": "s", "kind": "goal", "account_id": a["id"], "target_amount": "99"}
        )
    )
    _ok(client.post(f"{API}/funds/{f['id']}/contributions", headers=h, json={"amount": "50"}))
    _ok(client.post(f"{API}/funds/{f['id']}/withdrawals", headers=h, json={"amount": "50"}))
    _ok(client.post(f"{API}/funds/{f['id']}/archive", headers=h))
    _ok(client.delete(f"{API}/accounts/{a['id']}", headers=h))
    _ok(client.get(f"{API}/funds/", headers=h, params={"include_archived": True}))
    _ok(client.get(f"{API}/funds/{f['id']}", headers=h))
    r = client.post(f"{API}/funds/{f['id']}/unarchive", headers=h)
    assert r.status_code in (404, 409, 422), r.text
    resumen = _ok(client.get(f"{API}/dashboard/summary", headers=h))
    assert D(resumen["accounts_total"][0]["total"]) == D("10")
    assert D(resumen["committed"][0]["total"]) == 0


# --- Carreras: la cuenta cambia entre que POST/PUT la lee y la usa -------------------------


def _durante_el_post(monkeypatch, accion, modulo="transactions", nombre="instante_de_fecha"):
    """Ejecuta `accion` (otra petición, en otro hilo y otra sesión) después de que el endpoint de
    transacciones leyó la cuenta y antes de escribir: simula la segunda pestaña/dispositivo."""
    from app.api import transactions

    destino = transactions if modulo == "transactions" else transactions.funds_service
    original = getattr(destino, nombre)
    salida = []

    def _interpuesta(*args, **kwargs):
        hilo = threading.Thread(target=lambda: salida.append(accion()))
        hilo.start()
        hilo.join(timeout=10)
        return original(*args, **kwargs)

    monkeypatch.setattr(destino, nombre, _interpuesta)
    return salida


@pytest.mark.concurrencia
def test_cambio_de_moneda_concurrente_con_crear_gasto(
    real_client, real_register_and_login, real_make_account, real_make_category, monkeypatch
):
    h = real_register_and_login(email="qa-carrera-moneda@example.com")["headers"]
    a = real_make_account(h, balance="1000.00")
    cat = real_make_category(h, name="g", type="expense")
    otra = _durante_el_post(
        monkeypatch,
        lambda: real_client.put(
            f"{API}/accounts/{a['id']}", headers=h, json={"name": "x", "type": "cash", "currency": "USD"}
        ),
    )
    r = real_client.post(
        f"{API}/transactions/",
        headers=h,
        json={
            "account_id": a["id"],
            "category_id": cat["id"],
            "type": "expense",
            "amount": "500",
            "date": "2026-12-01",
        },
    )
    cuenta = _ok(real_client.get(f"{API}/accounts/{a['id']}", headers=h))
    print("PUT", otra[0].status_code, "POST", r.status_code, r.text, "cuenta", cuenta["currency"], cuenta["balance"])
    if r.status_code == 200:
        assert r.json()["currency"] == cuenta["currency"], "gasto en COP guardado en una cuenta USD"


@pytest.mark.concurrencia
def test_borrado_de_cuenta_concurrente_con_crear_gasto(
    real_client, real_register_and_login, real_make_account, real_make_category, monkeypatch
):
    h = real_register_and_login(email="qa-carrera-borrado@example.com")["headers"]
    a = real_make_account(h, balance="1000.00")
    cat = real_make_category(h, name="g", type="expense")
    otra = _durante_el_post(monkeypatch, lambda: real_client.delete(f"{API}/accounts/{a['id']}", headers=h))
    r = real_client.post(
        f"{API}/transactions/",
        headers=h,
        json={
            "account_id": a["id"],
            "category_id": cat["id"],
            "type": "expense",
            "amount": "500",
            "date": "2026-12-01",
        },
    )
    cuentas = _ok(real_client.get(f"{API}/accounts/", headers=h))
    movs = _ok(real_client.get(f"{API}/movements/", headers=h))
    print("DELETE", otra[0].status_code, "POST", r.status_code, "cuentas", cuentas, "movs", movs["total"])
    ids = {c["id"] for c in cuentas}
    assert all(x["account_id"] in ids for x in movs["items"]), "gasto vivo en una cuenta borrada"


@pytest.mark.concurrencia
def test_borrado_de_cuenta_concurrente_con_mover_gasto(
    real_client, real_register_and_login, real_make_account, real_make_category, monkeypatch
):
    h = real_register_and_login(email="qa-carrera-mover@example.com")["headers"]
    a = real_make_account(h, name="A", balance="1000.00")
    b = real_make_account(h, name="B", balance="0")
    cat = real_make_category(h, name="g", type="expense")
    body = {"account_id": a["id"], "category_id": cat["id"], "type": "expense", "amount": "500", "date": "2026-12-01"}
    tx = _ok(real_client.post(f"{API}/transactions/", headers=h, json=body))
    otra = _durante_el_post(
        monkeypatch,
        lambda: real_client.delete(f"{API}/accounts/{b['id']}", headers=h),
        modulo="funds",
        nombre="sincronizar_enlace",
    )
    r = real_client.put(f"{API}/transactions/{tx['id']}", headers=h, json={**body, "account_id": b["id"]})
    cuentas = _ok(real_client.get(f"{API}/accounts/", headers=h))
    print("DELETE", otra[0].status_code, "PUT", r.status_code, [(c["name"], c["balance"]) for c in cuentas])
    ids = {c["id"] for c in cuentas}
    movs = _ok(real_client.get(f"{API}/movements/", headers=h))
    assert all(x["account_id"] in ids for x in movs["items"]), "gasto vivo en una cuenta borrada"


# --- Bordes: deben pasar ------------------------------------------------------------------


def _saldos(client, h):
    return {c["id"]: c["balance"] for c in _ok(client.get(f"{API}/accounts/", headers=h))}


def test_tope_numeric_no_deja_cambios_parciales(client, auth_headers, make_account, make_category):
    h = auth_headers
    tope = make_account(h, name="tope", balance="999999999999.00")
    b = make_account(h, name="b", balance="100")
    inc = make_category(h, name="i", type="income")["id"]
    exp = make_category(h, name="e", type="expense")["id"]
    base = {"account_id": b["id"], "category_id": inc, "type": "income", "amount": "5", "date": "2026-12-01"}
    tx = _ok(client.post(f"{API}/transactions/", headers=h, json=base))
    gasto = _ok(
        client.post(
            f"{API}/transactions/",
            headers=h,
            json={**base, "account_id": tope["id"], "category_id": exp, "type": "expense", "amount": "1"},
        )
    )
    _ok(client.post(f"{API}/transactions/", headers=h, json={**base, "account_id": tope["id"], "amount": "1.99"}))
    antes = _saldos(client, h)
    _ok(client.post(f"{API}/transactions/", headers=h, json={**base, "account_id": tope["id"]}), 422)
    _ok(client.put(f"{API}/transactions/{tx['id']}", headers=h, json={**base, "account_id": tope["id"]}), 422)
    _ok(client.delete(f"{API}/transactions/{gasto['id']}", headers=h), 422)
    tr = {"from_account_id": b["id"], "to_account_id": tope["id"], "amount_out": "5"}
    _ok(client.post(f"{API}/transfers/", headers=h, json=tr), 422)
    assert _saldos(client, h) == antes
    assert _ok(client.get(f"{API}/movements/", headers=h))["total"] == 3


def test_idempotencia_tras_editar_y_borrar(client, auth_headers, make_account, make_category):
    h = {**auth_headers, "Idempotency-Key": "qa-k1"}
    a = make_account(auth_headers, balance="100")
    cat = make_category(auth_headers, name="e", type="expense")["id"]
    body = {"account_id": a["id"], "category_id": cat, "type": "expense", "amount": "5", "date": "2026-12-01"}
    tx = _ok(client.post(f"{API}/transactions/", headers=h, json=body))
    _ok(client.put(f"{API}/transactions/{tx['id']}", headers=auth_headers, json={**body, "amount": "7"}))
    assert _ok(client.post(f"{API}/transactions/", headers=h, json=body))["amount"] == "7.00"
    _ok(client.delete(f"{API}/transactions/{tx['id']}", headers=auth_headers))
    _ok(client.post(f"{API}/transactions/", headers=h, json=body), 409)
    assert _saldos(client, auth_headers)[a["id"]] == "100.00"


def test_rendimiento_de_cdt_no_se_edita_ni_borra(client, auth_headers, make_account):
    h = auth_headers
    a = make_account(h, balance="1000000")
    cdt = _ok(
        client.post(
            f"{API}/cdts/",
            headers=h,
            json={
                "name": "c",
                "principal": "500000",
                "currency": "COP",
                "rate_ea": "10",
                "opened_on": "2025-01-10",
                "maturity_on": "2025-07-10",
                "source_account_id": a["id"],
            },
        ),
    )
    _ok(
        client.post(f"{API}/cdts/{cdt['id']}/redeem", headers=h, json={"final_amount": "520000", "account_id": a["id"]})
    )
    tx = _ok(client.get(f"{API}/transactions/", headers=h))["items"][0]
    base = {
        "account_id": a["id"],
        "category_id": tx["category_id"],
        "type": "income",
        "amount": tx["amount"],
        "description": "otra",
    }
    antes = _saldos(client, h)
    _ok(client.put(f"{API}/transactions/{tx['id']}", headers=h, json=base))
    for cambio in ({"amount": "1"}, {"type": "expense"}, {"date": "2025-01-11"}):
        _ok(client.put(f"{API}/transactions/{tx['id']}", headers=h, json={**base, **cambio}), 409)
    _ok(client.delete(f"{API}/transactions/{tx['id']}", headers=h), 409)
    _ok(client.delete(f"{API}/accounts/{a['id']}", headers=h), 400)
    assert _saldos(client, h) == antes
