"""fase 54: cdts.income_transaction_id

El CDT guarda su ingreso "Rendimientos". Los ya redimidos se enlazan solo si hay exactamente un
ingreso que coincide en usuario, cuenta, moneda, monto e instante, y ese ingreso no sirve para otro
CDT (D54-5, D54-6). `ON DELETE SET NULL`: el borrado físico de un usuario borra ambos.

Revision ID: e2a7c4b8d916
Revises: d1f5b9c3e847
Create Date: 2026-12-29

"""

from collections import Counter
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "e2a7c4b8d916"
down_revision: str | None = "d1f5b9c3e847"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FK = "fk_cdts_income_transaction_id"

COINCIDENCIAS = """
SELECT c.id AS cdt_id, t.id AS tx_id
FROM cdts c
JOIN transfers r ON r.cdt_id = c.id AND r.to_account_id IS NOT NULL
JOIN transactions t ON t.user_id = c.user_id
    AND t.account_id = r.to_account_id
    AND t.type = 'income'
    AND t.currency = c.currency
    AND t.amount = c.final_amount - c.principal
    AND t.date = r.date
    AND t.deleted_at IS NULL
WHERE c.status = 'redeemed'
"""


# `batch_alter_table` para que SQLite (opt-in offline de la suite) también migre.
def upgrade() -> None:
    with op.batch_alter_table("cdts") as batch_op:
        batch_op.add_column(sa.Column("income_transaction_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(FK, "transactions", ["income_transaction_id"], ["id"], ondelete="SET NULL")
        batch_op.create_index("uq_cdts_income_transaction_id", ["income_transaction_id"], unique=True)

    conexion = op.get_bind()
    pares = [(fila.cdt_id, fila.tx_id) for fila in conexion.execute(sa.text(COINCIDENCIAS))]
    por_cdt, por_tx = Counter(c for c, _ in pares), Counter(t for _, t in pares)
    for cdt_id, tx_id in pares:
        if por_cdt[cdt_id] == 1 and por_tx[tx_id] == 1:
            conexion.execute(
                sa.text("UPDATE cdts SET income_transaction_id = :tx WHERE id = :cdt"), {"tx": tx_id, "cdt": cdt_id}
            )


def downgrade() -> None:
    with op.batch_alter_table("cdts") as batch_op:
        batch_op.drop_index("uq_cdts_income_transaction_id")
        batch_op.drop_constraint(FK, type_="foreignkey")
        batch_op.drop_column("income_transaction_id")
