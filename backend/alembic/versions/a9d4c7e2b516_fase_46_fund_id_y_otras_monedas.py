"""fase_46_fund_id_y_otras_monedas

Revision ID: a9d4c7e2b516
Revises: f3b6d9a2c581
Create Date: 2026-12-23 00:00:00.000000

Dos columnas aditivas (docs/specs/fase_46_spec.md, D46-23), sin transformar datos:
- `recurring_rules.fund_id` (nullable, FK a `funds`): sobre con el que se paga la regla.
- `users.show_other_currencies` (NOT NULL, `false`): si el dashboard muestra otras monedas. El
  `server_default` rellena las filas existentes.

`batch_alter_table` para que SQLite (opt-in offline de la suite) también migre.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a9d4c7e2b516"
down_revision: str | None = "f3b6d9a2c581"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FK = "fk_recurring_rules_fund_id_funds"


def upgrade() -> None:
    with op.batch_alter_table("recurring_rules") as batch_op:
        batch_op.add_column(sa.Column("fund_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(FK, "funds", ["fund_id"], ["id"])
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(sa.Column("show_other_currencies", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("show_other_currencies")
    with op.batch_alter_table("recurring_rules") as batch_op:
        batch_op.drop_constraint(FK, type_="foreignkey")
        batch_op.drop_column("fund_id")
