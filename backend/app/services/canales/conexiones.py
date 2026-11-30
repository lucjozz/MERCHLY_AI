"""Cuentas conectadas por cada negocio (WhatsApp, Messenger, Instagram, Yango). Token siempre CIFRADO."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.atencion import CanalConectado
from app.services.canales.seguridad_webhook import cifrar_token, descifrar_token

CANALES = ("whatsapp", "messenger", "instagram", "yango")


class ConexionError(Exception):
    """Mensaje apto para mostrar al usuario."""


async def listar(db: AsyncSession, org: uuid.UUID) -> list[CanalConectado]:
    return list((await db.execute(
        select(CanalConectado).where(CanalConectado.organizacion_id == org, CanalConectado.eliminado_en.is_(None))
        .order_by(CanalConectado.canal)
    )).scalars())


async def conectar(db: AsyncSession, org: uuid.UUID, canal: str, identificador: str, token: str,
                   nombre: str | None = None) -> CanalConectado:
    """Un canal de cada tipo por negocio: conectar de nuevo reemplaza el anterior."""
    if canal not in CANALES:
        raise ConexionError("Canal desconocido.")
    ahora = datetime.now(UTC)
    for anterior in await listar(db, org):
        if anterior.canal == canal:
            anterior.eliminado_en = ahora
            anterior.activo = False
    await db.flush()
    fila = CanalConectado(
        id=uuid.uuid4(), organizacion_id=org, canal=canal, identificador=identificador.strip()[:64],
        nombre=(nombre or "").strip()[:120] or None, token_cifrado=cifrar_token(org, canal, token.strip()), activo=True,
    )
    db.add(fila)
    try:
        await db.flush()
    except IntegrityError as error:
        await db.rollback()
        raise ConexionError("Esa cuenta ya está conectada a otro negocio. Si es tuya, desconectala allá primero.") from error
    return fila


async def desconectar(db: AsyncSession, org: uuid.UUID, conexion_id: uuid.UUID) -> bool:
    fila = (await db.execute(select(CanalConectado).where(
        CanalConectado.id == conexion_id, CanalConectado.organizacion_id == org, CanalConectado.eliminado_en.is_(None),
    ))).scalar_one_or_none()
    if fila is None:
        return False
    fila.eliminado_en, fila.activo = datetime.now(UTC), False
    await db.flush()
    return True


async def activo(db: AsyncSession, org: uuid.UUID, canal: str) -> tuple[CanalConectado, str] | None:
    """(fila, token en claro) del canal activo, o None."""
    fila = next((c for c in await listar(db, org) if c.canal == canal and c.activo), None)
    if fila is None:
        return None
    return fila, descifrar_token(org, canal, fila.token_cifrado)


async def organizacion_de(db: AsyncSession, canal: str, identificador: str) -> uuid.UUID | None:
    """Ruteo del webhook: a qué negocio va (función SECURITY DEFINER; no expone nada más)."""
    return await db.scalar(text("SELECT organizacion_de_canal(:c, :i)"), {"c": canal, "i": identificador[:64]})
