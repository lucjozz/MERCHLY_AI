"""canales_conectados

Revision ID: 202612020001
Revises: 202612010001
Create Date: 2026-11-30 00:00:00

docs/007-Agentes/09, secciones 3.1 y 3.6 (Fase B): cuentas de WhatsApp,
Instagram, Messenger y Yango que conecta cada negocio. Token CIFRADO, RLS forzado.

Ruteo de webhooks: Meta avisa "llegó un mensaje al número X" sin decir de qué
negocio es. La app no puede leer canales de otros negocios (RLS), así que una
función SECURITY DEFINER devuelve SOLO el organizacion_id del canal activo, igual
que tendencias_anonimas (rol sin login, columnas mínimas, search_path fijo).
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "202612020001"
down_revision: Union[str, None] = "202612010001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ROL_APP = "merchly_app"
ROL_AGREGADOS = "merchly_agregados"
POLITICA = "organizacion_id = NULLIF(current_setting('app.organizacion_id', true), '')::uuid"
UUID = postgresql.UUID(as_uuid=True)


def upgrade() -> None:
    op.create_table(
        "canales_conectados",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("organizacion_id", UUID, sa.ForeignKey("organizaciones.id"), nullable=False, index=True),
        sa.Column("canal", sa.String(20), nullable=False),
        sa.Column("identificador", sa.String(64), nullable=False),
        sa.Column("nombre", sa.String(120), nullable=True),
        sa.Column("token_cifrado", sa.Text(), nullable=False),
        sa.Column("activo", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("creado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("actualizado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("eliminado_en", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("canal IN ('whatsapp', 'messenger', 'instagram', 'yango')", name="ck_canales_canal"),
    )
    # Un número o página de Meta pertenece a UN solo negocio (si no, los mensajes podrían ir al negocio
    # equivocado). Yango queda afuera: no rutea nada, y así nadie bloquea el ID de cuenta de otro.
    op.create_index(
        "ux_canales_identificador", "canales_conectados", ["canal", "identificador"], unique=True,
        postgresql_where=sa.text("eliminado_en IS NULL AND canal <> 'yango'"),
    )
    op.execute("ALTER TABLE canales_conectados ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE canales_conectados FORCE ROW LEVEL SECURITY")
    op.execute(f"CREATE POLICY aislamiento_organizacion ON canales_conectados USING ({POLITICA}) WITH CHECK ({POLITICA})")
    op.execute(f"GRANT SELECT, INSERT, UPDATE ON canales_conectados TO {ROL_APP}")

    op.add_column("atencion_config", sa.Column("origen_lat", sa.Numeric(9, 6), nullable=True))
    op.add_column("atencion_config", sa.Column("origen_lon", sa.Numeric(9, 6), nullable=True))

    op.execute(
        f"""
        GRANT SELECT (organizacion_id, canal, identificador, activo, eliminado_en) ON canales_conectados TO {ROL_AGREGADOS};
        CREATE POLICY ruteo_webhooks ON canales_conectados FOR SELECT TO {ROL_AGREGADOS} USING (true);
        CREATE OR REPLACE FUNCTION organizacion_de_canal(p_canal text, p_identificador text)
        RETURNS uuid
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public, pg_temp AS $$
            SELECT c.organizacion_id FROM public.canales_conectados c
            WHERE c.canal = p_canal AND c.identificador = p_identificador
              AND c.activo AND c.eliminado_en IS NULL
            LIMIT 1
        $$;
        ALTER FUNCTION organizacion_de_canal(text, text) OWNER TO {ROL_AGREGADOS};
        REVOKE ALL ON FUNCTION organizacion_de_canal(text, text) FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION organizacion_de_canal(text, text) TO {ROL_APP};
        """
    )


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS organizacion_de_canal(text, text)")
    op.drop_column("atencion_config", "origen_lon")
    op.drop_column("atencion_config", "origen_lat")
    op.drop_index("ux_canales_identificador", table_name="canales_conectados")
    op.drop_table("canales_conectados")
