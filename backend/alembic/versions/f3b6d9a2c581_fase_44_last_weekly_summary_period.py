"""fase_44_last_weekly_summary_period

Revision ID: f3b6d9a2c581
Revises: c2f8a5d1e764
Create Date: 2026-12-22 00:00:00.000000

Marca del último resumen semanal generado (docs/specs/fase_44_spec.md, D44-1/D44-2):
`users.last_weekly_summary_period` String(10) nullable. Se rellena con el `period_key` más
reciente de los avisos `weekly_summary` de cada usuario, para que el primer arranque tras
desplegar no repita un resumen ya recibido. `max()` sobre texto es correcto porque el formato
`%G-W%V` tiene ancho fijo.

`batch_alter_table` para que SQLite (opt-in offline de la suite) también migre.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "f3b6d9a2c581"
down_revision: str | None = "c2f8a5d1e764"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(sa.Column("last_weekly_summary_period", sa.String(length=10), nullable=True))
    op.execute(
        """
        UPDATE users
        SET last_weekly_summary_period = (
            SELECT MAX(n.period_key)
            FROM notifications n
            WHERE n.user_id = users.id AND n.type = 'weekly_summary'
        )
        """
    )


def downgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("last_weekly_summary_period")
