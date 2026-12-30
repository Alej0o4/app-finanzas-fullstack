"""Fase 57: presupuestos recurrentes y avisos (docs/specs/fase_57_spec.md)."""

from datetime import UTC, date, datetime
from decimal import Decimal as D

import pytest
from freezegun import freeze_time

from app.core import budget_alerts
from app.core.rate_limit import limiter
from app.core.security import get_current_user
from app.core.weekly_summary import run_weekly_summary_for_user
from app.main import app
from app.models import models

API = "/api/v1"
NOV, DIC, ENE = "2026-11-10 15:00:00", "2026-12-10 15:00:00", "2027-01-05 15:00:00"
CLAVE = ("category_id", "month", "year", "currency", "is_recurring", "amount_limit")


@pytest.fixture
def qa(client, db_session, register_and_login, monkeypatch):
    """La autenticación se reemplaza para poder mover el reloj sin que venza el token."""
    uid = register_and_login(email="fase57@example.com")["id"]
    monkeypatch.setitem(app.dependency_overrides, get_current_user, lambda: db_session.get(models.User, uid))
    monkeypatch.setattr("app.core.budget_alerts.SessionLocal", lambda: db_session)

    def pedir(metodo, ruta, **kw):
        limiter.reset()
        r = client.request(metodo, f"{API}/{ruta}", **kw)
        assert r.status_code in (200, 201, 204), r.text
        return r.json() if r.content else None

    class Q:
        user_id = uid
        cuenta = db_session.query(models.Account).filter_by(user_id=uid).one().id

        def cat(self, nombre="Comida QA"):
            return pedir("POST", "categories/", json={"name": nombre, "type": "expense"})["id"]

        def cuenta_en(self, moneda):
            cuerpo = {"name": moneda, "type": "cash", "currency": moneda, "balance": "0"}
            return pedir("POST", "accounts/", json=cuerpo)["id"]

        def gasto(self, monto, cat, fecha, cuenta=None):
            cuerpo = {"amount": str(monto), "type": "expense", "category_id": cat, "date": fecha}
            return pedir("POST", "transactions/", json=cuerpo | {"account_id": cuenta or self.cuenta})

        def presupuesto(self, cat, month, year=2026, limite="100", recurrente=False, moneda="COP"):
            cuerpo = {"category_id": cat, "month": month, "year": year, "amount_limit": limite}
            return pedir("POST", "budgets/", json=cuerpo | {"is_recurring": recurrente, "currency": moneda})

        def cambiar(self, p, **cambios):
            return pedir("PUT", f"budgets/{p['id']}", json={k: p[k] for k in CLAVE} | cambios)

        def mes(self, month, year=2026):
            return pedir("GET", "budgets/", params={"month": month, "year": year})

        def limites(self, month, year=2026):
            return sorted(D(b["amount_limit"]) for b in self.mes(month, year))

        def vaciar_bandeja(self):
            pedir("PATCH", "notifications/read-all")
            pedir("DELETE", "notifications/read")

        def avisos(self):
            items = pedir("GET", "notifications/")["items"]
            return [a for a in reversed(items)]

        def tipos(self):
            return [int(a["type"].removeprefix("budget_threshold_")) for a in self.avisos()]

        def job(self):
            budget_alerts.run_budget_alerts_job()

        def pedir(self, *a, **kw):
            return pedir(*a, **kw)

    return Q()


class TestPropagarElLimite:
    """D57-1 y D57-12 (QA-047)."""

    def test_los_meses_ya_abiertos_reciben_el_limite_nuevo(self, qa):
        cat = qa.cat()
        with freeze_time(DIC):
            dic = qa.presupuesto(cat, 12, recurrente=True)
            assert qa.limites(1, 2027) == [D(100)]  # el ▶ de /budgets
            qa.cambiar(dic, amount_limit="300")
            assert qa.limites(1, 2027) == [D(300)]
        with freeze_time(ENE):
            [ene] = qa.pedir("GET", "dashboard/budgets-progress")
        assert D(ene["amount_limit"]) == D(300)

    def test_no_toca_los_ajustados_a_mano_ni_otras_series_ni_meses_anteriores(self, qa):
        cat, otra = qa.cat(), qa.cat("Otra QA")
        with freeze_time(NOV):
            qa.presupuesto(cat, 11, recurrente=True)
        with freeze_time(DIC):
            [dic] = qa.mes(12)
            for c, moneda in ((otra, "COP"), (cat, "USD")):
                qa.presupuesto(c, 12, recurrente=True, moneda=moneda)
            [ene] = [b for b in qa.mes(1, 2027) if (b["category_id"], b["currency"]) == (cat, "COP")]
            qa.mes(2, 2027)
            qa.cambiar(ene, amount_limit="150")  # febrero lo hereda
            qa.cambiar(dic, amount_limit="300")
            assert qa.limites(11) == [D(100)]
            assert qa.limites(12) == [D(100), D(100), D(300)]
            assert qa.limites(1, 2027) == [D(100), D(100), D(150)]
            assert qa.limites(2, 2027) == [D(100), D(100), D(150)]

    @pytest.mark.parametrize("cambios", [{"is_recurring": False}, {"currency": "USD"}])
    def test_solo_si_sigue_siendo_la_misma_serie(self, qa, cambios):
        cat = qa.cat()
        with freeze_time(DIC):
            dic = qa.presupuesto(cat, 12, recurrente=True)
            qa.mes(1, 2027)
            qa.cambiar(dic, amount_limit="300", **cambios)
            assert D(100) in qa.limites(1, 2027)

    def test_no_alcanza_una_serie_que_empezo_despues_de_cortar_esta(self, qa):
        cat = qa.cat()
        with freeze_time("2026-10-10 15:00:00"):
            octubre = qa.presupuesto(cat, 10, recurrente=True)
            qa.presupuesto(cat, 11)  # sin repetir: la serie termina aquí
            qa.presupuesto(cat, 12, recurrente=True)
            qa.cambiar(octubre, amount_limit="50")
            assert [qa.limites(m) for m in (10, 11, 12)] == [[D(50)], [D(100)], [D(100)]]

    def test_el_mes_que_recibe_el_limite_puede_volver_a_avisar(self, qa):
        cat = qa.cat()
        with freeze_time(DIC):
            dic = qa.presupuesto(cat, 12, recurrente=True)
            qa.gasto(100, cat, "2027-01-02")  # un gasto de enero ya registrado
            assert qa.tipos() == [100]
            qa.cambiar(dic, amount_limit="200")
            qa.gasto(100, cat, "2027-01-03")
            assert qa.tipos() == [100, 100]


class TestMesCerrado:
    """D57-2 y D57-11."""

    def test_abrirlo_no_crea_presupuestos(self, qa):
        cat = qa.cat()
        with freeze_time("2026-10-10 15:00:00"):
            qa.presupuesto(cat, 10, recurrente=True)
        with freeze_time(DIC):
            assert qa.mes(11) == []
            assert qa.limites(12) == [D(100)]

    def test_el_mes_actual_es_el_de_la_zona_del_usuario(self, qa):
        cat = qa.cat()
        with freeze_time("2026-10-10 15:00:00"):
            qa.presupuesto(cat, 10, recurrente=True)
        with freeze_time("2026-12-01 03:00:00"):  # en Bogotá sigue siendo 30 de noviembre
            assert qa.limites(11) == [D(100)]


class TestLapidaAlMover:
    """D57-3 (QA-053)."""

    @pytest.mark.parametrize("cambio", ["category_id", "currency", "month"])
    def test_el_original_no_reaparece_ese_mes_y_si_el_siguiente(self, qa, cambio):
        a, b = qa.cat(), qa.cat("Transporte QA")
        with freeze_time(NOV):
            qa.presupuesto(a, 11, recurrente=True)
        cambios = {
            "category_id": {"category_id": b},
            "currency": {"currency": "USD"},
            "month": {"month": 2, "year": 2027},
        }
        with freeze_time(DIC):
            [dic] = qa.mes(12)
            qa.cambiar(dic, **cambios[cambio])
            assert len(qa.mes(12)) == (0 if cambio == "month" else 1)
            assert (a, "COP") in {(p["category_id"], p["currency"]) for p in qa.mes(1, 2027)}
            # Y se puede volver a crear a mano en el hueco.
            qa.presupuesto(a, 12)

    def test_chocar_con_otro_presupuesto_no_deja_lapida(self, qa, client):
        a, b = qa.cat(), qa.cat("Transporte QA")
        with freeze_time(DIC):
            dic = qa.presupuesto(a, 12, recurrente=True)
            qa.presupuesto(b, 12)
            cuerpo = {k: dic[k] for k in CLAVE} | {"category_id": b}
            assert client.put(f"{API}/budgets/{dic['id']}", json=cuerpo).status_code == 400
            assert len(qa.mes(12)) == 2


class TestMemoriaDelAviso:
    """D57-4 (QA-054 y decisión 6)."""

    @freeze_time(DIC)
    def test_vaciar_la_bandeja_no_repite_el_aviso(self, qa):
        cat = qa.cat()
        qa.presupuesto(cat, 12)
        qa.gasto(110, cat, "2026-12-09")
        qa.vaciar_bandeja()
        qa.gasto(1, cat, "2026-12-09")
        qa.job()
        assert qa.avisos() == []

    @freeze_time(DIC)
    def test_primero_80_y_luego_100(self, qa):
        cat = qa.cat()
        qa.presupuesto(cat, 12)
        qa.gasto(80, cat, "2026-12-09")
        qa.gasto(5, cat, "2026-12-09")
        qa.gasto(15, cat, "2026-12-09")
        qa.gasto(1, cat, "2026-12-09")
        assert qa.tipos() == [80, 100]

    @freeze_time(DIC)
    def test_subir_el_limite_y_volver_a_pasarlo_avisa(self, qa):
        cat = qa.cat()
        p = qa.presupuesto(cat, 12)
        qa.gasto(110, cat, "2026-12-09")
        qa.cambiar(p, amount_limit="200")
        qa.gasto(5, cat, "2026-12-09")
        assert qa.tipos() == [100]
        qa.gasto(100, cat, "2026-12-09")
        assert qa.tipos() == [100, 100]
        assert "200.00" in qa.avisos()[1]["body"]

    @freeze_time(DIC)
    def test_guardar_sin_cambios_no_lo_reinicia(self, qa):
        cat = qa.cat()
        p = qa.presupuesto(cat, 12)
        qa.gasto(110, cat, "2026-12-09")
        qa.cambiar(p, is_recurring=True)
        qa.gasto(1, cat, "2026-12-09")
        assert qa.tipos() == [100]

    @pytest.mark.parametrize("cambio", ["month", "category_id", "currency"])
    def test_un_presupuesto_movido_vuelve_a_avisar(self, qa, cambio):
        a, b = qa.cat(), qa.cat("Transporte QA")
        with freeze_time(DIC):
            p = qa.presupuesto(a, 12)
            qa.gasto(100, a, "2026-12-09")
            cat, cuenta = a, None
            if cambio == "month":
                qa.cambiar(p, month=11)
            elif cambio == "category_id":
                qa.cambiar(p, category_id=b)
                cat = b
            else:
                qa.cambiar(p, currency="USD")
                cuenta = qa.cuenta_en("USD")
            qa.gasto(100, cat, "2026-11-09" if cambio == "month" else "2026-12-09", cuenta)
            assert qa.tipos() == [100, 100]


class TestFechaFuturaYJob:
    """D57-5 y D57-13 (QA-055)."""

    def test_avisa_cuando_llega_el_dia_y_una_sola_vez(self, qa):
        cat = qa.cat()
        with freeze_time(DIC):
            qa.presupuesto(cat, 12)
            qa.gasto(100, cat, "2026-12-20")
            qa.job()
            assert qa.avisos() == []
        with freeze_time("2026-12-20 18:00:00"):
            qa.job()
            qa.job()
            assert qa.tipos() == [100]

    def test_no_reevalua_meses_cerrados(self, qa):
        cat = qa.cat()
        with freeze_time(NOV):
            qa.presupuesto(cat, 11)
            qa.gasto(100, cat, "2026-11-20")
        with freeze_time(DIC):
            qa.job()
            assert qa.avisos() == []

    @freeze_time(DIC)
    def test_el_fallo_de_un_usuario_no_detiene_a_los_demas(self, qa, monkeypatch, register_and_login):
        otro = register_and_login(email="fase57-otro@example.com")["id"]
        evaluados = []

        def _evaluar(_db, user_id, *_a):
            evaluados.append(user_id)
            raise RuntimeError("boom")

        monkeypatch.setattr(budget_alerts, "evaluate_budget_thresholds_for_category", _evaluar)
        qa.job()
        assert {qa.user_id, otro} <= set(evaluados)

    def test_queda_programado_cada_hora_y_al_arrancar(self):
        from apscheduler.schedulers.background import BackgroundScheduler

        from app.main import programar_avisos_de_presupuesto

        scheduler = BackgroundScheduler()
        antes = datetime.now(UTC)
        programar_avisos_de_presupuesto(scheduler)
        scheduler.start(paused=True)
        try:
            job = scheduler.get_job("budget_alerts")
            assert antes <= job.next_run_time <= datetime.now(UTC)
            siguiente = job.trigger.get_next_fire_time(None, datetime(2026, 12, 10, 15, 1, tzinfo=UTC))
            assert siguiente == datetime(2026, 12, 10, 16, tzinfo=UTC)
        finally:
            scheduler.shutdown(wait=False)


class TestTextoDelAviso:
    """D57-6 y D57-15 (QA-056)."""

    @pytest.mark.parametrize(
        ("hoy", "gasto", "esperado"),
        [(DIC, "2026-12-09", "Comida QA"), (DIC, "2026-11-09", "Comida QA de noviembre"),
         (ENE, "2026-12-09", "Comida QA de diciembre de 2026")],
    )  # fmt: skip
    def test_nombra_el_mes_si_no_es_el_actual(self, qa, hoy, gasto, esperado):
        cat = qa.cat()
        with freeze_time(hoy):
            dia = date.fromisoformat(gasto)
            qa.presupuesto(cat, dia.month, dia.year)
            qa.gasto(110, cat, gasto)
            [aviso] = qa.avisos()
        assert aviso["title"] == f"Superaste tu presupuesto de {esperado}"
        assert aviso["body"] == f"Ya vas por el 110% del presupuesto de {esperado} (límite 100.00 COP)."

    @freeze_time(DIC)
    def test_trunca_el_porcentaje(self, qa):
        cat = qa.cat()
        qa.presupuesto(cat, 12, limite="1000000")
        qa.gasto("799999.99", cat, "2026-12-09")
        assert qa.avisos() == []
        qa.gasto("196000", cat, "2026-12-09")
        [aviso] = qa.avisos()
        assert aviso["type"] == "budget_threshold_80"
        assert "por el 99%" in aviso["body"]


class TestResumenSemanal:
    """D57-7 y D57-14 (decisión 11)."""

    @pytest.mark.parametrize(
        ("monedas", "texto"),
        [
            ([], "La semana pasada no registraste gastos — ¿todo tranquilo?"),
            (["USD"], "La semana pasada no registraste gastos en COP, pero sí en USD."),
            (["USD", "EUR"], "La semana pasada no registraste gastos en COP, pero sí en EUR y USD."),
        ],
    )
    @freeze_time(DIC)
    def test_con_gastos_solo_en_otra_moneda(self, qa, db_session, monedas, texto):
        cat = qa.cat()
        for moneda in monedas:
            qa.gasto(10, cat, "2026-12-03", qa.cuenta_en(moneda))
        user = db_session.get(models.User, qa.user_id)
        run_weekly_summary_for_user(db_session, user, datetime(2026, 12, 6, 12, tzinfo=UTC))
        [aviso] = qa.avisos()
        assert aviso["body"] == texto


def test_deshacer_un_cambio_de_mes_no_deja_sin_presupuesto_el_mes_equivocado(qa):
    """D57-17: volver a un mes anterior no deja lápida; ese mes lo genera la propia serie."""
    cat = qa.cat()
    with freeze_time(DIC):
        dic = qa.presupuesto(cat, 12, recurrente=True)
        enero = qa.cambiar(dic, month=1, year=2027)
        qa.cambiar(enero, month=12, year=2026)
        assert qa.limites(12) == [D(100)]
        assert qa.limites(1, 2027) == [D(100)]


def test_el_dashboard_abre_un_mes_anterior_a_2020(qa):
    params = {"month": 12, "year": 2019}
    assert qa.pedir("GET", "dashboard/budgets-progress", params=params) == []
