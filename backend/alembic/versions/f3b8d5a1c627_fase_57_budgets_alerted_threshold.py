"""fase 57: budgets.alerted_threshold

El umbral ya avisado pasa de `notifications` al presupuesto (D57-4, D57-8). Se rellena con los avisos
existentes para no repetirlos (D57-9). El índice único por presupuesto y tipo desaparece: tras cambiar el
límite, el mismo umbral puede avisar otra vez (D57-10).

Revision ID: f3b8d5a1c627
Revises: e2a7c4b8d916
Create Date: 2026-12-30

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "f3b8d5a1c627"
down_revision: str | None = "e2a7c4b8d916"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

INDICE = "uq_notifications_budget_type_active"

RELLENAR = """
UPDATE budgets SET alerted_threshold = COALESCE((
    SELECT MAX(CASE n.type WHEN 'budget_threshold_100' THEN 100 WHEN 'budget_threshold_80' THEN 80 ELSE 0 END)
    FROM notifications n
    WHERE n.budget_id = budgets.id
), 0)
"""

# El índice no admite dos avisos iguales del mismo presupuesto: los viejos se quedan en la bandeja, sin enlace.
SOLTAR_REPETIDOS = """
UPDATE notifications SET budget_id = NULL
WHERE budget_id IS NOT NULL AND EXISTS (
    SELECT 1 FROM notifications n
    WHERE n.budget_id = notifications.budget_id AND n.type = notifications.type AND n.id > notifications.id
)
"""


def upgrade() -> None:
    op.add_column("budgets", sa.Column("alerted_threshold", sa.Integer(), server_default="0", nullable=False))
    op.execute(RELLENAR)
    op.drop_index(INDICE, table_name="notifications")


def downgrade() -> None:
    op.execute(SOLTAR_REPETIDOS)
    op.create_index(
        INDICE,
        "notifications",
        ["budget_id", "type"],
        unique=True,
        postgresql_where=sa.text("budget_id IS NOT NULL"),
        sqlite_where=sa.text("budget_id IS NOT NULL"),
    )
    op.drop_column("budgets", "alerted_threshold")
