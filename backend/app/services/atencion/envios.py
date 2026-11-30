"""Sub-agente Envíos (docs/007-Agentes/09, sección 3.6).

Fase A: tarifas por zona que carga el dueño. Fase B: cotización con la API de
Yango (``check-price``) si el negocio conecta su cuenta de empresa; las zonas
quedan como respaldo. Siempre es un costo ESTIMADO.
"""

import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.atencion import Conversacion, Mensaje, ZonaEnvio
from app.services.atencion.configuracion import listar_zonas, obtener_config
from app.services.canales import conexiones, yango
from app.services.atencion.stock import normalizar


def elegir_zona(texto: str, zonas: list[ZonaEnvio]) -> ZonaEnvio | None:
    """La zona mencionada en el texto (la de nombre más largo si hay varias)."""
    normal = f" {normalizar(texto)} "
    candidatas = [z for z in zonas if f" {normalizar(z.nombre).strip()} " in normal]
    return max(candidatas, key=lambda z: len(z.nombre)) if candidatas else None


async def cotizar(db_session: AsyncSession, organizacion_id: uuid.UUID, texto_zona: str | None) -> dict:
    """{"zona": ZonaEnvio} si la encontró; {"zonas": [...]} para que el comprador elija; {} si no hay tarifas."""
    zonas = await listar_zonas(db_session, organizacion_id)
    if not zonas:
        return {}
    zona = elegir_zona(texto_zona or "", zonas) if texto_zona else None
    return {"zona": zona} if zona else {"zonas": zonas}


async def cotizar_con_yango(db_session: AsyncSession, conversacion: Conversacion, moneda: str) -> Decimal | None:
    """Si el comprador compartió su ubicación, el negocio conectó Yango y cargó su punto de retiro."""
    org = conversacion.organizacion_id
    textos = (await db_session.execute(
        select(Mensaje.texto).where(Mensaje.conversacion_id == conversacion.id, Mensaje.organizacion_id == org,
                                    Mensaje.rol == "comprador")
        .order_by(Mensaje.creado_en.desc()).limit(6)
    )).scalars()
    destino = next((c for c in (yango.coordenadas_en(t) for t in textos) if c), None)
    if destino is None:
        return None
    config = await obtener_config(db_session, org)
    if config.origen_lat is None or config.origen_lon is None:
        return None
    datos = await conexiones.activo(db_session, org, "yango")
    if datos is None:
        return None
    return await yango.cotizar(datos[1], (float(config.origen_lat), float(config.origen_lon)), destino, moneda)
