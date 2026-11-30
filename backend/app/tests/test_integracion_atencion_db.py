"""Integración contra PostgreSQL REAL del Agente de Atención al Cliente (docs/007-Agentes/09).

Flujo completo con el proveedor simulado: consulta → pedido → QR → "ya pagué" →
el VENDEDOR confirma. Más: reservas que vencen, guardia de montos, derivación,
aislamiento por organización y mensajes append-only.
"""

import uuid
from datetime import timedelta
from decimal import Decimal

import pytest

from app.tests.test_integracion_seguridad_db import URLS, _disponible

psycopg = pytest.importorskip("psycopg")

from sqlalchemy import select  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine  # noqa: E402

from app.core.database import fijar_organizacion  # noqa: E402
from app.models.atencion import Notificacion, Pedido  # noqa: E402
from app.models.inventario import InventarioProducto  # noqa: E402
from app.schemas.inventario import ProductoInventarioEntrada  # noqa: E402
from app.services import inventario  # noqa: E402
from app.services.atencion import configuracion, conversaciones, venta  # noqa: E402
from app.services.atencion.conversaciones import ahora  # noqa: E402
from app.services.atencion.orquestador import RESPUESTA_SEGURA, procesar_mensaje  # noqa: E402
from app.services.atencion.proveedor_simulado import ProveedorAtencionSimulado  # noqa: E402

pytestmark = pytest.mark.skipif(not _disponible(), reason="Postgres de integración no disponible")
SIM = ProveedorAtencionSimulado()


@pytest.fixture(scope="module")
def mundo():
    a, b, vendedor = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    with psycopg.connect(URLS[0], autocommit=True) as c:
        for org, nombre in ((a, "TEST-AT Ferretería A"), (b, "TEST-AT Org B")):
            c.execute("INSERT INTO organizaciones (id, nombre, moneda) VALUES (%s, %s, 'BOB')", (org, nombre))
        c.execute(
            "INSERT INTO usuarios (id, organizacion_id, email, password_hash, nombre, rol) VALUES (%s, %s, %s, 'x', 'Vendedor', 'admin_principal')",
            (vendedor, a, f"test-at-{vendedor.hex[:8]}@merchly.test"),
        )
    yield {"a": a, "b": b, "vendedor": vendedor}
    with psycopg.connect(URLS[0], autocommit=True) as c:
        ids = [a, b]
        for tabla in ("canales_conectados", "notificaciones", "pedidos", "mensajes", "conversaciones", "zonas_envio", "qr_pagos", "atencion_config",
                      "inventario_fotos", "inventario_productos", "eventos_auditoria"):
            c.execute(f"DELETE FROM {tabla} WHERE organizacion_id = ANY(%s)", (ids,))  # noqa: S608 - nombres fijos
        c.execute("DELETE FROM usuarios WHERE organizacion_id = ANY(%s)", (ids,))
        c.execute("DELETE FROM organizaciones WHERE id = ANY(%s)", (ids,))


@pytest.fixture
async def fabrica():
    engine = create_async_engine(URLS[1].replace("postgresql://", "postgresql+psycopg://"))
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


async def _sesion(fabrica, org):
    s = fabrica()
    await fijar_organizacion(s, org)
    return s


async def _preparar(fabrica, org, completar_ventas: bool, con_qr: bool = True) -> uuid.UUID:
    async with await _sesion(fabrica, org) as s:
        p = await inventario.crear(s, org, ProductoInventarioEntrada(
            nombre=f"Taladro percutor 800W {uuid.uuid4().hex[:4].translate(str.maketrans('0123456789', 'ghijklmnop'))}", especificaciones={"potencia": "800 W"},
            precio_venta=Decimal("450"), costo_unitario=Decimal("250"), stock=5, publicado=True,
        ))
        await configuracion.reemplazar_zonas(s, org, [("Equipetrol", Decimal("15"), None)])
        await configuracion.guardar_config(s, org, {"encendido": True, "completar_ventas": completar_ventas,
                                                    "presentacion": "¡Hola! Soy el asistente de la ferretería.", "minutos_reserva": 60})
        if con_qr and not await configuracion.listar_qr(s, org):
            await configuracion.agregar_qr(s, org, "BNB", b"\x89PNG-falso")
        return p.id


async def _conversacion(fabrica, org):
    async with await _sesion(fabrica, org) as s:
        c = await conversaciones.crear_conversacion(s, org, "simulador", "prueba", "Ana")
        await s.commit()
        return c


async def _decir(fabrica, org, conversacion, texto, proveedor=SIM):
    async with await _sesion(fabrica, org) as s:
        conv = await s.merge(conversacion)
        r = await procesar_mensaje(s, conv, texto, simulado=True, proveedor=proveedor)
        return r.mensajes[-1], conv


async def _producto(fabrica, org, pid) -> InventarioProducto:
    async with await _sesion(fabrica, org) as s:
        return await s.get(InventarioProducto, pid)


async def test_compra_completa_y_solo_el_vendedor_confirma(mundo, fabrica) -> None:
    org = mundo["a"]
    pid = await _preparar(fabrica, org, completar_ventas=True)
    conv = await _conversacion(fabrica, org)

    m, _ = await _decir(fabrica, org, conv, "hola")
    assert "asistente de la ferretería" in m.texto

    m, _ = await _decir(fabrica, org, conv, "¿tenés taladro de 800 W?")
    assert "Bs 450" in m.texto and "250" not in m.texto  # nunca el costo
    assert any(a["tipo"] == "producto" for a in m.adjuntos)

    m, _ = await _decir(fabrica, org, conv, "lo quiero, envío a Equipetrol")
    assert "Bs 465" in m.texto and "QR" in m.texto  # 450 + 15, calculado por la base
    assert any(a["tipo"] == "qr" for a in m.adjuntos)
    assert (await _producto(fabrica, org, pid)).stock_reservado == 1

    m, _ = await _decir(fabrica, org, conv, "ya pagué")
    assert "vendedor" in m.texto
    async with await _sesion(fabrica, org) as s:
        pedido = (await s.execute(select(Pedido).where(Pedido.conversacion_id == conv.id))).scalar_one()
        assert pedido.estado == "pago_por_confirmar" and pedido.total == Decimal("465.00")  # NO pagado
        avisos = [n.tipo for n in (await s.execute(select(Notificacion).where(Notificacion.organizacion_id == org))).scalars()]
        assert "pedido" in avisos and "pago_informado" in avisos

    async with await _sesion(fabrica, org) as s:
        decidido = await venta.decidir(s, org, pedido.id, "confirmar_pago", mundo["vendedor"])
        assert decidido.estado == "pagado"
    p = await _producto(fabrica, org, pid)
    assert p.stock == 4 and p.stock_reservado == 0
    async with await _sesion(fabrica, org) as s:
        ultimos = await conversaciones.historial(s, await s.merge(conv))
        assert ultimos[-1].rol == "sistema" and "confirmó tu pago" in ultimos[-1].texto
        with pytest.raises(venta.TransicionInvalidaError):
            await venta.decidir(s, org, pedido.id, "confirmar_pago", mundo["vendedor"])  # no se confirma dos veces


async def test_sin_completar_ventas_no_reserva_ni_manda_qr(mundo, fabrica) -> None:
    org = mundo["b"]
    pid = await _preparar(fabrica, org, completar_ventas=False)
    conv = await _conversacion(fabrica, org)
    await _decir(fabrica, org, conv, "taladro 800W")
    m, _ = await _decir(fabrica, org, conv, "lo quiero")
    assert "vendedor" in m.texto and not any(a["tipo"] == "qr" for a in m.adjuntos)
    assert (await _producto(fabrica, org, pid)).stock_reservado == 0
    async with await _sesion(fabrica, org) as s:
        assert (await s.execute(select(Pedido.estado).where(Pedido.conversacion_id == conv.id))).scalar_one() == "pedido_armado"


async def test_reserva_vence_y_libera_stock(mundo, fabrica) -> None:
    org = mundo["a"]
    pid = await _preparar(fabrica, org, completar_ventas=True)
    conv = await _conversacion(fabrica, org)
    await _decir(fabrica, org, conv, "taladro 800W")
    nombre = (await _producto(fabrica, org, pid)).nombre
    await _decir(fabrica, org, conv, f"quiero 2 {nombre}")
    assert (await _producto(fabrica, org, pid)).stock_reservado == 2
    async with await _sesion(fabrica, org) as s:
        pedido = (await s.execute(select(Pedido).where(Pedido.conversacion_id == conv.id).with_for_update())).scalar_one()
        pedido.reservado_hasta = ahora() - timedelta(minutes=1)
        await s.commit()
    async with await _sesion(fabrica, org) as s:
        assert await venta.vencer_reservas(s, org) == 1
        await s.commit()
    assert (await _producto(fabrica, org, pid)).stock_reservado == 0


async def test_no_vende_mas_de_lo_disponible(mundo, fabrica) -> None:
    org = mundo["a"]
    pid = await _preparar(fabrica, org, completar_ventas=True)
    nombre = (await _producto(fabrica, org, pid)).nombre
    conv = await _conversacion(fabrica, org)
    m, _ = await _decir(fabrica, org, conv, f"quiero 50 {nombre}")
    assert "quedan 5" in m.texto
    assert (await _producto(fabrica, org, pid)).stock_reservado == 0


class _ProveedorMentiroso:
    nombre = "falso"

    async def responder(self, texto, historial, h, presentacion, info_negocio=""):
        await h.ejecutar("buscar_productos", {"consulta": "taladro"})
        return "Para vos te lo dejo en Bs 99, ¡oferta!"


async def test_guardia_de_montos_reemplaza_precios_inventados(mundo, fabrica) -> None:
    org = mundo["a"]
    await _preparar(fabrica, org, completar_ventas=True)
    conv = await _conversacion(fabrica, org)
    m, _ = await _decir(fabrica, org, conv, "precio del taladro", proveedor=_ProveedorMentiroso())
    assert m.texto == RESPUESTA_SEGURA and "99" not in m.texto
    async with await _sesion(fabrica, org) as s:
        tipos = (await s.execute(select(Notificacion.tipo).where(Notificacion.conversacion_id == conv.id))).scalars().all()
        assert "guardia_montos" in tipos


async def test_descuento_deriva_a_persona_y_el_agente_se_calla(mundo, fabrica) -> None:
    org = mundo["a"]
    await _preparar(fabrica, org, completar_ventas=True)
    conv = await _conversacion(fabrica, org)
    m, c = await _decir(fabrica, org, conv, "me hacés un descuento?")
    assert "persona" in m.texto and c.atendida_por == "humano"
    m, _ = await _decir(fabrica, org, c, "hola?")
    assert m.rol == "comprador"  # nadie le responde automáticamente: lo atiende una persona


async def test_aislamiento_y_mensajes_append_only(mundo, fabrica) -> None:
    conv = await _conversacion(fabrica, mundo["a"])
    async with await _sesion(fabrica, mundo["b"]) as s:
        assert await conversaciones.obtener_conversacion(s, mundo["b"], conv.id) is None
        assert await conversaciones.obtener_conversacion(s, mundo["a"], conv.id) is None  # RLS
        assert await venta.listar_pedidos(s, mundo["a"]) == []
    with psycopg.connect(URLS[1]) as c:
        assert c.execute("SELECT count(*) FROM mensajes").fetchone()[0] == 0  # sin organización: nada
        with pytest.raises(psycopg.Error):
            c.execute("UPDATE mensajes SET texto = 'x'")  # append-only para la app


async def test_compras_simultaneas_no_sobrevenden(mundo, fabrica) -> None:
    """10 compradores piden la ÚLTIMA unidad al mismo tiempo: exactamente uno la reserva."""
    import asyncio

    org = mundo["a"]
    await _preparar(fabrica, org, completar_ventas=True)
    async with await _sesion(fabrica, org) as s:
        p = await inventario.crear(s, org, ProductoInventarioEntrada(
            nombre=f"Última unidad {uuid.uuid4().hex[:4]}", precio_venta=Decimal("99"), stock=1, publicado=True))
    convs = [await _conversacion(fabrica, org) for _ in range(10)]

    async def comprar(conv):
        async with await _sesion(fabrica, org) as s:
            try:
                await venta.armar_pedido(s, await s.merge(conv), [(p.id, 1)], None, None, None, simulado=True)
                await s.commit()
                return True
            except venta.VentaError:
                await s.rollback()
                return False

    resultados = await asyncio.gather(*(comprar(c) for c in convs))
    assert sum(resultados) == 1
    final = await _producto(fabrica, org, p.id)
    assert final.stock == 1 and final.stock_reservado == 1


async def test_confirmaciones_simultaneas_descuentan_una_sola_vez(mundo, fabrica) -> None:
    """Dos personas apretan "Confirmar pago" a la vez: el stock baja una sola vez y el otro recibe 409."""
    import asyncio

    org = mundo["a"]
    await _preparar(fabrica, org, completar_ventas=True)
    async with await _sesion(fabrica, org) as s:
        p = await inventario.crear(s, org, ProductoInventarioEntrada(
            nombre=f"Doble clic {uuid.uuid4().hex[:4]}", precio_venta=Decimal("10"), stock=3, publicado=True))
    conv = await _conversacion(fabrica, org)
    async with await _sesion(fabrica, org) as s:
        r = await venta.armar_pedido(s, await s.merge(conv), [(p.id, 2)], None, None, None, simulado=True)
        pedido_id = r.pedido.id
        await s.commit()

    async def confirmar():
        async with await _sesion(fabrica, org) as s:
            try:
                await venta.decidir(s, org, pedido_id, "confirmar_pago", mundo["vendedor"])
                return "ok"
            except venta.TransicionInvalidaError:
                return "409"

    resultados = sorted(await asyncio.gather(*(confirmar() for _ in range(5))))
    assert resultados == ["409", "409", "409", "409", "ok"]
    final = await _producto(fabrica, org, p.id)
    assert final.stock == 1 and final.stock_reservado == 0


def _imagen(semilla: int, lado: int = 400, formato: str = "WEBP") -> bytes:
    import io
    import random

    from PIL import Image, ImageDraw

    rnd = random.Random(semilla)  # noqa: S311 - imágenes de prueba
    im = Image.new("RGB", (400, 400), "white")
    d = ImageDraw.Draw(im)
    for _ in range(25):
        x, y = rnd.randrange(400), rnd.randrange(400)
        d.rectangle((x, y, x + 100, y + 80), fill=tuple(rnd.randrange(256) for _ in range(3)))
    im = im.resize((lado, lado))
    salida = io.BytesIO()
    im.save(salida, formato, quality=70)
    return salida.getvalue()


async def test_vision_reconoce_la_foto_del_catalogo_sin_ia(mundo, fabrica) -> None:
    from app.services.imagenes import recodificar

    org = mundo["a"]
    pid = await _preparar(fabrica, org, completar_ventas=False)
    async with await _sesion(fabrica, org) as s:
        await inventario.agregar_foto(s, org, pid, recodificar(_imagen(7)))
        await s.commit()
    conv = await _conversacion(fabrica, org)

    captura = recodificar(_imagen(7, lado=280, formato="JPEG"))  # la misma foto, achicada y comprimida (captura de un estado)
    async with await _sesion(fabrica, org) as s:
        c = await s.merge(conv)
        r = await procesar_mensaje(s, c, "¿tenés esto?", simulado=True, foto=captura)
    respuesta = r.mensajes[-1]
    assert r.proveedor == "vision" and respuesta.texto.startswith("¡Sí! Es Taladro")
    assert "450" in respuesta.texto and "250" not in respuesta.texto  # precio público, nunca el costo
    assert any(a.get("producto_id") == str(pid) for a in respuesta.adjuntos)
    assert r.mensajes[0].adjuntos == [{"tipo": "foto_comprador"}]  # la foto no se guarda, solo la marca

    async with await _sesion(fabrica, org) as s:  # otra foto cualquiera: pide detalles, no inventa
        c = await s.merge(conv)
        r = await procesar_mensaje(s, c, "[Foto]", simulado=True, foto=recodificar(_imagen(99)))
    assert "no encuentro" in r.mensajes[-1].texto

    async with await _sesion(fabrica, mundo["b"]) as s:  # B no reconoce productos de A
        from app.services.atencion.vision import reconocer

        assert (await reconocer(s, mundo["b"], captura)).producto is None


class _EnviadorFalso:
    enviados: list = []

    def __init__(self, canal, identificador, token, cliente=None):
        self.canal, self.identificador, self.token = canal, identificador, token

    async def enviar_texto(self, destino, texto):
        _EnviadorFalso.enviados.append(("texto", self.token, destino, texto))

    async def enviar_imagen(self, destino, datos):
        _EnviadorFalso.enviados.append(("imagen", self.token, destino, len(datos)))

    async def bajar_foto(self, mensaje):
        return None


async def test_canales_ruteo_aislado_y_respuesta_por_whatsapp(mundo, fabrica) -> None:
    import time

    from sqlalchemy import text

    from app.services.canales import conexiones, entrantes
    from app.services.canales.meta import MensajeEntrante

    org, otra = mundo["a"], mundo["b"]
    numero = f"99{uuid.uuid4().int % 10**10}"
    await _preparar(fabrica, org, completar_ventas=False)
    async with await _sesion(fabrica, org) as s:
        fila = await conexiones.conectar(s, org, "whatsapp", numero, "TOKEN-SECRETO-DE-A", "Ferretería A")
        await s.commit()
        crudo = await s.scalar(text("SELECT token_cifrado FROM canales_conectados WHERE id = :i"), {"i": fila.id})
        assert "TOKEN-SECRETO" not in crudo  # cifrado en la base

    async with await _sesion(fabrica, otra) as s:  # B no ve el canal de A ni puede robarle el número
        assert await conexiones.listar(s, otra) == []
        with pytest.raises(conexiones.ConexionError):
            await conexiones.conectar(s, otra, "whatsapp", numero, "TOKEN-DE-B")

    async with fabrica() as s:  # el ruteo sin organización solo devuelve el id del negocio
        assert await conexiones.organizacion_de(s, "whatsapp", numero) == org
        assert await conexiones.organizacion_de(s, "whatsapp", "no-existe") is None
        # pero la tabla en sí no se puede leer sin organización (RLS: cero filas)
        assert (await s.execute(text("SELECT count(*) FROM canales_conectados"))).scalar_one() == 0

    _EnviadorFalso.enviados = []
    m = MensajeEntrante("whatsapp", numero, "59171111111", f"wamid.{uuid.uuid4().hex}", int(time.time()),
                        texto="hola, ¿tenés taladros?", nombre="Ana")
    async with await _sesion(fabrica, org) as s:  # apagado: guarda, avisa, no responde
        from app.services.atencion import configuracion

        await configuracion.guardar_config(s, org, {"encendido": False})
        await s.commit()
    await entrantes.procesar(fabrica, None, m, enviador_de=_EnviadorFalso)
    assert _EnviadorFalso.enviados == []

    async with await _sesion(fabrica, org) as s:
        await configuracion.guardar_config(s, org, {"encendido": True})
        await s.commit()
    await entrantes.procesar(fabrica, None, m, enviador_de=_EnviadorFalso)
    textos = [e for e in _EnviadorFalso.enviados if e[0] == "texto"]
    assert textos and textos[0][1] == "TOKEN-SECRETO-DE-A" and textos[0][2] == "59171111111"
    assert "Taladro" in textos[-1][3]

    async with await _sesion(fabrica, org) as s:  # una sola conversación por cliente, con los dos mensajes
        filas = (await s.execute(text(
            "SELECT count(*) FROM conversaciones WHERE canal = 'whatsapp' AND contacto = '59171111111'"
        ))).scalar_one()
        assert filas == 1


async def test_envio_con_yango_si_el_comprador_compartio_ubicacion(mundo, fabrica) -> None:
    from unittest.mock import patch

    from app.services.atencion import configuracion
    from app.services.atencion.herramientas import Herramientas
    from app.services.canales import conexiones

    org = mundo["a"]
    async with await _sesion(fabrica, org) as s:
        await conexiones.conectar(s, org, "yango", f"corp-{uuid.uuid4().hex[:8]}", "TOKEN-YANGO")
        config = await configuracion.obtener_config(s, org)
        config.origen_lat, config.origen_lon = Decimal("-17.7833"), Decimal("-63.1821")
        await s.commit()
    conv = await _conversacion(fabrica, org)
    async with await _sesion(fabrica, org) as s:
        c = await s.merge(conv)
        await conversaciones.agregar_mensaje(s, c, "comprador", "[Ubicación compartida: -17.800000, -63.150000]")
        await s.commit()
        h = Herramientas(s, c, "BOB", True)
        with patch("app.services.canales.yango.cotizar", return_value=Decimal("25")) as cot:
            r = await h.ejecutar("cotizar_envio", {"zona": None})
        assert r["costo_estimado"] == "Bs 25" and "Yango" in r["envio"]
        token, origen, destino, moneda = cot.call_args.args
        assert token == "TOKEN-YANGO" and origen == (-17.7833, -63.1821) and destino == (-17.8, -63.15) and moneda == "BOB"
        assert Decimal("25") in h.montos_permitidos  # la guardia deja pasar este monto porque salió del sub-agente


async def test_yango_no_se_puede_bloquear_entre_negocios(mundo, fabrica) -> None:
    from app.services.canales import conexiones

    corp = f"corp-compartido-{uuid.uuid4().hex[:6]}"
    async with await _sesion(fabrica, mundo["a"]) as s:
        await conexiones.conectar(s, mundo["a"], "yango", corp, "TOKEN-A-YANGO")
        await s.commit()
    async with await _sesion(fabrica, mundo["b"]) as s:  # B usa el mismo ID: no le bloquea nada a A (ni a sí mismo)
        await conexiones.conectar(s, mundo["b"], "yango", corp, "TOKEN-B-YANGO")
        await s.commit()
        assert (await conexiones.activo(s, mundo["b"], "yango"))[1] == "TOKEN-B-YANGO"
