"""Fase 56: cuotas y estado "pagado" de los sobres (docs/specs/fase_56_spec.md)."""

import random
from datetime import UTC, datetime
from decimal import Decimal as D

import pytest
from freezegun import freeze_time

from app.models import models
from app.services.funds import aportado_en_el_mes, ciclo_pagado

FUNDS = "/api/v1/funds/"
TX = "/api/v1/transactions/"
MAYO, JUNIO = "2026-05-10 17:00:00", "2026-06-10 17:00:00"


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
                "date": fecha or datetime.now(UTC).date().isoformat(),
                **kw,
            }

        def mover(self, f, m, tipo="contributions"):
            return ok(self.aportar(f, m, tipo))

        def editar(self, tx, amount, **kw):
            fecha = tx["date"][:10]
            return ok(client.put(f"{TX}{tx['id']}", json=self.body(amount, fecha, **kw), headers=self.h))

        def borrar(self, tx):
            ok(client.delete(f"{TX}{tx['id']}", headers=self.h))

        def estado(self, f, accion):
            return ok(client.post(f"{FUNDS}{f}/{accion}", headers=self.h))

        def cuota(self, f):
            valor = self.ver(f)["required_contribution"]
            return None if valor is None else D(valor)

        def propuesta(self):
            hoy = self.tx(5000000, None, type="income")
            r = ok(client.get(f"{FUNDS}split-proposal?transaction_id={hoy['id']}", headers=self.h))
            return {i["fund_id"]: D(i["suggested"]) for i in r["items"]}

        def libre(self):
            return D(ok(client.get("/api/v1/dashboard/summary", headers=self.h))["free_to_spend"][0]["total"])

        def tx(self, amount, fecha, **kw):
            return ok(client.post(TX, json=self.body(amount, fecha, **kw), headers=self.h))

    return M


META = {"target_amount": "1200000", "target_date": "2026-10-20"}


class TestCuotaDelMes:
    """D56-1: pagar, corregir o borrar un gasto no es aportar ni retirar (QA-048). Meta de 1.200.000 para
    octubre con 600.000 aportados en mayo: en junio quedan 4 meses."""

    def test_pagar_con_el_sobre_no_es_un_retiro(self, mundo):
        with freeze_time(MAYO):
            m = mundo()
            f = m.fondo(**META)
            m.mover(f, 600000)
        with freeze_time(JUNIO):
            m.relogin()
            m.tx(500000, "2026-06-10", fund_id=f)
            assert m.cuota(f) == D("275000.00")  # (1.200.000 - 100.000) / 4
            assert m.propuesta() == {f: D("275000.00")}

    def test_borrar_un_gasto_de_un_mes_anterior_no_es_un_aporte(self, mundo):
        with freeze_time(MAYO):
            m = mundo()
            f = m.fondo(**META)
            m.mover(f, 600000)
            t = m.tx(500000, "2026-05-10", fund_id=f)
        with freeze_time(JUNIO):
            m.relogin()
            m.borrar(t)
            assert m.cuota(f) == D("150000.00")

    def test_corregir_un_gasto_de_un_mes_anterior_no_es_un_aporte(self, mundo):
        with freeze_time(MAYO):
            m = mundo()
            f = m.fondo(**META)
            m.mover(f, 600000)
            t = m.tx(500000, "2026-05-09", fund_id=f)
        with freeze_time(JUNIO):
            m.relogin()
            m.editar(t, 100000)
            assert m.cuota(f) == D("175000.00")  # como si se hubiera registrado con 100.000

    def test_con_aporte_fijo_tampoco_cuentan_los_gastos(self, mundo):
        with freeze_time(MAYO):
            m = mundo()
            f = m.fondo(target_amount="1200000", monthly_contribution="150000")
            m.mover(f, 600000)
        with freeze_time(JUNIO):
            m.relogin()
            m.tx(500000, "2026-06-10", fund_id=f)
            assert m.cuota(f) == D("150000.00")

    def test_retirar_ahorro_viejo_no_infla_el_aporte_fijo(self, mundo):
        """D56-2 y D56-6."""
        with freeze_time(MAYO):
            m = mundo()
            f = m.fondo(target_amount="1200000", monthly_contribution="100000")
            m.mover(f, 800000)
        with freeze_time(JUNIO):
            m.relogin()
            m.mover(f, 500000, "withdrawals")
            assert m.cuota(f) == D("100000.00")
            m.mover(f, 40000)
            assert m.cuota(f) == D("60000.00")
            m.mover(f, 60000)
            assert m.cuota(f) is None
            m.mover(f, 30000, "withdrawals")  # lo aportado este mes sí se descuenta
            assert m.cuota(f) == D("30000.00")

    def test_retirar_ahorro_viejo_con_fecha_se_reparte_en_los_meses_que_quedan(self, mundo):
        """D56-7."""
        with freeze_time(MAYO):
            m = mundo()
            f = m.fondo(**META)
            m.mover(f, 600000)
        with freeze_time(JUNIO):
            m.relogin()
            m.mover(f, 200000, "withdrawals")
            assert m.cuota(f) == D("200000.00")  # (1.200.000 - 400.000) / 4
            m.mover(f, 150000)
            assert m.cuota(f) == D("50000.00")

    @pytest.mark.parametrize(
        ("movimientos", "esperado"),
        [([], 0), ([100], 100), ([-500], 0), ([-500, 100], 100), ([100, -500], 0), ([100, -30, 50], 120)],
    )
    def test_aportado_en_el_mes(self, movimientos, esperado):
        assert aportado_en_el_mes([D(x) for x in movimientos]) == D(esperado)


class TestPromedioDeEmergencia:
    """D56-3: solo sale del promedio la parte que cubrió el sobre."""

    def _tres_meses(self, mundo, cubierto):
        with freeze_time("2026-03-05 17:00:00"):
            m = mundo()
            f = m.fondo(kind="emergency", target_months=3)
            if cubierto:
                m.mover(f, cubierto)
            t = m.tx(900000, "2026-03-05", fund_id=f)
            m.tx(300000, "2026-03-05")
            m.tx(1200000, "2026-04-05")
            m.tx(1200000, "2026-05-05")
        return m, f, t

    @pytest.mark.parametrize(
        ("cubierto", "promedio"), [(100000, "1166666.67"), (900000, "900000.00"), (0, "1200000.00")]
    )
    def test_excluye_lo_cubierto(self, mundo, cubierto, promedio):
        m, f, _ = self._tres_meses(mundo, cubierto)
        with freeze_time(JUNIO):
            m.relogin()
            s = m.ver(f)
            assert D(s["monthly_expense_avg"]) == D(promedio)
            assert D(s["target_amount"]) == (D(promedio) * 3).quantize(D("0.01"))

    def test_un_gasto_con_mas_aplicado_que_monto_no_resta(self, mundo, db_session):
        """Dato anterior a esta fase: un gasto rebajado con el sobre archivado conservaba lo aplicado."""
        m, f, t = self._tres_meses(mundo, 900000)
        db_session.query(models.Transaction).filter(models.Transaction.id == t["id"]).update({"amount": D("300000")})
        db_session.commit()
        with freeze_time(JUNIO):
            m.relogin()
            assert D(m.ver(f)["monthly_expense_avg"]) == D("900000.00")


class TestPagado:
    """D56-4, D56-8 a D56-10 y D56-12."""

    @pytest.mark.parametrize(("monto", "pagado"), [(100000, False), (959999, False), (960000, True), (1100000, True)])
    def test_desde_el_80_por_ciento_de_la_meta(self, mundo, monto, pagado):
        with freeze_time(MAYO):
            m = mundo()
            f = m.fondo(**META)
            m.mover(f, monto)
            assert m.ver(f)["is_paid"] is False
        with freeze_time(JUNIO):
            m.relogin()
            m.tx(monto, "2026-06-10", fund_id=f)
            assert m.ver(f)["is_paid"] is pagado
            assert (f in m.propuesta()) is not pagado  # el reparto vuelve a proponer el del anticipo

    @freeze_time(MAYO)
    def test_cuenta_el_gasto_entero_aunque_el_sobre_cubra_una_parte(self, mundo):
        m = mundo()
        f = m.fondo(**META)
        m.mover(f, 700000)
        m.tx(1200000, "2026-05-10", fund_id=f)
        assert m.ver(f)["is_paid"] is True

    @freeze_time(MAYO)
    def test_con_saldo_no_esta_pagado(self, mundo):
        m = mundo()
        f = m.fondo(**META)
        m.mover(f, 1200000)
        t = m.tx(1200000, "2026-05-10", fund_id=f)
        m.editar(t, 1000000)
        assert m.ver(f)["is_paid"] is False
        m.mover(f, 200000, "withdrawals")
        assert m.ver(f)["is_paid"] is True

    @freeze_time(MAYO)
    def test_con_aporte_mensual_nunca(self, mundo):
        m = mundo()
        f = m.fondo(target_amount="100", monthly_contribution="10")
        m.mover(f, 100)
        m.tx(100, "2026-05-10", fund_id=f)
        assert m.ver(f)["is_paid"] is False

    @freeze_time(MAYO)
    def test_sin_meta_calculable_basta_con_vaciarlo(self, mundo):
        m = mundo()
        f = m.fondo(kind="emergency", target_months=3)
        m.mover(f, 100)
        m.tx(100, "2026-05-10", fund_id=f)
        assert m.ver(f)["target_amount"] is None
        assert m.ver(f)["is_paid"] is True

    @freeze_time(MAYO)
    def test_el_ano_siguiente_empieza_de_cero(self, mundo):
        m = mundo()
        f = m.fondo(**META)
        m.mover(f, 1200000)
        m.tx(1200000, "2026-05-10", fund_id=f)
        m.mover(f, 100000)
        m.tx(100000, "2026-05-10", fund_id=f)
        assert m.ver(f)["is_paid"] is False
        m.mover(f, 900000)
        m.tx(900000, "2026-05-10", fund_id=f)
        assert m.ver(f)["is_paid"] is True

    @freeze_time(MAYO)
    def test_borrar_o_desvincular_el_gasto_lo_deja_pendiente(self, mundo):
        m = mundo()
        f = m.fondo(**META)
        m.mover(f, 1200000)
        t = m.tx(1200000, "2026-05-10", fund_id=f)
        m.editar(t, 1200000, fund_id=None)
        assert m.ver(f)["is_paid"] is False
        m.editar(t, 1200000, fund_id=f)
        assert m.ver(f)["is_paid"] is True
        m.borrar(t)
        assert m.ver(f)["is_paid"] is False

    @pytest.mark.parametrize(
        ("movimientos", "pagado"),
        [
            ([(1200, None), (-1200, 1200)], True),
            # A cuotas: ninguna llega sola al 80 %.
            ([(300, None), (-300, 300)] * 3, False),
            ([(300, None), (-300, 300)] * 4, True),
            # Otro gasto después de quedar pagado no abre un ciclo; un aporte sí.
            ([(1200, None), (-1200, 1200), (-0, 50)], True),
            # ...salvo que se retire: aportar al sobre equivocado no lo reabre.
            ([(1200, None), (-1200, 1200), (50, None), (-50, None)], True),
            ([(1200, None), (-1200, 1200), (50, None), (-30, None)], False),
            ([(1200, None), (-1200, 1200), (50, None), (-30, 30), (-20, None)], False),
            # Un gasto subido después de otro aporte queda en su fecha original, antes del dinero que lo cubrió.
            ([(1000, None), (-1200, 1300), (200, None)], True),
            ([(1000, None), (-1200, 1300), (500, None), (-300, 300)], False),
            ([(1200, None), (-1200, 1200), (50, None)], False),
            ([(1200, None), (-1200, None)], False),
        ],
    )
    def test_ciclo_pagado(self, movimientos, pagado):
        pares = [(D(cambio), None if gasto is None else D(gasto)) for cambio, gasto in movimientos]
        assert ciclo_pagado(pares, D("1200")) is pagado


@freeze_time(MAYO)
class TestSobreArchivado:
    """D56-5 y D56-11: lo aplicado se corrige y el dinero queda libre en la cuenta."""

    def _archivado(self, mundo):
        m = mundo("1000.00")
        f = m.fondo(target_amount="1000", monthly_contribution="50")
        m.mover(f, 100)
        t = m.tx(100, "2026-05-09", fund_id=f)
        m.estado(f, "archive")
        assert m.libre() == D("900")
        return m, f, t

    def _aplicado(self, m, f):
        return [(D(g["amount"]), D(g["applied_amount"])) for g in m.ver(f)["linked_expenses"]]

    def test_rebajar_y_volver_a_subir(self, mundo):
        m, f, t = self._archivado(mundo)
        m.editar(t, 10)
        assert self._aplicado(m, f) == [(D(10), D(10))]
        assert (D(m.ver(f)["balance"]), m.libre()) == (D(0), D("990"))
        m.editar(t, 500)  # el sobre está en 0: el resto lo paga la cuenta
        assert self._aplicado(m, f) == [(D(500), D(10))]
        assert (D(m.ver(f)["balance"]), m.libre()) == (D(0), D("500"))

    def test_borrar(self, mundo):
        m, f, t = self._archivado(mundo)
        m.borrar(t)
        assert self._aplicado(m, f) == []
        assert (D(m.ver(f)["balance"]), m.libre()) == (D(0), D("1000"))

    def test_la_compensacion_no_es_un_retiro(self, mundo):
        """El mes de la corrección ya se habían aportado 100 de una cuota de 50: sigue cumplida."""
        m, f, t = self._archivado(mundo)
        m.editar(t, 10)
        m.estado(f, "unarchive")
        assert m.cuota(f) is None
        ultima = m.ver(f)["entries"][0]
        assert (ultima["type"], D(ultima["amount"]), ultima["transaction_id"]) == ("adjustment", D(-90), None)
        assert "archivado" in ultima["note"]

    def test_quitar_el_sobre_sigue_siendo_409(self, mundo):
        m, f, t = self._archivado(mundo)
        r = m.c.put(f"{TX}{t['id']}", json=m.body(100, "2026-05-09", fund_id=None), headers=m.h)
        assert r.status_code == 409


@pytest.mark.parametrize("seed", range(3))
def test_secuencia_aleatoria_contra_modelo(mundo, make_account, db_session, seed):
    with freeze_time("2026-06-15 17:00:00"):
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

    for paso in range(90):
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
                    if x != x0:
                        ap = min(x, funds[f0][1] + ap0)
                        if funds[f0][2]:  # archivado: lo liberado queda en la cuenta, no en el sobre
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

    def total(k):
        return sum(D(i["total"]) for i in s[k])

    assert total("committed") == committed, (ctx, s)
    assert total("free_to_spend") == sum(cta.values()) - committed, (ctx, s)
    b = ok(m.c.get("/api/v1/dashboard/budgets-progress", headers=m.h))[0]
    cubierto = sum(min(v[3], v[0]) for v in txs.values() if v[2])
    assert D(b["fund_covered"]) == cubierto, (ctx, b, cubierto)
    assert D(b["spent"]) + D(b["fund_covered"]) == sum(v[0] for v in txs.values()), (ctx, b)
