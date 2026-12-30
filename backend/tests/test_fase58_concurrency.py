"""Cuentas que cambian y envíos repetidos a la vez (Fase 58, D58-6, D58-8 y D58-11). Postgres real."""

import threading

import pytest

API = "/api/v1"
pytestmark = pytest.mark.concurrencia


def _ok(r, code=200):
    assert r.status_code == code, f"{r.request.method} {r.request.url} -> {r.status_code} {r.text}"
    return r.json() if r.content else None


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
        hilo.join(timeout=2)  # si espera el bloqueo de la cuenta, sigue sin él
        return original(*args, **kwargs)

    monkeypatch.setattr(destino, nombre, _interpuesta)
    return salida


def test_cambio_de_moneda_concurrente_con_crear_gasto(
    real_client, real_register_and_login, real_make_account, real_make_category, monkeypatch
):
    h = real_register_and_login(email="carrera58-moneda@example.com")["headers"]
    a = real_make_account(h, balance="1000.00")
    cat = real_make_category(h, name="g", type="expense")
    _durante_el_post(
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
    if r.status_code == 200:
        assert r.json()["currency"] == cuenta["currency"], "gasto en COP guardado en una cuenta USD"


def test_borrado_de_cuenta_concurrente_con_crear_gasto(
    real_client, real_register_and_login, real_make_account, real_make_category, monkeypatch
):
    h = real_register_and_login(email="carrera58-borrado@example.com")["headers"]
    a = real_make_account(h, balance="1000.00")
    cat = real_make_category(h, name="g", type="expense")
    _durante_el_post(monkeypatch, lambda: real_client.delete(f"{API}/accounts/{a['id']}", headers=h))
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
    assert r.status_code == 404
    cuentas = _ok(real_client.get(f"{API}/accounts/", headers=h))
    movs = _ok(real_client.get(f"{API}/movements/", headers=h))
    ids = {c["id"] for c in cuentas}
    assert all(x["account_id"] in ids for x in movs["items"]), "gasto vivo en una cuenta borrada"


def test_borrado_de_cuenta_concurrente_con_mover_gasto(
    real_client, real_register_and_login, real_make_account, real_make_category, monkeypatch
):
    h = real_register_and_login(email="carrera58-mover@example.com")["headers"]
    a = real_make_account(h, name="A", balance="1000.00")
    b = real_make_account(h, name="B", balance="0")
    cat = real_make_category(h, name="g", type="expense")
    body = {"account_id": a["id"], "category_id": cat["id"], "type": "expense", "amount": "500", "date": "2026-12-01"}
    tx = _ok(real_client.post(f"{API}/transactions/", headers=h, json=body))
    _durante_el_post(
        monkeypatch,
        lambda: real_client.delete(f"{API}/accounts/{b['id']}", headers=h),
        modulo="funds",
        nombre="sincronizar_enlace",
    )
    r = real_client.put(f"{API}/transactions/{tx['id']}", headers=h, json={**body, "account_id": b["id"]})
    assert r.status_code == 404
    cuentas = _ok(real_client.get(f"{API}/accounts/", headers=h))
    ids = {c["id"] for c in cuentas}
    movs = _ok(real_client.get(f"{API}/movements/", headers=h))
    assert all(x["account_id"] in ids for x in movs["items"]), "gasto vivo en una cuenta borrada"


def test_ocho_envios_a_la_vez_hacen_una_transferencia(real_client, real_register_and_login, real_make_account):
    h = real_register_and_login(email="envios58@example.com")["headers"]
    a, b = (real_make_account(h, name=n, balance="1000.00")["id"] for n in "AB")
    body = {"from_account_id": a, "to_account_id": b, "amount_out": "100", "date": "2026-12-01"}
    barrera, respuestas = threading.Barrier(8), []

    def _enviar():
        barrera.wait()
        respuestas.append(real_client.post(f"{API}/transfers/", headers=h | {"Idempotency-Key": "k"}, json=body))

    hilos = [threading.Thread(target=_enviar) for _ in range(8)]
    for x in hilos:
        x.start()
    for x in hilos:
        x.join()
    assert len({_ok(r)["id"] for r in respuestas}) == 1
    saldos = {c["id"]: c["balance"] for c in _ok(real_client.get(f"{API}/accounts/", headers=h))}
    assert (saldos[a], saldos[b]) == ("900.00", "1100.00")
