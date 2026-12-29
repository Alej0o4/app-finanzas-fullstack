# ruff: noqa: B023
"""QA refuerzo sobres: cruces que test_qa_sobres.py no cubre."""

import threading
from decimal import Decimal as D

import pytest
from freezegun import freeze_time

F = "/api/v1/funds/"
TX = "/api/v1/transactions/"


def ok(r, *codes):
    assert r.status_code in (codes or (200, 201, 204)), f"{r.status_code} {r.text}"
    return r.json() if r.content else None


@pytest.fixture
def mundo(client, register_and_login, make_account, make_category):
    class M:
        def __init__(self, balance="10000000.00"):
            u = register_and_login()
            self.h, self.c = u["headers"], client
            self.acc = make_account(self.h, balance=balance)["id"]
            self.gasto = make_category(self.h, name="QA gasto", type="expense")["id"]
            self.gasto2 = make_category(self.h, name="QA gasto2", type="expense")["id"]
            self.ingreso = make_category(self.h, name="QA ingreso", type="income")["id"]

        def fondo(self, kind="goal", **kw):
            body = {"name": kw.pop("name", "S"), "kind": kind, "account_id": self.acc, **kw}
            return ok(client.post(F, json=body, headers=self.h))["id"]

        def aportar(self, f, m, tipo="contributions"):
            return client.post(f"{F}{f}/{tipo}", json={"amount": str(m)}, headers=self.h)

        def ver(self, f):
            return ok(client.get(f"{F}{f}", headers=self.h))

        def body(self, amount, fecha, type="expense", cat=None, **kw):
            return {
                "amount": str(amount),
                "type": type,
                "account_id": self.acc,
                "category_id": cat or (self.gasto if type == "expense" else self.ingreso),
                "date": fecha,
                **kw,
            }

        def tx(self, amount, fecha, **kw):
            return ok(client.post(TX, json=self.body(amount, fecha, **kw), headers=self.h))

        def presupuesto(self, cat, month, year=2026):
            ok(
                client.post(
                    "/api/v1/budgets/",
                    json={"category_id": cat, "amount_limit": "1000", "month": month, "year": year, "currency": "COP"},
                    headers=self.h,
                )
            )

        def progreso(self):
            return {b["category_id"]: b for b in ok(client.get("/api/v1/dashboard/budgets-progress", headers=self.h))}

        def resumen(self):
            return ok(client.get("/api/v1/dashboard/summary", headers=self.h))

    return M


@freeze_time("2026-05-10 17:00:00")
def test_archivado_bajar_subir_categoria_borrar(mundo):
    m = mundo()
    f = m.fondo(target_amount="1000")
    ok(m.aportar(f, 100))
    m.presupuesto(m.gasto, 5)
    m.presupuesto(m.gasto2, 5)
    t = m.tx(100, "2026-05-09", fund_id=f)
    m.tx(300, "2026-05-09")
    ok(m.c.post(f"{F}{f}/archive", headers=m.h))
    ok(m.c.put(f"{TX}{t['id']}", json=m.body(10, "2026-05-09"), headers=m.h))
    b = m.progreso()[m.gasto]
    print("bajar", b["spent"], b["fund_covered"], b["remaining"])
    assert (D(b["spent"]), D(b["fund_covered"])) == (D(300), D(10))
    ok(m.c.put(f"{TX}{t['id']}", json=m.body(500, "2026-05-09", cat=m.gasto2), headers=m.h))
    p = m.progreso()
    print("subir+cat", p[m.gasto2]["spent"], p[m.gasto2]["fund_covered"])
    assert (D(p[m.gasto2]["spent"]), D(p[m.gasto2]["fund_covered"])) == (D(400), D(100))
    ok(m.c.post(f"{F}{f}/unarchive", headers=m.h))
    ok(m.c.delete(f"{TX}{t['id']}", headers=m.h))
    assert D(m.ver(f)["balance"]) == D(100)


@freeze_time("2026-05-10 17:00:00")
def test_info_pagado_con_meta_casi_vacia(mundo):
    m = mundo()
    f = m.fondo(target_amount="1200000", target_date="2026-10-20")
    ok(m.aportar(f, 100000))
    m.tx(100000, "2026-05-10", fund_id=f)
    s = m.ver(f)
    ing = m.tx(5000000, "2026-05-10", type="income")
    p = ok(m.c.get(f"{F}split-proposal?transaction_id={ing['id']}", headers=m.h))
    print("PAGADO", s["balance"], s["progress_pct"], s["required_contribution"], s["pace"], p["items"])


def test_calendario(mundo):
    for hoy, objetivo in [
        ("2026-01-31", "2026-01-31"),
        ("2026-01-31", "2026-02-28"),
        ("2028-01-31", "2028-02-29"),
        ("2026-12-31", "2027-01-01"),
        ("2026-05-10", "2026-05-31"),
    ]:
        with freeze_time(f"{hoy} 17:00:00"):
            m = mundo()
            f = m.fondo(target_amount="1200", target_date=objetivo)
            s = m.ver(f)
            print(hoy, objetivo, s["target_date"], s["months_remaining"], s["required_contribution"], s["pace"])
            assert s["target_date"] == objetivo


def test_aportes_en_el_borde_del_mes_local(mundo):
    # America/Bogota por defecto: 04:59Z del 1-jun es 23:59 del 31-may
    with freeze_time("2026-06-01 04:59:00"):
        m = mundo()
        f = m.fondo(target_amount="1200", monthly_contribution="100")
        e1 = ok(m.aportar(f, 100))
        print("tz", e1["period"], m.ver(f)["required_contribution"])
    with freeze_time("2026-06-01 05:00:00"):
        s = m.ver(f)
        print("junio", s["required_contribution"])


@freeze_time("2026-05-10 17:00:00")
def test_recurrentes_dos_reglas_un_sobre(mundo):
    m = mundo("1000.00")
    f = m.fondo(target_amount="1000")
    ok(m.aportar(f, 150))
    reglas = []
    for n in ("a", "b"):
        reglas.append(
            ok(
                m.c.post(
                    "/api/v1/recurring/",
                    json={
                        "name": n,
                        "type": "expense",
                        "amount": "100",
                        "account_id": m.acc,
                        "category_id": m.gasto,
                        "frequency": "monthly",
                        "start_date": "2026-05-10",
                        "fund_id": f,
                    },
                    headers=m.h,
                )
            )["id"]
        )

    def cifras(tag):
        r = m.resumen()
        out = tuple(D(r[k][0]["total"]) for k in ("free_to_spend", "pending_recurring", "free_this_month"))
        print(tag, out)
        return out

    assert cifras("ini") == (D(850), D(50), D(800))
    ok(
        m.c.post(
            f"/api/v1/recurring/{reglas[0]}/confirm",
            json={"occurrence_date": "2026-05-10", "amount": "120"},
            headers=m.h,
        )
    )
    assert cifras("c1") == (D(850), D(70), D(780))
    ok(m.c.post(f"/api/v1/recurring/{reglas[1]}/confirm", json={"occurrence_date": "2026-05-10"}, headers=m.h))
    assert cifras("c2") == (D(780), D(0), D(780))


@freeze_time("2026-05-10 17:00:00")
def test_reparto_todo_o_nada_y_replay(mundo):
    m = mundo()
    a = m.fondo(target_amount="1000", monthly_contribution="100")
    b = m.fondo(target_amount="1000", monthly_contribution="100")
    ing = m.tx(150, "2026-05-31", type="income")
    body = {"transaction_id": ing["id"], "items": [{"fund_id": a, "amount": "100"}, {"fund_id": b, "amount": "50"}]}
    h = {**m.h, "Idempotency-Key": "k1"}
    ok(m.c.post(f"{F}{b}/archive", headers=m.h))
    ok(m.c.post(f"{F}split", json=body, headers=h), 409)
    assert D(m.ver(a)["balance"]) == 0
    ok(m.c.post(f"{F}{b}/unarchive", headers=m.h))
    ok(m.c.post(f"{F}split", json=body, headers=h))
    ok(m.c.post(f"{F}{b}/withdrawals", json={"amount": "50"}, headers=m.h))
    ok(m.c.post(f"{F}{b}/archive", headers=m.h))
    ok(m.c.post(f"{F}split", json=body, headers=h))
    assert D(m.ver(a)["balance"]) == 100


# --------------------------------------------------------------- concurrencia
def _par(*trabajos):
    barrera = threading.Barrier(len(trabajos))
    res = [None] * len(trabajos)

    def correr(i):
        barrera.wait()
        try:
            res[i] = trabajos[i]().status_code
        except Exception as e:
            res[i] = type(e).__name__ + str(e)[:200]

    hs = [threading.Thread(target=correr, args=(i,)) for i in range(len(trabajos))]
    for h in hs:
        h.start()
    for h in hs:
        h.join()
    return res


@pytest.mark.concurrencia
def test_concurrencia(real_client, real_register_and_login, real_make_account, real_make_category):
    c = real_client
    u = real_register_and_login(email="huecos@example.com")
    h = u["headers"]
    acc = real_make_account(h, balance="100000.00")["id"]
    cat = real_make_category(h)["id"]

    def fondo(saldo=100):
        f = ok(c.post(F, json={"name": "s", "kind": "goal", "account_id": acc, "target_amount": "1000"}, headers=h))[
            "id"
        ]
        ok(c.post(f"{F}{f}/contributions", json={"amount": str(saldo)}, headers=h))
        return f

    def mov(f, tipo, m, clave=None):
        hh = {**h, "Idempotency-Key": clave} if clave else h
        return lambda: c.post(f"{F}{f}/{tipo}", json={"amount": str(m)}, headers=hh)

    def saldo(f):
        r = c.get(f"{F}{f}", headers=h)
        return D(r.json()["balance"]) if r.status_code == 200 else r.status_code

    def gasto(f):
        body = {"amount": "60", "type": "expense", "account_id": acc, "category_id": cat, "fund_id": f}
        return lambda: c.post(TX, json=body, headers=h)

    fallos = []
    for i in range(6):
        a, b = fondo(), fondo()
        r = _par(mov(a, "contributions", 5, f"x{i}"), mov(a, "contributions", 5, f"x{i}"))
        if saldo(a) != 105 or r != [200, 200]:
            fallos.append(("misma clave", r, saldo(a)))
        r = _par(mov(a, "contributions", 5, f"y{i}"), mov(a, "withdrawals", 5, f"y{i}"))
        if sorted(r, key=str) != [200, 409]:
            fallos.append(("aporte/retiro", r))
        r = _par(mov(a, "contributions", 5, f"z{i}"), mov(b, "contributions", 5, f"z{i}"))
        if sorted(r, key=str) != [200, 409]:
            fallos.append(("dos sobres", r))
        f = fondo()
        r = _par(gasto(f), gasto(f), mov(f, "withdrawals", 60))
        if any(x not in (200, 422) for x in r) or saldo(f) < 0:
            fallos.append(("gastos+retiro", r, saldo(f)))
        f = fondo()
        r = _par(gasto(f), lambda: c.delete(f"{F}{f}", headers=h))
        if any(x not in (200, 204, 404) for x in r):
            fallos.append(("gasto/borrar sobre", r))
        f = fondo(100)
        r = _par(mov(f, "withdrawals", 100), lambda: c.post(f"{F}{f}/archive", headers=h), mov(f, "contributions", 7))
        s = c.get(f"{F}{f}", headers=h).json()
        if any(x not in (200, 409) for x in r) or (s["status"] == "archived" and D(s["balance"]) != 0):
            fallos.append(("archivar", r, s["status"], s["balance"]))
        f = fondo(100)
        r = _par(mov(f, "contributions", 7), lambda: c.delete(f"{F}{f}", headers=h))
        if any(x not in (200, 204, 404) for x in r):
            fallos.append(("aportar/borrar", r))
    assert not fallos, fallos
