"""huella_fotos

Revision ID: 202612030001
Revises: 202612020001
Create Date: 2026-11-30 00:00:00

Rendimiento del sub-agente Visión: la huella de cada foto del inventario se guarda
al subirla (antes se decodificaban todas las fotos en cada consulta: ~7 s con 150
productos). Las fotos existentes se completan solas la primera vez que se usan.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "202612030001"
down_revision: Union[str, None] = "202612020001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("inventario_fotos", sa.Column("huella", sa.BigInteger(), nullable=True))


def downgrade() -> None:
    op.drop_column("inventario_fotos", "huella")
