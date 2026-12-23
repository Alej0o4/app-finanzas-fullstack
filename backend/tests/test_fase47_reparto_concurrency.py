"""Concurrencia real del reparto de un ingreso contra Postgres (Fase 47, D47-13)."""

import threading
from decimal import Decimal

import pytest

from app.models import models

pytestmark = pytest.mark.concurrencia

URL = "/api/v1/funds/"


@pytest.fixture
def preparar(real_client, real_register_and_login, real_make_account, real_make_category):
    def _preparar(email: str):
        h = real_register_and_login(email=email)["headers"]
        cuenta = real_make_account(h, balance="1000.00")
        cat = real_make_category(h, name="Sueldo", type="income")

        def ingreso() -> int:
            r = real_client.post(
                "/api/v1/transactions/",
                json={"amount": "500.00", "type": "income", "account_id": cuenta["id"], "category_id": cat["id"]},
                headers=h,
            )
            assert r.status_code == 200, r.text
            return r.json()["id"]

        def sobre() -> int:
            r = real_client.post(
                URL,
                json={"name": "S", "kind": "goal", "target_amount": "9999.00", "account_id": cuenta["id"]},
                headers=h,
            )
            assert r.status_code == 200, r.text
            return r.json()["id"]

        return h, ingreso, sobre

    return _preparar


def _disparar(trabajos) -> list[int]:
    barrera = threading.Barrier(len(trabajos))
    resultados: list = [None] * len(trabajos)

    def _correr(i: int) -> None:
        barrera.wait()
        resultados[i] = trabajos[i]().status_code

    hilos = [threading.Thread(target=_correr, args=(i,)) for i in range(len(trabajos))]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    return resultados


def _repartir(client, headers, tx: int, sobres: list[int], clave: str | None = None):
    headers = headers | ({"Idempotency-Key": clave} if clave else {})
    items = [{"fund_id": f, "amount": "10.00"} for f in sobres]
    return lambda: client.post(f"{URL}split", json={"transaction_id": tx, "items": items}, headers=headers)


def test_repartos_cruzados_no_se_interbloquean(real_client, preparar):
    h, ingreso, sobre = preparar("reparto-cruzado@example.com")
    a, b = sobre(), sobre()
    trabajos = [_repartir(real_client, h, ingreso(), [a, b] if i % 2 else [b, a]) for i in range(6)]
    assert _disparar(trabajos) == [204] * 6
    for f in (a, b):
        assert Decimal(str(real_client.get(f"{URL}{f}", headers=h).json()["balance"])) == Decimal("60.00")


def test_reparto_contra_borrado_de_un_sobre_es_todo_o_nada(real_client, preparar, real_session):
    h, ingreso, sobre = preparar("reparto-borrado@example.com")
    for _ in range(5):
        a, b = sobre(), sobre()
        reparto, borrado = _disparar(
            [_repartir(real_client, h, ingreso(), [a, b]), lambda b=b: real_client.delete(f"{URL}{b}", headers=h)]
        )
        assert borrado == 204
        assert reparto in (204, 404)
        saldo = Decimal(str(real_client.get(f"{URL}{a}", headers=h).json()["balance"]))
        assert saldo == (Decimal("10.00") if reparto == 204 else Decimal("0"))
        assert real_session.query(models.FundEntry).filter(models.FundEntry.fund_id == b).count() == 0


def test_reintentos_simultaneos_con_la_misma_clave_aportan_una_vez(real_client, preparar):
    h, ingreso, sobre = preparar("reparto-clave@example.com")
    tx, a = ingreso(), sobre()
    assert _disparar([_repartir(real_client, h, tx, [a], "misma") for _ in range(6)]) == [204] * 6
    assert Decimal(str(real_client.get(f"{URL}{a}", headers=h).json()["balance"])) == Decimal("10.00")
