"""Mensajes que llegan por WhatsApp, Messenger o Instagram → agente de atención → respuesta por el mismo canal.

Corre en segundo plano (Meta exige responder el webhook en pocos segundos).
Reglas (docs/007-Agentes/09):
* Si el asistente está apagado, el plan no lo incluye, o se pasó la cuota de la
  conversación: se guarda el mensaje y se avisa al vendedor. No responde nadie solo.
* La foto del comprador va a Visión y no se guarda.
* Las respuestas salen con el token del negocio; si Meta falla se avisa al vendedor.
"""

import asyncio
import logging
import uuid

from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.database import fijar_organizacion
from app.models.atencion import Conversacion
from app.services.atencion import configuracion
from app.services.atencion.conversaciones import agregar_mensaje, crear_conversacion, notificar
from app.services.atencion.orquestador import procesar_mensaje
from app.services.canales import conexiones
from app.services.canales.meta import CanalError, Enviador, MensajeEntrante
from app.services.imagenes import ImagenInvalidaError, recodificar
from app.services.inventario import obtener_foto
from app.services.limites import consumir_cuota
from app.services.planes import plan_de_organizacion, plan_incluye_atencion

logger = logging.getLogger(__name__)
# Como mucho 8 mensajes procesándose a la vez en este proceso: una ráfaga no tumba el servidor.
_EN_CURSO = asyncio.Semaphore(8)
NOMBRES = {"whatsapp": "WhatsApp", "messenger": "Messenger", "instagram": "Instagram"}


async def _conversacion(db: AsyncSession, org: uuid.UUID, m: MensajeEntrante) -> Conversacion:
    existente = (await db.execute(select(Conversacion).where(
        Conversacion.organizacion_id == org, Conversacion.canal == m.canal,
        Conversacion.contacto == m.contacto[:120], Conversacion.eliminado_en.is_(None),
    ).order_by(Conversacion.creado_en.desc()).limit(1))).scalar_one_or_none()
    if existente is not None:
        return existente
    return await crear_conversacion(db, org, m.canal, m.contacto, m.nombre)


def _texto(m: MensajeEntrante, hay_foto: bool) -> str:
    if m.ubicacion:
        lat, lon = m.ubicacion
        return f"{m.texto} [Ubicación compartida: {lat:.6f}, {lon:.6f}]".strip()
    return m.texto.strip() or ("[Foto]" if hay_foto else "")


async def _cuota_ok(redis: Redis | None, conversacion_id: uuid.UUID, org: uuid.UUID) -> bool:
    if redis is None:
        return True
    settings = get_settings()
    try:
        if await consumir_cuota(redis, "atencion_canales", str(org), settings.cuota_atencion_canales_hora, 3600):
            return False
        espera = await consumir_cuota(redis, f"atencion_conv:{conversacion_id}", str(org),
                                      settings.cuota_atencion_por_conversacion_hora, 3600)
    except RedisError:
        return True
    return not espera


async def enviar_respuestas(db: AsyncSession, enviador: Enviador, destino: str, org: uuid.UUID, mensajes) -> None:
    for mensaje in mensajes:
        if mensaje.rol not in ("agente", "vendedor"):
            continue
        await enviador.enviar_texto(destino, mensaje.texto)
        fotos = 0
        for adjunto in mensaje.adjuntos or []:
            datos = None
            if adjunto.get("tipo") == "qr" and adjunto.get("qr_id"):
                qr = await configuracion.obtener_qr(db, org, uuid.UUID(adjunto["qr_id"]))
                datos = qr.contenido if qr else None
            elif adjunto.get("tipo") == "producto" and adjunto.get("foto_id") and fotos < 3:
                foto = await obtener_foto(db, org, uuid.UUID(adjunto["foto_id"]))
                datos = foto.contenido if foto else None
                fotos += 1
            if datos:
                await enviador.enviar_imagen(destino, datos)


async def procesar(fabrica: async_sessionmaker, redis: Redis | None, m: MensajeEntrante, enviador_de=Enviador) -> None:
    """Un mensaje entrante (ya verificado: firma, repetido y antigüedad). Nunca lanza."""
    async with _EN_CURSO:
        await _procesar(fabrica, redis, m, enviador_de)


async def _procesar(fabrica: async_sessionmaker, redis: Redis | None, m: MensajeEntrante, enviador_de) -> None:
    try:
        async with fabrica() as db:
            org = await conexiones.organizacion_de(db, m.canal, m.identificador)
            await db.rollback()
            if org is None:
                logger.info("Webhook de %s para una cuenta no conectada: se ignora", m.canal)
                return
            await fijar_organizacion(db, org)
            datos_canal = await conexiones.activo(db, org, m.canal)
            if datos_canal is None:
                return
            fila, token = datos_canal
            enviador = enviador_de(m.canal, fila.identificador, token)
            conversacion = await _conversacion(db, org, m)
            config = await configuracion.obtener_config(db, org)
            plan = await plan_de_organizacion(db, org)
            motivo = None
            if not config.encendido:
                motivo = "el asistente está apagado"
            elif not plan_incluye_atencion(plan):
                motivo = "tu plan no incluye el asistente"
            elif not await _cuota_ok(redis, conversacion.id, org):
                motivo = "esta conversación pasó el límite de mensajes por hora"
            responde = motivo is None and conversacion.atendida_por != "humano"
            tiene_foto = bool(m.media_id or m.media_url)

            foto = None
            if responde and tiene_foto:  # la foto se baja SOLO si el asistente la va a usar (después de la cuota)
                crudo = await enviador.bajar_foto(m)
                if crudo:
                    try:
                        foto = await asyncio.to_thread(_preparar_foto, crudo)
                    except ImagenInvalidaError:
                        foto = None
            texto = _texto(m, tiene_foto)
            if not texto:
                return
            if not responde:
                await agregar_mensaje(db, conversacion, "comprador", texto, [{"tipo": "foto_comprador"}] if tiene_foto else [])
                await notificar(db, org, "mensaje_nuevo", f"Mensaje nuevo por {NOMBRES[m.canal]}",
                                f"{texto[:200]}" + (f" (no respondió el asistente: {motivo})" if motivo else ""),
                                conversacion_id=conversacion.id)
                await db.commit()
                return

            resultado = await procesar_mensaje(db, conversacion, texto, simulado=False, foto=foto)
            try:
                await enviar_respuestas(db, enviador, m.contacto, org, resultado.mensajes)
            except CanalError as error:
                logger.warning("No se pudo responder por %s: %s", m.canal, error)
                await notificar(db, org, "falla_envio", f"No pudimos mandar la respuesta por {NOMBRES[m.canal]}",
                                "Revisá que la cuenta siga conectada y respondé desde la conversación.",
                                conversacion_id=conversacion.id)
                await db.commit()
    except Exception:  # noqa: BLE001 — un mensaje roto no tumba a los demás
        logger.exception("Error procesando un mensaje de %s", m.canal)


def _preparar_foto(crudo: bytes) -> bytes:
    """Corre en un hilo: decodificar imágenes es CPU pura y no debe frenar al servidor."""
    return recodificar(crudo if len(crudo) <= 750 * 1024 else _achicar(crudo))


def _achicar(datos: bytes) -> bytes:
    """Fotos grandes del celular: se achican antes de validarlas (recodificar acepta hasta 750 KB)."""
    import io

    from PIL import Image

    with Image.open(io.BytesIO(datos)) as im:
        if im.width * im.height > 40_000_000:
            raise ImagenInvalidaError("demasiados píxeles")
        im.thumbnail((1600, 1600))
        salida = io.BytesIO()
        im.convert("RGB").save(salida, "JPEG", quality=80)
        return salida.getvalue()
