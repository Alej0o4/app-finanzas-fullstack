# ruff: noqa: B023, E731, RUF005
"""QA (área 4, Cifras y períodos). Los tests que FALLAN reproducen un hallazgo: el assert expresa lo correcto."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from freezegun import freeze_time

from app.core.rate_limit import limiter
from app.core.security import get_current_user
from app.main import app
from app.models import models

API = "/api/v1"
D = Decimal


@pytest.fixture
def qa(client, db_session, register_and_login):
    """Usuario COP/Bogotá; la autenticación se reemplaza para poder mover el reloj sin que venza el token."""
    u = register_and_login(email="qa-cifras@example.com")
    user = db_session.get(models.User, u["id"])
    app.dependency_overrides[get_current_user] = lambda: db_session.get(models.User, u["id"])
    cuenta = db_session.query(models.Account).filter_by(user_id=user.id).one()

    class Q:
        uid = user.id
        acc = cuenta.id

        def cat(self, name, type="expense"):
            r = client.post(f"{API}/categories/", json={"name": name, "type": type})
            assert r.status_code == 200, r.text
            return r.json()["id"]

        def tx(self, amount, category_id, when, type="expense", account_id=None, **extra):
            limiter.reset()
            r = client.post(
                f"{API}/transactions/",
                json={
                    "amount": str(amount),
                    "type": type,
                    "category_id": category_id,
                    "account_id": account_id or self.acc,
                    "date": when,
                    **extra,
                },
            )
            assert r.status_code == 200, r.text
            return r.json()

        def budget(self, cat, month, year, limit="100.00", recurring=False, currency="COP"):
            r = client.post(
                f"{API}/budgets/",
                json={
                    "category_id": cat,
                    "month": month,
                    "year": year,
                    "amount_limit": limit,
                    "is_recurring": recurring,
                    "currency": currency,
                },
            )
            assert r.status_code == 200, r.text
            return r.json()

        def get(self, path, **params):
            r = client.get(f"{API}/{path}", params=params)
            assert r.status_code == 200, f"{path} {r.status_code} {r.text}"
            return r.json()

        def put(self, path, body, status=200):
            r = client.put(f"{API}/{path}", json=body)
            assert r.status_code == status, r.text
            return r.json()

        def patch_prefs(self, **body):
            r = client.patch(f"{API}/users/me/preferences", json=body)
            assert r.status_code == 200, r.text

        def delete(self, path):
            r = client.delete(f"{API}/{path}")
            assert r.status_code in (200, 204), r.text

        def notifs(self):
            return db_session.query(models.Notification).filter_by(user_id=self.uid).all()

    return Q()


def _cop(lista):
    return next((D(x["total"]) for x in lista if x["currency"] == "COP"), D(0))


# H1 ----------------------------------------------------------------------------------------------
def test_h1_ver_el_mes_siguiente_no_congela_el_monto_recurrente(qa):
    """BUSINESS_RULES/API_CONTRACT: editar el monto de la fila recurrente del mes actual es el monto de los futuros."""
    cat = qa.cat("Mercado QA")
    with freeze_time("2026-12-10 15:00:00"):
        dic = qa.budget(cat, 12, 2026, "100.00", recurring=True)
        qa.get("budgets/", month=1, year=2027)  # el ▶ de /budgets
        qa.put(
            f"budgets/{dic['id']}",
            {
                **{k: dic[k] for k in ("category_id", "month", "year", "currency", "is_recurring")},
                "amount_limit": "300.00",
            },
        )
    with freeze_time("2027-01-05 15:00:00"):
        ene = qa.get("dashboard/budgets-progress")
    assert [D(b["amount_limit"]) for b in ene] == [D("300.00")]


def test_h1b_navegar_a_un_mes_cerrado_no_crea_presupuestos(qa):
    """Fase 29 US18: el histórico muestra los presupuestos que existían."""
    cat = qa.cat("Mercado QA")
    with freeze_time("2026-10-10 15:00:00"):
        qa.budget(cat, 10, 2026, recurring=True)
    with freeze_time("2026-12-10 15:00:00"):  # noviembre nunca se abrió
        antes = qa.get("dashboard/budgets-progress", year=2026, month=11)
        qa.get("budgets/", month=11, year=2026)  # el ◀ de /budgets
        despues = qa.get("dashboard/budgets-progress", year=2026, month=11)
    assert antes == [] and despues == []


# H2 ----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("cambio", ["category_id", "currency", "month"])
def test_h2_editar_serie_recurrente_no_resucita_la_original(qa, cambio):
    a, b = qa.cat("Comida QA"), qa.cat("Transporte QA")
    with freeze_time("2026-11-10 15:00:00"):
        qa.budget(a, 11, 2026, recurring=True)
    with freeze_time("2026-12-10 15:00:00"):
        [dic] = qa.get("budgets/", month=12, year=2026)
        body = {k: dic[k] for k in ("category_id", "month", "year", "currency", "is_recurring", "amount_limit")}
        body.update(
            {"category_id": {"category_id": b}, "currency": {"currency": "USD"}, "month": {"month": 1, "year": 2027}}[
                cambio
            ]
        )
        qa.put(f"budgets/{dic['id']}", body)
        filas = qa.get("budgets/", month=12, year=2026)
    assert len(filas) == (0 if cambio == "month" else 1), filas


# H3 ----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("cambio", ["month", "category_id", "currency"])
def test_h3_presupuesto_reutilizado_vuelve_a_avisar(qa, cambio):
    a, b = qa.cat("Comida QA"), qa.cat("Transporte QA")
    with freeze_time("2026-11-10 15:00:00"):
        pres = qa.budget(a, 11, 2026)
        qa.tx("100.00", a, "2026-11-09")
        assert [n.type for n in qa.notifs()] == ["budget_threshold_100"]
    with freeze_time("2026-12-10 15:00:00"):
        body = {k: pres[k] for k in ("category_id", "month", "year", "currency", "is_recurring", "amount_limit")}
        cat, acc = a, None
        if cambio == "month":
            body["month"] = 12
        elif cambio == "category_id":
            body.update(category_id=b, month=12)
            cat = b
        else:
            body.update(currency="USD", month=12)
            from fastapi.testclient import TestClient

            usd = TestClient(app).post(
                f"{API}/accounts/", json={"name": "usd", "type": "cash", "currency": "USD", "balance": "0"}
            )
            acc = usd.json()["id"]
        qa.put(f"budgets/{pres['id']}", body)
        qa.tx("100.00", cat, "2026-12-09", account_id=acc)
        [fila] = [f for f in qa.get("dashboard/budgets-progress") if f["budget_id"] == pres["id"]]
        assert D(fila["spent"]) == D("100.00")
    assert len(qa.notifs()) == 2, "el presupuesto de diciembre está al 100 % y no avisó"


# H4 ----------------------------------------------------------------------------------------------
def test_h4_gasto_fechado_hoy_coincide_en_summary_categorias_y_presupuesto(qa):
    """I7: gasto anotado ayer con fecha de mañana (queda a las 12:00 locales); hoy a las 09:00."""
    cat = qa.cat("Arriendo QA")
    with freeze_time("2026-12-14 15:00:00"):  # 10:00 en Bogotá
        qa.budget(cat, 12, 2026, "100.00")
        qa.tx("90.00", cat, "2026-12-15")
    with freeze_time("2026-12-15 14:00:00"):  # 09:00 del 15 en Bogotá
        s = qa.get("dashboard/summary")
        dona = qa.get("dashboard/category-distribution", start_date="2026-12-01", end_date="2026-12-15")
        serie = qa.get("dashboard/cashflow-series", start_date="2026-12-01", end_date="2026-12-15")
        [p] = qa.get("dashboard/budgets-progress")
        mensual = qa.get(f"accounts/{qa.acc}/monthly-summary")
    cifras = {
        "summary": _cop(s["monthly_expense_by_currency"]),
        "dona": sum((D(x["total"]) for x in dona), D(0)),
        "serie": D(serie["total_expense"]),
        "presupuesto": D(p["spent"]),
        "cuenta": D(mensual["monthly_expense"]),
    }
    assert len(set(cifras.values())) == 1, cifras


def test_h5_gasto_con_fecha_futura_termina_avisando(qa):
    """El gasto programado llega a su día y el presupuesto queda al 100 %: ¿hay aviso?"""
    cat = qa.cat("Arriendo QA")
    with freeze_time("2026-12-10 15:00:00"):
        qa.budget(cat, 12, 2026, "100.00")
        qa.tx("100.00", cat, "2026-12-20")
    with freeze_time("2026-12-21 15:00:00"):
        [p] = qa.get("dashboard/budgets-progress")
    assert D(p["percentage"]) == 100
    assert len(qa.notifs()) == 1


# Sondas: borrado lógico y sobres ------------------------------------------------------------------
def test_sonda_borrados_no_entran_en_min_ni_promedio(qa):
    cat = qa.cat("X QA")
    with freeze_time("2026-12-10 15:00:00"):
        t = qa.tx("500.00", cat, "2026-03-10")
        qa.tx("60.00", cat, "2026-11-10")
        qa.delete(f"transactions/{t['id']}")
        assert qa.get("dashboard/summary")["first_transaction_month"] == "2026-11"
        prom = qa.get("dashboard/category-monthly-average", category_id=cat, period_start="2026-12-01")
    assert (D(prom["average"]), prom["months"]) == (D("60.00"), 1)


def test_sonda_gasto_borrado_con_sobre_archivado_no_descuenta_presupuesto(qa, client):
    cat = qa.cat("X QA")
    with freeze_time("2026-12-10 15:00:00"):
        qa.budget(cat, 12, 2026, "100.00")
        qa.tx("1000.00", qa.cat("Ingreso QA", "income"), "2026-12-01", type="income")
        f = client.post(
            f"{API}/funds/", json={"name": "s", "kind": "goal", "account_id": qa.acc, "target_amount": "500.00"}
        )
        assert f.status_code in (200, 201), f.text
        fid = f.json()["id"]
        r = client.post(f"{API}/funds/{fid}/contributions", json={"amount": "500.00"})
        assert r.status_code in (200, 201), r.text
        t = qa.tx("80.00", cat, "2026-12-10", fund_id=fid)
        qa.tx("30.00", cat, "2026-12-09")
        r = client.post(f"{API}/funds/{fid}/withdrawals", json={"amount": "420.00"})
        assert r.status_code in (200, 201), r.text
        r = client.post(f"{API}/funds/{fid}/archive")
        assert r.status_code == 200, r.text
        qa.delete(f"transactions/{t['id']}")
        [p] = qa.get("dashboard/budgets-progress")
    assert (D(p["spent"]), D(p["fund_covered"])) == (D("30.00"), D("0.00")), p


# Barridos que pasan (verificación independiente) -------------------------------------------------
ZONAS = [
    "America/Bogota",
    "America/Santiago",
    # America/Havana aparte (H6: tzdata de Python y de Postgres difieren desde nov-2026)
    "Africa/Cairo",
    "Asia/Kathmandu",
    "Australia/Lord_Howe",
    "America/St_Johns",
    "Pacific/Kiritimati",
    "Pacific/Pago_Pago",
]


def _instantes(rng):
    """Instantes pegados a medianoches, cambios de hora, fin de mes/año, más aleatorios."""
    bases = [
        datetime(2025, 12, 31),
        datetime(2026, 1, 1),
        datetime(2026, 3, 1),
        datetime(2026, 4, 5),
        datetime(2026, 4, 24),
        datetime(2026, 9, 6),
        datetime(2026, 10, 30),
        datetime(2026, 11, 1),
        datetime(2026, 12, 1),
    ]
    for _ in range(130):
        base = rng.choice(bases).replace(tzinfo=UTC)
        yield base + timedelta(
            minutes=rng.choice([-1, 0, 1, 15, 30, 45]) + 15 * rng.randrange(-96, 96), seconds=rng.choice([0, 59])
        )
    for _ in range(70):
        yield datetime(2025, 10, 1, tzinfo=UTC) + timedelta(minutes=rng.randrange(0, 60 * 24 * 450))


@pytest.mark.parametrize("semilla", [1, 2])
def test_barrido_agregados_contra_python_puro_y_entre_si(qa, db_session, semilla):
    import random
    from zoneinfo import ZoneInfo

    from app.core.weekly_summary import build_weekly_summary

    rng = random.Random(semilla)
    cats = [qa.cat(f"c{i}") for i in range(3)]
    inc = qa.cat("inc", "income")
    filas = []
    with freeze_time("2027-01-20 15:00:00"):
        for t in _instantes(rng):
            tipo = rng.choice(["expense", "expense", "income"])
            cat = rng.choice(cats + [inc])
            monto = D(rng.randrange(1, 100000)) / 100
            qa.tx(monto, cat, t.isoformat(), type=tipo)
            filas.append((t, tipo, cat, monto))
        for c in cats:
            for y, m in [(2025, 12), (2026, 9), (2026, 12)]:
                qa.budget(c, m, y, "1000.00")

        for zona in ZONAS:
            qa.patch_prefs(timezone=zona)
            tz = ZoneInfo(zona)
            local = [(t.astimezone(tz).date(), tipo, cat, m) for t, tipo, cat, m in filas]

            def suma(pred, tipo):
                return sum((m for d, tp, c, m in local if tp == tipo and pred(d, c)), D(0))

            for y, m in [(2025, 12), (2026, 3), (2026, 4), (2026, 9), (2026, 10), (2026, 11), (2026, 12)]:
                ini = date(y, m, 1)
                fin = date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1)
                en_mes = lambda d, c: (d.year, d.month) == (y, m)
                gasto, ingreso = suma(en_mes, "expense"), suma(en_mes, "income")
                s = qa.get("dashboard/summary", year=y, month=m)
                assert _cop(s["monthly_expense_by_currency"]) == gasto, (zona, y, m)
                assert _cop(s["monthly_income_by_currency"]) == ingreso, (zona, y, m)
                serie = qa.get("dashboard/cashflow-series", start_date=str(ini), end_date=str(fin))
                esperado = {}
                for d, tp, _c, mt in local:
                    if (d.year, d.month) == (y, m):
                        esperado.setdefault(str(d), {"income": D(0), "expense": D(0)})[tp] += mt
                obtenido = {
                    b["date_label"]: {"income": D(b["income"]), "expense": D(b["expense"])} for b in serie["buckets"]
                }
                assert obtenido == esperado, (zona, y, m)
                assert D(serie["total_expense"]) == gasto and D(serie["net"]) == ingreso - gasto
                dona = qa.get("dashboard/category-distribution", start_date=str(ini), end_date=str(fin))
                assert sum((D(x["total"]) for x in dona), D(0)) == gasto
                neto = qa.get("dashboard/category-distribution", start_date=str(ini), end_date=str(fin), neto=True)
                for x in neto:
                    cid = x["category_id"]
                    f = lambda d, c: en_mes(d, c) and c == cid
                    assert D(x["total"]) == suma(f, "expense") - suma(f, "income")
                mov = qa.get("movements/", start_date=str(ini), end_date=str(fin), limit=1000)
                assert sum((D(i["amount"]) for i in mov["items"] if i["type"] == "expense"), D(0)) == gasto
                for p in qa.get("dashboard/budgets-progress", year=y, month=m):
                    cid = p["category_id"]
                    assert D(p["spent"]) == suma(lambda d, c: en_mes(d, c) and c == cid, "expense"), (zona, y, m)
                    assert D(p["remaining"]) == D(p["amount_limit"]) - D(p["spent"])

            anual = qa.get("dashboard/cashflow-series", start_date="2026-01-01", end_date="2026-12-31", period="month")
            assert D(anual["total_expense"]) == suma(lambda d, c: d.year == 2026, "expense"), zona
            for b in anual["buckets"]:
                assert D(b["expense"]) == suma(lambda d, c: d.strftime("%Y-%m") == b["date_label"], "expense")
            for cid in cats:
                prom = qa.get("dashboard/category-monthly-average", category_id=cid, period_start="2026-12-15")
                v = suma(lambda d, c: c == cid and date(2026, 6, 1) <= d < date(2026, 12, 1), "expense")
                assert D(prom["average"]) == (v / prom["months"]).quantize(D("0.01"), rounding="ROUND_HALF_UP")
            user = db_session.get(models.User, qa.uid)
            for lunes in [date(2025, 12, 29), date(2026, 3, 30), date(2026, 8, 31), date(2026, 10, 26)]:
                ref = datetime.combine(lunes + timedelta(days=3), datetime.min.time().replace(hour=12), tzinfo=tz)
                r = build_weekly_summary(db_session, user, ref)
                assert r["total"] == suma(lambda d, c: lunes <= d < lunes + timedelta(days=7), "expense"), (zona, lunes)


def test_h6_serie_y_summary_usan_el_mismo_dia_local_en_havana(qa):
    """Depende de las tzdata instaladas: Python (app) y Postgres discrepan para diciembre de 2026."""
    qa.patch_prefs(timezone="America/Havana")
    cat = qa.cat("X QA")
    with freeze_time("2027-01-10 15:00:00"):
        qa.tx("50.00", cat, "2026-12-01T04:30:00+00:00")
        s = qa.get("dashboard/summary", year=2026, month=12)
        serie = qa.get("dashboard/cashflow-series", start_date="2026-12-01", end_date="2026-12-31")
    assert _cop(s["monthly_expense_by_currency"]) == D("50.00")
    assert [b["date_label"][:7] for b in serie["buckets"]] == ["2026-12"], serie["buckets"]
