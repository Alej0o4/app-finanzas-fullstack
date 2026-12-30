"""Un solo aviso aunque el job y un gasto evalúen a la vez (Fase 57, D57-10). Postgres real."""

import threading
from datetime import UTC, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from app.core import budget_alerts
from app.models import models

pytestmark = pytest.mark.concurrencia

TZ = ZoneInfo("America/Bogota")


@pytest.fixture
def pasado(real_client, real_session_factory, real_register_and_login, real_make_account):
    """Presupuesto del mes al 110 %, todavía sin aviso."""
    usuario = real_register_and_login(email="avisos57@example.com")
    cuenta = real_make_account(usuario["headers"], balance="1000.00")
    r = real_client.post("/api/v1/categories/", json={"name": "C57", "type": "expense"}, headers=usuario["headers"])
    hoy = datetime.now(UTC).astimezone(TZ)
    with real_session_factory() as db:
        p = models.Budget(
            amount_limit=Decimal("100"), currency="COP", month=hoy.month, year=hoy.year,
            user_id=usuario["id"], category_id=r.json()["id"],
        )  # fmt: skip
        gasto = models.Transaction(
            amount=Decimal("110"), currency="COP", type="expense", date=datetime.now(UTC),
            user_id=usuario["id"], account_id=cuenta["id"], category_id=r.json()["id"],
        )  # fmt: skip
        db.add_all([p, gasto])
        db.commit()
        return usuario["id"], p.id, hoy, usuario["headers"]


def _avisos(sesion, budget_id):
    with sesion() as db:
        return db.query(models.Notification).filter_by(budget_id=budget_id).count()


def test_ocho_evaluaciones_a_la_vez_avisan_una_vez(pasado, real_session_factory, monkeypatch):
    user_id, budget_id, hoy, _ = pasado
    barrera = threading.Barrier(8)
    marcar = budget_alerts._marcar_avisado
    errores = []

    def _marcar_juntos(*a):
        barrera.wait(timeout=20)  # todos ya leyeron el presupuesto sin avisar
        return marcar(*a)

    monkeypatch.setattr(budget_alerts, "_marcar_avisado", _marcar_juntos)

    def _evaluar():
        try:
            with real_session_factory() as db:
                budget_alerts.evaluate_budget_thresholds_for_category(db, user_id, None, hoy.month, hoy.year, TZ, None)
        except Exception as exc:
            errores.append(exc)

    hilos = [threading.Thread(target=_evaluar) for _ in range(8)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    assert errores == []
    assert _avisos(real_session_factory, budget_id) == 1


def test_si_el_limite_cambia_durante_la_evaluacion_no_avisa_con_el_viejo(pasado, real_session_factory, monkeypatch):
    user_id, budget_id, hoy, _ = pasado
    marcar = budget_alerts._marcar_avisado

    def _cambia_antes(db, presupuesto, umbral):
        with real_session_factory() as otra:
            otra.query(models.Budget).filter_by(id=budget_id).update({"amount_limit": Decimal("500")})
            otra.commit()
        return marcar(db, presupuesto, umbral)

    monkeypatch.setattr(budget_alerts, "_marcar_avisado", _cambia_antes)
    with real_session_factory() as db:
        budget_alerts.evaluate_budget_thresholds_for_category(db, user_id, None, hoy.month, hoy.year, TZ, None)
        db.rollback()
        assert db.get(models.Budget, budget_id).alerted_threshold == 0
    assert _avisos(real_session_factory, budget_id) == 0


def test_cambiar_el_limite_borra_un_aviso_marcado_a_la_vez(pasado, real_client, real_session_factory, monkeypatch):
    """El job marca 100 después de que el PUT leyó la fila: el límite nuevo tiene que poder avisar."""
    from app.api import budgets

    _, budget_id, hoy, headers = pasado
    hilos = []

    def _marcar():
        with real_session_factory() as db:
            db.query(models.Budget).filter_by(id=budget_id, amount_limit=Decimal("100")).update(
                {"alerted_threshold": 100}
            )
            db.commit()

    def _interpuesta(*criterios):
        hilos.append(threading.Thread(target=_marcar))
        hilos[0].start()
        hilos[0].join(timeout=2)  # con la fila bloqueada, espera al PUT
        return or_de_verdad(*criterios)

    or_de_verdad = budgets.or_
    monkeypatch.setattr(budgets, "or_", _interpuesta)
    with real_session_factory() as db:
        categoria = db.get(models.Budget, budget_id).category_id
    r = real_client.put(
        f"/api/v1/budgets/{budget_id}",
        headers=headers,
        json={"category_id": categoria, "month": hoy.month, "year": hoy.year, "currency": "COP", "amount_limit": "300"},
    )
    assert r.status_code == 200, r.text
    hilos[0].join()
    with real_session_factory() as db:
        p = db.get(models.Budget, budget_id)
        assert (p.amount_limit, p.alerted_threshold) == (Decimal("300"), 0)
