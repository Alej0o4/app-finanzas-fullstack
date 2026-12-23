"""Migración de la Fase 44 (D44-2): `last_weekly_summary_period` se rellena desde `notifications`."""

from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool

from app.core.database import engine_kwargs_for_url
from tests.test_migracion_fechas_fase34 import _alembic, url_migrable  # noqa: F401  (fixture)

REV_ANTERIOR = "c2f8a5d1e764"


def test_upgrade_marca_la_ultima_semana_ya_recibida(url_migrable):  # noqa: F811
    _alembic(url_migrable, "upgrade", REV_ANTERIOR)
    engine = create_engine(url_migrable, poolclass=NullPool, **engine_kwargs_for_url(url_migrable))
    try:
        # SQL crudo: el ORM ya conoce la columna que esta revisión todavía no tiene.
        with engine.begin() as conn:
            for id_, email in ((1, "con@example.com"), (2, "sin@example.com")):
                conn.execute(
                    text(
                        "INSERT INTO users (id, email, full_name, weekly_summary_enabled, email_verified) "
                        "VALUES (:id, :email, 'X', true, false)"
                    ),
                    {"id": id_, "email": email},
                )
            for tipo, periodo in (
                ("weekly_summary", "2026-W50"),
                ("weekly_summary", "2026-W09"),
                ("otro", "2026-W52"),
            ):
                conn.execute(
                    text(
                        "INSERT INTO notifications (user_id, type, title, body, period_key) "
                        "VALUES (1, :tipo, 't', 'b', :periodo)"
                    ),
                    {"tipo": tipo, "periodo": periodo},
                )

        _alembic(url_migrable, "upgrade", "head")
        with engine.connect() as conn:
            filas = conn.execute(text("SELECT id, last_weekly_summary_period FROM users ORDER BY id")).all()
        assert [tuple(f) for f in filas] == [(1, "2026-W50"), (2, None)]

        _alembic(url_migrable, "downgrade", REV_ANTERIOR)
    finally:
        engine.dispose()
