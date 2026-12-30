"""Migración de la Fase 57 (D57-9, D57-10): `budgets.alerted_threshold` se rellena desde `notifications`."""

from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool

from app.core.database import engine_kwargs_for_url
from tests.test_migracion_fechas_fase34 import _alembic, url_migrable  # noqa: F401  (fixture)

REV_ANTERIOR = "e2a7c4b8d916"


def test_upgrade_recuerda_lo_ya_avisado_y_downgrade_no_choca(url_migrable):  # noqa: F811
    _alembic(url_migrable, "upgrade", REV_ANTERIOR)
    engine = create_engine(url_migrable, poolclass=NullPool, **engine_kwargs_for_url(url_migrable))

    def _aviso(conn, budget_id, tipo):
        conn.execute(
            text("INSERT INTO notifications (user_id, type, title, body, budget_id) VALUES (1, :t, 't', 'b', :b)"),
            {"t": tipo, "b": budget_id},
        )

    try:
        # SQL crudo: el ORM ya conoce la columna que esta revisión todavía no tiene.
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO users (id, email, full_name, weekly_summary_enabled, email_verified) "
                    "VALUES (1, 'a@example.com', 'X', true, false)"
                )
            )
            for id_ in (1, 2, 3):
                conn.execute(
                    text(
                        "INSERT INTO budgets (id, amount_limit, currency, month, year, is_recurring, user_id) "
                        "VALUES (:id, 100, 'COP', :id, 2026, false, 1)"
                    ),
                    {"id": id_},
                )
            _aviso(conn, 1, "budget_threshold_80")
            _aviso(conn, 1, "budget_threshold_100")
            _aviso(conn, 2, "budget_threshold_80")
            _aviso(conn, None, "weekly_summary")

        _alembic(url_migrable, "upgrade", "head")
        with engine.begin() as conn:
            filas = conn.execute(text("SELECT id, alerted_threshold FROM budgets ORDER BY id")).all()
            assert [tuple(f) for f in filas] == [(1, 100), (2, 80), (3, 0)]
            _aviso(conn, 2, "budget_threshold_80")  # tras cambiar el límite, el mismo umbral avisa otra vez

        _alembic(url_migrable, "downgrade", REV_ANTERIOR)
        with engine.connect() as conn:
            assert conn.execute(text("SELECT count(*) FROM notifications")).scalar() == 5
            enlazados = conn.execute(text("SELECT count(*) FROM notifications WHERE budget_id = 2")).scalar()
            assert enlazados == 1
        _alembic(url_migrable, "upgrade", "head")
    finally:
        engine.dispose()
