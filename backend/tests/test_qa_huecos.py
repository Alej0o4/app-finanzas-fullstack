"""QA fase 4: cruces que las otras áreas dejaron sin probar (recurrente vinculado editado, CDT en USD, calendario)."""

from decimal import Decimal as D

from freezegun import freeze_time

API = "/api/v1"


def _ok(r):
    assert r.status_code in (200, 201, 204), (r.status_code, r.text)
    return r.json() if r.content else None


def _moneda(filas, moneda, campo="total"):
    return next((D(str(f[campo])) for f in filas if f["currency"] == moneda), D(0))


@freeze_time("2026-10-15 15:00:00")
def test_movimiento_vinculado_editado_y_borrado(client, auth_headers, make_account, make_category):
    h = auth_headers
    a = make_account(h, name="A", balance="10000.00")
    b = make_account(h, name="B", balance="500.00")
    cat = make_category(h, name="Arriendo QA")
    regla = _ok(
        client.post(
            f"{API}/recurring/",
            headers=h,
            json={
                "name": "Arriendo",
                "type": "expense",
                "amount": "1000",
                "frequency": "monthly",
                "start_date": "2026-08-31",
                "account_id": a["id"],
                "category_id": cat["id"],
            },
        )
    )

    def estado():
        s = _ok(client.get(f"{API}/dashboard/summary", headers=h))
        for c in (a, b):
            assert D(_ok(client.post(f"{API}/accounts/{c['id']}/reconcile", headers=h))["discrepancy"]) == 0
        libre = _moneda(
            s["free_to_spend"], "COP", "free_to_spend" if "free_to_spend" in s["free_to_spend"][0] else "total"
        )
        pend = _moneda(s["pending_recurring"], "COP")
        cal = _ok(client.get(f"{API}/recurring/calendar", headers=h))
        return libre, pend, cal, s

    libre0, pend0, _, _ = estado()
    assert pend0 == D(3000)  # 31-ago, 30-sep, 31-oct
    body = {"amount": "1000", "type": "expense", "account_id": a["id"], "category_id": cat["id"], "date": "2026-10-01"}
    tx = _ok(client.post(f"{API}/transactions/", headers=h, json=body))
    _ok(
        client.post(
            f"{API}/recurring/{regla['id']}/link",
            headers=h,
            json={"occurrence_date": "2026-08-31", "transaction_id": tx["id"]},
        )
    )
    libre1, pend1, _, _ = estado()
    assert pend1 == D(2000) and libre0 - pend0 == libre1 - pend1
    # editar todo a la vez: cuenta, monto y fecha; el vínculo se conserva y la ocurrencia no reaparece
    _ok(
        client.put(
            f"{API}/transactions/{tx['id']}",
            headers=h,
            json={**body, "account_id": b["id"], "amount": "700", "date": "2026-09-30"},
        )
    )
    libre2, pend2, _, _ = estado()
    assert pend2 == D(2000) and libre2 == libre1 + D(300)
    # vincularlo otra vez: 409; borrarlo no la reabre
    r = client.post(
        f"{API}/recurring/{regla['id']}/link",
        headers=h,
        json={"occurrence_date": "2026-09-30", "transaction_id": tx["id"]},
    )
    assert r.status_code == 409
    _ok(client.delete(f"{API}/transactions/{tx['id']}", headers=h))
    libre3, pend3, _, _ = estado()
    assert (libre3, pend3) == (libre0, D(2000))
    for occ in ("2026-09-30",):
        _ok(client.post(f"{API}/recurring/{regla['id']}/confirm", headers=h, json={"occurrence_date": occ}))
    libre4, pend4, cal, _ = estado()
    assert pend4 == D(1000) and libre4 - pend4 == libre3 - pend3
    fechas = [i.get("date") or i.get("occurrence_date") for m in cal["months"] for i in m["items"]]
    assert fechas[:5] == ["2026-10-31", "2026-11-30", "2026-12-31", "2027-01-31", "2027-02-28"], fechas


def test_cdt_en_usd_no_toca_cop_y_deshacer_restaura(client, auth_headers, make_account):
    with freeze_time("2026-10-15 15:00:00"):
        h = auth_headers
        make_account(h, name="COP", balance="1000000.00")
        usd = make_account(h, name="USD", balance="5000.00", currency="USD")

        def foto():
            s = _ok(client.get(f"{API}/dashboard/summary", headers=h))
            f = _ok(
                client.get(
                    f"{API}/dashboard/cashflow-series?start_date=2026-01-01&end_date=2026-12-31&currency=USD", headers=h
                )
            )
            assert D(_ok(client.post(f"{API}/accounts/{usd['id']}/reconcile", headers=h))["discrepancy"]) == 0
            return {k: s[k] for k in ("accounts_total", "free_to_spend", "net_worth", "cdt_total", "savings_rate")}, f

        inicial, _ = foto()
        cdt = _ok(
            client.post(
                f"{API}/cdts/",
                headers=h,
                json={
                    "name": "C",
                    "currency": "USD",
                    "principal": "2000",
                    "rate_ea": "10",
                    "opened_on": "2025-10-15",
                    "maturity_on": "2026-10-15",
                    "source_account_id": usd["id"],
                },
            )
        )
        vigente, f1 = foto()
        assert _moneda(vigente["net_worth"], "USD") == D("5200.00")
        assert _moneda(vigente["net_worth"], "COP") == _moneda(inicial["net_worth"], "COP")
        for _ in range(2):  # redimir → deshacer → redimir
            _ok(
                client.post(
                    f"{API}/cdts/{cdt['id']}/redeem",
                    headers=h,
                    json={"account_id": usd["id"], "final_amount": "2150.55"},
                )
            )
            red, fr = foto()
            assert _moneda(red["accounts_total"], "USD") == D("5150.55")
            assert D(fr["total_income"]) == D("150.55")
            assert red["savings_rate"] == inicial["savings_rate"]
            _ok(client.post(f"{API}/cdts/{cdt['id']}/undo-redeem", headers=h))
            v2, f2 = foto()
            assert v2 == vigente and f2 == f1
        _ok(client.delete(f"{API}/cdts/{cdt['id']}", headers=h))
        assert foto()[0] == inicial


def test_varias_monedas_planeado_y_cambio_de_moneda_preferida(client, auth_headers, make_account, make_category):
    """Agregados por moneda contra Python puro, antes y después de cambiar la moneda preferida."""
    import random
    from collections import defaultdict

    rnd = random.Random(43)
    h = auth_headers
    with freeze_time("2026-11-28 17:00:00"):
        cuentas = {m: make_account(h, name=m, balance="100000.00", currency=m) for m in ("COP", "USD", "EUR")}
        gastos = [make_category(h, name=f"G{i}")["id"] for i in range(3)]
        ing = make_category(h, name="Sueldo QA", type="income")["id"]
        sobre = {}
        for m in ("COP", "USD"):
            sobre[m] = _ok(
                client.post(
                    f"{API}/funds/",
                    headers=h,
                    json={"name": m, "kind": "goal", "target_amount": "9000", "account_id": cuentas[m]["id"]},
                )
            )["id"]
            _ok(client.post(f"{API}/funds/{sobre[m]}/contributions", headers=h, json={"amount": "700"}))
            _ok(
                client.post(
                    f"{API}/budgets/",
                    headers=h,
                    json={"category_id": gastos[0], "amount_limit": "1000", "month": 11, "year": 2026, "currency": m},
                )
            )
        filas = []
        for _ in range(60):
            m = rnd.choice(["COP", "USD", "EUR"])
            tipo = rnd.choice(["expense", "expense", "income"])
            cat = rnd.choice(gastos) if tipo == "expense" or rnd.random() < 0.3 else ing
            monto = D(rnd.randint(1, 30000)) / 100
            body = {
                "amount": str(monto),
                "type": tipo,
                "account_id": cuentas[m]["id"],
                "category_id": cat,
                "date": f"2026-11-{rnd.randint(1, 27):02d}",
            }
            if tipo == "expense" and m in sobre and rnd.random() < 0.4:
                body["fund_id"] = sobre[m]
            t = _ok(client.post(f"{API}/transactions/", headers=h, json=body))
            filas.append((m, tipo, cat, monto, D(str(t.get("fund_applied_amount") or 0))))

        def suma(pred):
            r = defaultdict(D)
            for f in filas:
                if pred(f):
                    r[f[0]] += f[3]
            return r

        gasto, ingreso = suma(lambda f: f[1] == "expense"), suma(lambda f: f[1] == "income")
        planeado = suma(lambda f: f[1] == "expense" and f[4] > 0)
        rango = "start_date=2026-11-01&end_date=2026-11-30"
        for pref in ("COP", "USD", "EUR"):
            _ok(client.patch(f"{API}/users/me/preferences", headers=h, json={"preferred_currency": pref}))
            s = _ok(client.get(f"{API}/dashboard/summary", headers=h))
            assert D(s["monthly_flow_balance"]) == ingreso[pref] - gasto[pref]
            assert s["savings_rate"] == round(float((ingreso[pref] - gasto[pref]) / ingreso[pref] * 100), 1)
            for m in ("COP", "USD", "EUR"):
                assert _moneda(s["monthly_expense_by_currency"], m) == gasto[m]
                assert _moneda(s["monthly_income_by_currency"], m) == ingreso[m]
                assert _moneda(s["planned_expense"], m) == planeado[m]
                f = _ok(client.get(f"{API}/dashboard/cashflow-series?{rango}&currency={m}", headers=h))
                assert (D(f["total_expense"]), D(f["total_income"])) == (gasto[m], ingreso[m])
                assert D(f["planned_expense"]) == planeado[m]
                d = _ok(client.get(f"{API}/dashboard/category-distribution?{rango}&currency={m}", headers=h))
                assert sum(D(x["total"]) for x in d) == gasto[m]
            f = _ok(client.get(f"{API}/dashboard/cashflow-series?{rango}", headers=h))
            assert D(f["total_expense"]) == gasto[pref]
            for p in _ok(client.get(f"{API}/dashboard/budgets-progress", headers=h)):
                propias = [x for x in filas if x[0] == p["currency"] and x[1] == "expense" and x[2] == gastos[0]]
                assert D(p["fund_covered"]) == sum(x[4] for x in propias)
                assert D(p["spent"]) == sum(x[3] - x[4] for x in propias)
