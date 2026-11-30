"""referidos_y_tendencias

Revision ID: 202612010001
Revises: 202611270001
Create Date: 2026-11-30 00:00:00

docs/004-Backend/06 (DEC-041):
1. Código de referido por organización y quién la refirió.
2. Ranking anónimo de tendencias: función SECURITY DEFINER que devuelve SOLO
   el agregado (categorías investigadas por al menos `minimo` negocios
   distintos). El rol de la app no lee datos de otras organizaciones: solo
   ejecuta esta función.
"""

import secrets
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "202612010001"
down_revision: Union[str, None] = "202611270001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ROL_APP = "merchly_app"
ROL_AGREGADOS = "merchly_agregados"
ALFABETO = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"


def _codigo() -> str:
    return "MRCH-" + "".join(secrets.choice(ALFABETO) for _ in range(6))


def upgrade() -> None:
    op.add_column("organizaciones", sa.Column("codigo_referido", sa.String(20), nullable=True))
    op.add_column(
        "organizaciones",
        sa.Column("referida_por", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizaciones.id"), nullable=True),
    )
    conexion = op.get_bind()
    for (org_id,) in conexion.execute(sa.text("SELECT id FROM organizaciones WHERE codigo_referido IS NULL")).fetchall():
        conexion.execute(sa.text("UPDATE organizaciones SET codigo_referido = :c WHERE id = :i"), {"c": _codigo(), "i": org_id})
    op.create_index("ix_organizaciones_codigo_referido", "organizaciones", ["codigo_referido"], unique=True)
    op.create_check_constraint("ck_organizaciones_no_autorreferida", "organizaciones", "referida_por IS NULL OR referida_por <> id")

    # Rol propio, sin login, que solo puede leer 4 columnas para el agregado. Su política de RLS
    # vale solo para él (TO merchly_agregados): el rol de la app sigue viendo solo su organización.
    op.execute(
        f"""
        DO $$ BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{ROL_AGREGADOS}') THEN
                CREATE ROLE {ROL_AGREGADOS} NOLOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;
            END IF;
        END $$;
        GRANT {ROL_AGREGADOS} TO CURRENT_USER;  -- para poder asignarle la función (sin superusuario)
        GRANT USAGE ON SCHEMA public TO {ROL_AGREGADOS};
        GRANT SELECT (organizacion_id, categoria, mercado_objetivo, creado_en, eliminado_en)
            ON productos_candidatos TO {ROL_AGREGADOS};
        CREATE POLICY lectura_agregada ON productos_candidatos FOR SELECT TO {ROL_AGREGADOS} USING (true);
        """
    )
    op.execute(
        f"""
        CREATE OR REPLACE FUNCTION tendencias_anonimas(p_mercado text, p_dias integer, p_minimo integer)
        RETURNS TABLE (categoria text, puesto integer)
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, public, pg_temp AS $$
            SELECT categoria, (row_number() OVER (ORDER BY negocios DESC, categoria))::integer AS puesto
            FROM (
                SELECT lower(trim(pc.categoria)) AS categoria, count(DISTINCT pc.organizacion_id) AS negocios
                FROM public.productos_candidatos pc
                WHERE pc.mercado_objetivo = upper(p_mercado)
                  AND pc.creado_en > now() - make_interval(days => least(greatest(p_dias, 1), 90))
                  AND pc.eliminado_en IS NULL
                GROUP BY lower(trim(pc.categoria))
                HAVING count(DISTINCT pc.organizacion_id) >= greatest(p_minimo, 3)
            ) agregado
            ORDER BY puesto
            LIMIT 10
        $$;
        ALTER FUNCTION tendencias_anonimas(text, integer, integer) OWNER TO {ROL_AGREGADOS};
        REVOKE ALL ON FUNCTION tendencias_anonimas(text, integer, integer) FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION tendencias_anonimas(text, integer, integer) TO {ROL_APP};
        -- La app no necesita tablas temporales: sin ellas no puede "tapar" una tabla real dentro de
        -- una función SECURITY DEFINER (ataque clásico de search_path).
        REVOKE TEMPORARY ON DATABASE {{base}} FROM PUBLIC;
        REVOKE TEMPORARY ON DATABASE {{base}} FROM {ROL_APP};
        """.replace("{base}", op.get_bind().execute(sa.text("SELECT current_database()")).scalar_one())
    )


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS tendencias_anonimas(text, integer, integer)")
    op.execute("DROP POLICY IF EXISTS lectura_agregada ON productos_candidatos")
    op.execute(f"REVOKE ALL ON productos_candidatos FROM {ROL_AGREGADOS}")
    op.drop_constraint("ck_organizaciones_no_autorreferida", "organizaciones", type_="check")
    op.drop_index("ix_organizaciones_codigo_referido", table_name="organizaciones")
    op.drop_column("organizaciones", "referida_por")
    op.drop_column("organizaciones", "codigo_referido")
