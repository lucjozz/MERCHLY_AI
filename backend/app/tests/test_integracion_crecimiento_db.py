"""Integración contra la base REAL de confianza, principiantes y comunidad (docs/004-Backend/06)."""

import uuid
from decimal import Decimal

import pytest

from app.tests.test_integracion_seguridad_db import URLS, _disponible

psycopg = pytest.importorskip("psycopg")

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine  # noqa: E402

from app.core.database import fijar_organizacion  # noqa: E402
from app.services import crecimiento  # noqa: E402

pytestmark = pytest.mark.skipif(not _disponible(), reason="Postgres de integración no disponible")


@pytest.fixture
async def fabrica():
    engine = create_async_engine(URLS[1].replace("postgresql://", "postgresql+psycopg://"))
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


@pytest.fixture
def orgs():
    ids = [uuid.uuid4() for _ in range(4)]
    with psycopg.connect(URLS[0], autocommit=True) as c:
        for i, org in enumerate(ids):
            c.execute("INSERT INTO organizaciones (id, nombre, pais, onboarding_completo) VALUES (%s, %s, 'BO', true)", (org, f"TEST-CREC {i}"))
    yield ids
    with psycopg.connect(URLS[0], autocommit=True) as c:
        for tabla in ("pedidos", "inventario_productos", "productos_candidatos", "campanas"):
            c.execute(f"DELETE FROM {tabla} WHERE organizacion_id = ANY(%s)", (ids,))  # noqa: S608
        c.execute("UPDATE organizaciones SET referida_por = NULL WHERE id = ANY(%s)", (ids,))
        c.execute("DELETE FROM organizaciones WHERE id = ANY(%s)", (ids,))


def _candidato(c, org, categoria="Linternas", estado="candidato") -> uuid.UUID:
    pid = uuid.uuid4()
    c.execute(
        "INSERT INTO productos_candidatos (id, organizacion_id, nombre_producto, categoria, mercado_objetivo,"
        " precio_estimado_proveedor, precio_sugerido_venta, nivel_demanda_estimado, nivel_competencia_estimado,"
        " fuentes_evidencia, riesgos_identificados, estado, investigacion_id)"
        " VALUES (%s, %s, 'Linterna LED', %s, 'BO', 5, 15, 'alto', 'bajo', '[]', '[]', %s, gen_random_uuid())",
        (pid, org, categoria, estado),
    )
    return pid


async def _sesion(fabrica, org):
    s = fabrica()
    await fijar_organizacion(s, org)
    return s


async def test_tendencias_solo_con_tres_negocios_o_mas(orgs, fabrica) -> None:
    with psycopg.connect(URLS[0], autocommit=True) as c:
        for org in orgs[:3]:
            _candidato(c, org, f"Termos TEST {orgs[0].hex[:6]}")  # 3 negocios → aparece
        for org in orgs[:2]:
            _candidato(c, org, f"Secreto TEST {orgs[0].hex[:6]}")  # solo 2 → NUNCA aparece
    async with await _sesion(fabrica, orgs[3]) as s:
        r = await crecimiento.tendencias(s, "BO")
    categorias = [t["categoria"] for t in r]
    assert f"termos test {orgs[0].hex[:6]}" in categorias
    assert f"secreto test {orgs[0].hex[:6]}" not in categorias
    assert set(r[0]) == {"categoria", "puesto"}  # nunca quién ni cuántos


def test_el_rol_de_la_app_no_lee_otras_organizaciones_ni_llama_con_minimo_bajo() -> None:
    with psycopg.connect(URLS[1]) as c:
        assert c.execute("SELECT count(*) FROM productos_candidatos").fetchone()[0] == 0  # RLS intacto
        filas = c.execute("SELECT * FROM tendencias_anonimas('BO', 7, 1)").fetchall()  # pedir mínimo 1 no sirve
        conteos = c.execute(
            "SELECT lower(trim(categoria)) cat, count(DISTINCT organizacion_id) FROM productos_candidatos GROUP BY 1"
        ).fetchall()
    assert conteos == [] and all(len(f) == 2 for f in filas)


async def test_aciertos_primeros_pasos_y_agregar_a_inventario(orgs, fabrica) -> None:
    org = orgs[0]
    with psycopg.connect(URLS[0], autocommit=True) as c:
        aprobado = _candidato(c, org, estado="en_catalogo")
        sin_aprobar = _candidato(c, org)
    async with await _sesion(fabrica, org) as s:
        pasos = {p["clave"]: p["hecho"] for p in await crecimiento.primeros_pasos(s, org)}
        assert pasos["perfil"] and pasos["investigar"] and pasos["aprobar"] and not pasos["inventario"] and not pasos["venta"]
        with pytest.raises(crecimiento.NoAprobadoError):
            await crecimiento.desde_candidato(s, org, sin_aprobar, Decimal("11.75"))
        p = await crecimiento.desde_candidato(s, org, aprobado, Decimal("11.75"))
        assert p.origen == "aprobado" and p.precio_venta == Decimal("176") and p.costo_unitario == Decimal("59")  # USD × dólar
        with pytest.raises(crecimiento.YaEnInventarioError):
            await crecimiento.desde_candidato(s, org, aprobado, Decimal("11.75"))
        assert await crecimiento.desde_candidato(s, orgs[1], aprobado, None) is None  # de otra org: no existe
    with psycopg.connect(URLS[0], autocommit=True) as c:
        c.execute("UPDATE inventario_productos SET stock = 4, publicado = true WHERE id = %s", (p.id,))
        c.execute(
            "INSERT INTO pedidos (id, organizacion_id, estado, items, subtotal, total, simulado) VALUES"
            " (gen_random_uuid(), %s, 'pagado', %s::jsonb, 176, 176, false),"
            " (gen_random_uuid(), %s, 'pagado', %s::jsonb, 176, 176, true)",  # el simulado no cuenta
            (org, f'[{{"producto_id": "{p.id}", "cantidad": 1}}]', org, f'[{{"producto_id": "{p.id}", "cantidad": 1}}]'),
        )
    async with await _sesion(fabrica, org) as s:
        assert await crecimiento.aciertos(s, org) == {"aprobados": 1, "en_inventario": 1, "vendidos": 1, "con_margen": 1}
        pasos = {p["clave"]: p["hecho"] for p in await crecimiento.primeros_pasos(s, org)}
        assert pasos["inventario"] and pasos["publicar"] and pasos["venta"] and not pasos["campana"]


async def test_referidos(orgs, fabrica) -> None:
    async with await _sesion(fabrica, orgs[0]) as s:
        r = await crecimiento.referidos(s, orgs[0])
        assert r["codigo"].startswith("MRCH-") and len(r["codigo"]) == 11 and r["negocios_sumados"] == 0
        assert await crecimiento.organizacion_por_codigo(s, r["codigo"].lower()) == orgs[0]
        for malo in ("", "MRCH-0OIL01", "X" * 11, "MRCH-'; DROP", None):
            assert await crecimiento.organizacion_por_codigo(s, malo) is None
    with psycopg.connect(URLS[0], autocommit=True) as c:
        c.execute("UPDATE organizaciones SET referida_por = %s WHERE id = %s", (orgs[0], orgs[1]))
        with pytest.raises(psycopg.Error):
            c.execute("UPDATE organizaciones SET referida_por = id WHERE id = %s", (orgs[2],))  # no se refiere a sí misma
    async with await _sesion(fabrica, orgs[0]) as s:
        assert (await crecimiento.referidos(s, orgs[0]))["negocios_sumados"] == 1


async def test_agregar_a_inventario_con_clics_simultaneos_crea_uno_solo(orgs, fabrica) -> None:
    import asyncio

    org = orgs[2]
    with psycopg.connect(URLS[0], autocommit=True) as c:
        aprobado = _candidato(c, org, estado="en_catalogo")

    async def clic():
        async with await _sesion(fabrica, org) as s:
            try:
                await crecimiento.desde_candidato(s, org, aprobado, Decimal("6.96"))
                await s.commit()
                return "creado"
            except crecimiento.YaEnInventarioError:
                return "repetido"

    resultados = await asyncio.gather(*[clic() for _ in range(6)])
    assert resultados.count("creado") == 1 and resultados.count("repetido") == 5
