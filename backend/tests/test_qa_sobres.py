"""QA área 2 (sobres): reproducciones y secuencias. Los tests `test_bug_*` expresan lo correcto y fallan."""

import random
from decimal import Decimal as D

import pytest
from freezegun import freeze_time

FUNDS = "/api/v1/funds/"
TX = "/api/v1/transactions/"


def ok(r, *codes):
    assert r.status_code in (codes or (200, 201, 204)), f"{r.status_code} {r.text}"
    return r.json() if r.content else None


@pytest.fixture
def mundo(client, register_and_login, make_account, make_category):
    """Se llama DENTRO de freeze_time (el token se emite con ese reloj)."""

    class M:
        def __init__(self, balance="10000000.00"):
            u = register_and_login()
            self.email, self.pw = u["email"], u["password"]
            self.h = u["headers"]
            self.c = client
            self.acc = make_account(self.h, balance=balance)["id"]
            self.gasto = make_category(self.h, name="QA gasto", type="expense")["id"]
            self.ingreso = make_category(self.h, name="QA ingreso", type="income")["id"]

        def relogin(self):
            r = client.post("/api/v1/auth/login", data={"username": self.email, "password": self.pw})
            self.h = {"Authorization": f"Bearer {ok(r)['access_token']}"}
            client.cookies.clear()

        def fondo(self, kind="goal", acc=None, **kw):
            body = {"name": kw.pop("name", "S"), "kind": kind, "account_id": acc or self.acc, **kw}
            return ok(client.post(FUNDS, json=body, headers=self.h))["id"]

        def aportar(self, f, m, tipo="contributions"):
            return client.post(f"{FUNDS}{f}/{tipo}", json={"amount": str(m)}, headers=self.h)

        def ver(self, f):
            return ok(client.get(f"{FUNDS}{f}", headers=self.h))

        def body(self, amount, fecha, type="expense", acc=None, **kw):
            return {
                "amount": str(amount),
                "type": type,
                "account_id": acc or self.acc,
                "category_id": self.gasto if type == "expense" else self.ingreso,
                "date": fecha,
                **kw,
            }

        def tx(self, amount, fecha, **kw):
            return ok(client.post(TX, json=self.body(amount, fecha, **kw), headers=self.h))

    return M


# ---------------------------------------------------------------------------------- hallazgo 1
def test_bug_cuota_sobre_con_fecha_no_cuenta_gastos_como_retiros(mundo):
    """Meta 1.200.000 a 4 meses, 600.000 ahorrados antes; se pagan 500.000 con el sobre.
    Lo razonable: la cuota reparte lo que falta (1.100.000 / 4 = 275.000). Mes siguiente y hoy."""
    with freeze_time("2026-05-10 17:00:00"):
        m = mundo()
        f = m.fondo(target_amount="1200000", target_date="2026-10-20")
        ok(m.aportar(f, 600000))
    with freeze_time("2026-06-10 17:00:00"):
        m.relogin()
        antes = m.ver(f)
        m.tx(500000, "2026-06-10", fund_id=f)
        despues = m.ver(f)
        ing = m.tx(3000000, "2026-06-10", type="income")
        prop = ok(m.c.get(f"{FUNDS}split-proposal?transaction_id={ing['id']}", headers=m.h))
        print(
            "antes",
            antes["required_contribution"],
            "despues",
            despues["required_contribution"],
            "next",
            despues["next_month_contribution"],
            "remaining",
            despues["remaining"],
            "propuesta",
            prop["items"][0]["amount"],
        )
        assert D(despues["required_contribution"]) <= D("275000.00")


def test_bug_borrar_gasto_de_un_mes_anterior_no_cuenta_como_aporte_de_este_mes(mundo):
    """Borrar (o desvincular) un gasto de mayo en junio devuelve el dinero al sobre; el estado debe ser
    el de no haber gastado nunca: la cuota de junio = (1.200.000-600.000)/4 = 150.000."""
    with freeze_time("2026-05-10 17:00:00"):
        m = mundo()
        f = m.fondo(target_amount="1200000", target_date="2026-10-20")
        ok(m.aportar(f, 600000))
        t = m.tx(500000, "2026-05-10", fund_id=f)
    with freeze_time("2026-06-10 17:00:00"):
        m.relogin()
        ok(m.c.delete(f"{TX}{t['id']}", headers=m.h))
        s = m.ver(f)
        print("saldo", s["balance"], "cuota", s["required_contribution"], "next", s["next_month_contribution"])
        assert D(s["required_contribution"] or 0) == D("150000.00")


def test_bug_bajar_monto_de_gasto_de_un_mes_anterior_no_cuenta_como_aporte(mundo):
    """Corregir en junio un gasto de mayo (500.000 -> 100.000) == haberlo registrado bien: se compara contra un sobre gemelo donde el gasto se registró con 100.000 desde el principio."""
    with freeze_time("2026-05-10 17:00:00"):
        m = mundo()
        a = m.fondo(target_amount="1200000", target_date="2026-10-20")
        b = m.fondo(target_amount="1200000", target_date="2026-10-20")
        ok(m.aportar(a, 600000))
        ok(m.aportar(b, 600000))
        ta = m.tx(500000, "2026-05-09", fund_id=a)
        m.tx(100000, "2026-05-09", fund_id=b)
    with freeze_time("2026-06-10 17:00:00"):
        m.relogin()
        ok(m.c.put(f"{TX}{ta['id']}", json=m.body(100000, "2026-05-09"), headers=m.h))
        sa, sb = m.ver(a), m.ver(b)
        assert sa["balance"] == sb["balance"]
        print("EDIT cuota editado", sa["required_contribution"], "gemelo", sb["required_contribution"])
        assert sa["required_contribution"] == sb["required_contribution"]


def test_control_sobre_con_aporte_fijo_ignora_gastos(mundo):
    with freeze_time("2026-05-10 17:00:00"):
        m = mundo()
        f = m.fondo(target_amount="1200000", monthly_contribution="150000")
        ok(m.aportar(f, 600000))
    with freeze_time("2026-06-10 17:00:00"):
        m.relogin()
        m.tx(500000, "2026-06-10", fund_id=f)
        assert D(m.ver(f)["required_contribution"]) == D("150000.00")


# ---------------------------------------------------------------------------------- otros cruces
def test_borrados_no_cuentan_en_promedio_ni_presupuesto(mundo):
    with freeze_time("2026-01-10 17:00:00"):
        m = mundo()
        viejo = m.tx(999, "2026-01-10")
        ok(m.c.delete(f"{TX}{viejo['id']}", headers=m.h))
    with freeze_time("2026-05-10 17:00:00"):
        m.relogin()
        m.tx(300, "2026-04-10")
        x = m.tx(700, "2026-04-11")
        ok(m.c.delete(f"{TX}{x['id']}", headers=m.h))
        f = m.fondo(kind="emergency", target_months=3)
        s = m.ver(f)
        assert D(s["monthly_expense_avg"]) == D("300.00"), s
        ok(m.aportar(f, 100))
        ok(
            m.c.post(
                "/api/v1/budgets/",
                json={"category_id": m.gasto, "amount_limit": "1000", "month": 5, "year": 2026, "currency": "COP"},
                headers=m.h,
            )
        )
        g = m.tx(80, "2026-05-09", fund_id=f)
        ok(m.c.post(f"{FUNDS}{f}/withdrawals", json={"amount": "20"}, headers=m.h))
        ok(m.c.post(f"{FUNDS}{f}/archive", headers=m.h))
        ok(m.c.delete(f"{TX}{g['id']}", headers=m.h))
        m.tx(50, "2026-05-09")
        b = ok(m.c.get("/api/v1/dashboard/budgets-progress", headers=m.h))[0]
        assert (D(b["spent"]), D(b["fund_covered"])) == (D("50"), D("0")), b


def test_info_promedio_excluye_gasto_cubierto_parcialmente(mundo):
    with freeze_time("2026-04-10 17:00:00"):
        m = mundo()
        f = m.fondo(kind="emergency", target_months=3)
        ok(m.aportar(f, 1))
        m.tx(1000000, "2026-04-10", fund_id=f)
        m.tx(200000, "2026-04-10")
    with freeze_time("2026-05-10 17:00:00"):
        m.relogin()
        s = m.ver(f)
        print("PARCIAL promedio", s["monthly_expense_avg"], "meta", s["target_amount"])


def test_info_tipo_de_cuenta_a_credito_con_emergencia(mundo):
    with freeze_time("2026-04-10 17:00:00"):
        m = mundo()
        f = m.fondo(kind="emergency", target_amount="1000")
        r = m.c.put(f"/api/v1/accounts/{m.acc}", json={"name": "x", "type": "credit"}, headers=m.h)
        print("CREDIT", r.status_code, m.ver(f)["account_id"])


# ---------------------------------------------------------------------------------- modelo aleatorio
def test_secuencia_aleatoria_contra_modelo(mundo, make_account, db_session):
    with freeze_time("2026-06-15 17:00:00"):
        for seed in range(3):  # se verificó una vez con range(12): 1680 pasos, 5 min
            _correr(mundo, make_account, random.Random(seed), seed, db_session)


def _correr(mundo, make_account, rnd, seed, db):
    m = mundo("5000.00")
    cta = {m.acc: D("5000"), make_account(m.h, balance="3000.00", name=f"b{seed}")["id"]: D("3000")}
    ok(
        m.c.post(
            "/api/v1/budgets/",
            json={"category_id": m.gasto, "amount_limit": "1000000", "month": 6, "year": 2026, "currency": "COP"},
            headers=m.h,
        )
    )
    funds = {}  # id -> [cuenta, saldo, activo]
    for i, a in enumerate([m.acc, m.acc, list(cta)[1]]):
        funds[m.fondo(acc=a, name=f"f{i}", target_amount="100000")] = [a, D(0), True]
    txs = {}  # id -> [monto, cuenta, fondo|None, aplicado]
    log = []

    def monto():
        return D(rnd.randint(1, 60000)) / 100

    for paso in range(140):
        op = rnd.choice(["ap", "ap", "ret", "g", "g", "g", "edit", "edit", "edit", "del", "arch", "transf", "desc"])
        f = rnd.choice(list(funds))
        a, bal, act = funds[f]
        if op in ("ap", "ret"):
            x = monto()
            r = m.aportar(f, x, "contributions" if op == "ap" else "withdrawals")
            exp = 409 if not act else (422 if op == "ret" and x > bal else 200)
            assert r.status_code == exp, (seed, paso, r.text, log)
            if exp == 200:
                funds[f][1] += x if op == "ap" else -x
        elif op == "g":
            x = monto()
            acc = rnd.choice(list(cta))
            fid = rnd.choice([None] + [k for k, v in funds.items() if v[0] == acc])
            r = m.c.post(TX, json=m.body(x, "2026-06-14", acc=acc, fund_id=fid), headers=m.h)
            if fid and not funds[fid][2]:
                assert r.status_code == 409, r.text
                db.rollback()
            else:
                t = ok(r)
                ap = min(x, funds[fid][1]) if fid else D(0)
                if fid:
                    funds[fid][1] -= ap
                txs[t["id"]] = [x, acc, fid if ap > 0 else None, ap]
                cta[acc] -= x
        elif op in ("edit", "desc") and txs:
            tid = rnd.choice(list(txs))
            x0, acc0, f0, ap0 = txs[tid]
            x = x0 if op == "desc" else monto()
            acc = acc0 if rnd.random() < 0.85 else rnd.choice(list(cta))
            modo = rnd.choice(["omit", "omit", "same", "null", "other"])
            kw = {}
            if modo == "same" and f0:
                kw["fund_id"] = f0
            elif modo == "null":
                kw["fund_id"] = None
            elif modo == "other":
                kw["fund_id"] = rnd.choice(list(funds))
            dest = kw.get("fund_id", f0) if "fund_id" in kw else f0
            body = m.body(x, "2026-06-14", acc=acc, description=f"d{paso}", **kw)
            r = m.c.put(f"{TX}{tid}", json=body, headers=m.h)
            exp = 200
            if f0 and dest == f0:
                if acc != acc0:
                    exp = 409
            else:
                if (f0 and not funds[f0][2]) or (dest and not funds[dest][2]):
                    exp = 409
                elif dest and funds[dest][0] != acc:
                    exp = 422
            log.append((paso, "put", tid, str(x0), str(x), f0, str(ap0), dest, exp))
            assert r.status_code == exp, (seed, paso, exp, r.status_code, r.text, log[-5:])
            if exp != 200:
                db.rollback()  # el `client` comparte sesión; en la app real `get_db` la cierra
            if exp == 200:
                ap, nf = ap0, f0
                if f0 and dest == f0:
                    if x != x0 and funds[f0][2]:
                        ap = min(x, funds[f0][1] + ap0)
                        funds[f0][1] += ap0 - ap
                else:
                    if f0:
                        funds[f0][1] += ap0
                    ap, nf = D(0), None
                    if dest:
                        ap = min(x, funds[dest][1])
                        funds[dest][1] -= ap
                        nf = dest if ap > 0 else None
                cta[acc0] += x0
                cta[acc] -= x
                txs[tid] = [x, acc, nf, ap]
        elif op == "del" and txs:
            tid = rnd.choice(list(txs))
            x, acc, fid, ap = txs.pop(tid)
            ok(m.c.delete(f"{TX}{tid}", headers=m.h))
            cta[acc] += x
            if fid and funds[fid][2]:
                funds[fid][1] += ap
        elif op == "arch":
            if act:
                if bal > 0:
                    ok(m.aportar(f, bal, "withdrawals"))
                    funds[f][1] = D(0)
                ok(m.c.post(f"{FUNDS}{f}/archive", headers=m.h))
                funds[f][2] = False
            else:
                ok(m.c.post(f"{FUNDS}{f}/unarchive", headers=m.h))
                funds[f][2] = True
        elif op == "transf":
            o, d = rnd.sample(list(cta), 2)
            x = monto()
            ok(
                m.c.post(
                    "/api/v1/transfers/",
                    json={"from_account_id": o, "to_account_id": d, "amount_out": str(x), "date": "2026-06-14"},
                    headers=m.h,
                )
            )
            cta[o] -= x
            cta[d] += x
        try:
            _verificar(m, funds, txs, cta, (seed, paso, op))
        except AssertionError:
            print("LOG seed", seed, "paso", paso, op, log[-4:])
            raise


def _verificar(m, funds, txs, cta, ctx):
    lista = {f["id"]: f for f in ok(m.c.get(f"{FUNDS}?include_archived=true", headers=m.h))}
    for k, (a, bal, act) in funds.items():
        assert D(lista[k]["balance"]) == bal >= 0, (
            ctx,
            k,
            lista[k]["balance"],
            bal,
            [(e["type"], e["amount"], e["transaction_id"]) for e in m.ver(k)["entries"][:8]],
        )
        apartado = sum(v[1] for v in funds.values() if v[0] == a and v[2])
        falt = min(apartado, max(apartado - cta[a], 0)) if act else 0
        assert D(lista[k]["backing_shortfall"]) == falt, (ctx, "shortfall", k)
    items = ok(m.c.get(f"{TX}?limit=1000", headers=m.h))["items"]
    assert {t["id"] for t in items} == set(txs), ctx
    for t in items:
        x, acc, fid, ap = txs[t["id"]]
        assert (D(t["amount"]), t["fund_id"], D(t["fund_applied_amount"] or 0)) == (x, fid, ap), (ctx, t, txs[t["id"]])
    for a, saldo in cta.items():
        r = ok(m.c.post(f"/api/v1/accounts/{a}/reconcile", headers=m.h))
        assert D(r["discrepancy"]) == 0, (ctx, r)
        assert D(ok(m.c.get(f"/api/v1/accounts/{a}", headers=m.h))["balance"]) == saldo, ctx
    s = ok(m.c.get("/api/v1/dashboard/summary", headers=m.h))
    committed = sum(v[1] for v in funds.values() if v[2])
    total = lambda k: sum(D(i["total"]) for i in s[k])  # noqa: E731
    assert total("committed") == committed, (ctx, s)
    assert total("free_to_spend") == sum(cta.values()) - committed, (ctx, s)
    b = ok(m.c.get("/api/v1/dashboard/budgets-progress", headers=m.h))[0]
    cubierto = sum(min(v[3], v[0]) for v in txs.values() if v[2])
    assert D(b["fund_covered"]) == cubierto, (ctx, b, cubierto)
    assert D(b["spent"]) + D(b["fund_covered"]) == sum(v[0] for v in txs.values()), (ctx, b)
