"""Canales: conectar cuentas y recibir los webhooks de Meta (docs/007-Agentes/09, secciones 3.1 y 3.6).

* Conectar o desconectar: admin principal o responsable de negocio, con
  re-verificación (el token da acceso a los mensajes del negocio). Queda en la bitácora.
* El token nunca vuelve a la interfaz: solo los últimos 4 caracteres.
* ``/webhooks/meta`` es público pero exige la firma ``X-Hub-Signature-256``:
  sin firma válida no se lee nada (401). Repetidos y viejos se descartan.
"""

import asyncio
import json
import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, Field
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import async_session_factory, get_db_session
from app.core.dependencias import (
    ROLES_BORRADO,
    ROLES_DECISION,
    contexto_peticion,
    requiere_rol,
    verificar_reautenticacion,
)
from app.core.redis import get_redis_client
from app.models.usuario import Usuario
from app.schemas.base import EntradaEstricta
from app.services.atencion import configuracion
from app.services.auditoria import registrar_evento
from app.services.canales import conexiones, entrantes
from app.services.canales.meta import CANALES_META, leer_webhook, verificar_propiedad
from app.services.canales.seguridad_webhook import es_nuevo, es_reciente, firma_valida, responder_suscripcion

router = APIRouter(prefix="/canales", tags=["canales"])
webhooks = APIRouter(prefix="/webhooks", tags=["webhooks"])
_TAREAS: set = set()


class CanalEntrada(EntradaEstricta):
    canal: str = Field(pattern="^(whatsapp|messenger|instagram|yango)$")
    identificador: str = Field(min_length=3, max_length=64, pattern=r"^[A-Za-z0-9_\-]+$")
    token: str = Field(min_length=10, max_length=1000)
    nombre: str | None = Field(default=None, max_length=120)
    # Yango: punto de retiro del negocio (de dónde sale el envío).
    origen_lat: float | None = Field(default=None, ge=-90, le=90)
    origen_lon: float | None = Field(default=None, ge=-180, le=180)


class CanalSalida(BaseModel):
    id: uuid.UUID
    canal: str
    identificador: str
    nombre: str | None
    activo: bool
    token_final: str  # solo los últimos 4


def _salida(fila, token: str | None = None) -> CanalSalida:
    return CanalSalida(id=fila.id, canal=fila.canal, identificador=fila.identificador, nombre=fila.nombre,
                       activo=fila.activo, token_final=("…" + token[-4:]) if token else "…")


@router.get("", response_model=list[CanalSalida])
async def listar(
    db_session: AsyncSession = Depends(get_db_session),
    usuario: Usuario = Depends(requiere_rol(*ROLES_DECISION)),
) -> list[CanalSalida]:
    salida = []
    for fila in await conexiones.listar(db_session, usuario.organizacion_id):
        datos = await conexiones.activo(db_session, usuario.organizacion_id, fila.canal)
        salida.append(_salida(fila, datos[1] if datos else None))
    return salida


@router.post("", response_model=CanalSalida, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(verificar_reautenticacion)])
async def conectar(
    entrada: CanalEntrada,
    request: Request,
    db_session: AsyncSession = Depends(get_db_session),
    usuario: Usuario = Depends(requiere_rol(*ROLES_BORRADO)),
) -> CanalSalida:
    if entrada.canal == "yango":
        if entrada.origen_lat is None or entrada.origen_lon is None:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                                detail="Para Yango cargá la ubicación de tu local (de dónde salen los envíos).")
        config = await configuracion.obtener_config(db_session, usuario.organizacion_id)
        config.origen_lat = Decimal(str(round(entrada.origen_lat, 6)))
        config.origen_lon = Decimal(str(round(entrada.origen_lon, 6)))
    if entrada.canal in CANALES_META and not await verificar_propiedad(entrada.canal, entrada.identificador, entrada.token):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Meta no confirmó que ese token tenga acceso a esa cuenta. Revisá el ID y el token.",
        )
    try:
        fila = await conexiones.conectar(db_session, usuario.organizacion_id, entrada.canal, entrada.identificador,
                                         entrada.token, entrada.nombre)
    except conexiones.ConexionError as error:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(error)) from None
    salida = _salida(fila, entrada.token)
    await db_session.commit()
    await registrar_evento(
        "canal_conectado", organizacion_id=usuario.organizacion_id, usuario_id=usuario.id,
        objetivo_tipo="canal", objetivo_id=fila.id, detalle={"canal": entrada.canal}, **contexto_peticion(request),
    )
    return salida


@router.delete("/{conexion_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(verificar_reautenticacion)])
async def desconectar(
    conexion_id: uuid.UUID,
    request: Request,
    db_session: AsyncSession = Depends(get_db_session),
    usuario: Usuario = Depends(requiere_rol(*ROLES_BORRADO)),
) -> Response:
    if not await conexiones.desconectar(db_session, usuario.organizacion_id, conexion_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No existe esa conexión.")
    await db_session.commit()
    await registrar_evento(
        "canal_desconectado", organizacion_id=usuario.organizacion_id, usuario_id=usuario.id,
        objetivo_tipo="canal", objetivo_id=conexion_id, **contexto_peticion(request),
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------------ webhooks de Meta


@webhooks.get("/meta")
async def verificar_suscripcion(
    modo: str | None = Query(default=None, alias="hub.mode"),
    token: str | None = Query(default=None, alias="hub.verify_token"),
    desafio: str | None = Query(default=None, alias="hub.challenge"),
) -> Response:
    respuesta = responder_suscripcion(modo, token, desafio, get_settings().meta_verify_token)
    if respuesta is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Token de verificación inválido.")
    return Response(content=respuesta, media_type="text/plain")


@webhooks.post("/meta")
async def recibir(request: Request, redis: Redis = Depends(get_redis_client)) -> dict:
    cuerpo = await request.body()
    if not firma_valida(cuerpo, request.headers.get("x-hub-signature-256"), get_settings().meta_app_secret):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Firma inválida.")
    try:
        datos = json.loads(cuerpo)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="JSON inválido.") from None
    for mensaje in leer_webhook(datos if isinstance(datos, dict) else {})[:50]:
        if not es_reciente(mensaje.marca_tiempo):
            continue
        try:
            if not await es_nuevo(redis, mensaje.canal, mensaje.id_mensaje):
                continue
        except RedisError:
            pass  # sin Redis puede llegar un repetido; es preferible a perder mensajes
        tarea = asyncio.create_task(entrantes.procesar(async_session_factory, redis, mensaje))
        _TAREAS.add(tarea)
        tarea.add_done_callback(_TAREAS.discard)
    return {"ok": True}
