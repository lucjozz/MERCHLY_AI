"""Endpoints de confianza, principiantes y comunidad (docs/004-Backend/06)."""

import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.core.dependencias import ROLES_BORRADO, TODOS_LOS_ROLES, contexto_peticion, requiere_rol
from app.core.redis import get_redis_client
from app.models.organizacion import Organizacion
from app.models.usuario import Usuario
from app.schemas.inventario import ProductoInventario
from app.services import crecimiento
from app.services.auditoria import registrar_evento
from app.services.inventario import obtener_vista
from app.services.tipo_cambio import TipoCambioNoDisponibleError, obtener_tipo_cambio

router = APIRouter(tags=["crecimiento"])


class Aciertos(BaseModel):
    aprobados: int
    en_inventario: int
    vendidos: int
    con_margen: int


class Paso(BaseModel):
    clave: str
    titulo: str
    enlace: str
    hecho: bool


class Tendencia(BaseModel):
    categoria: str
    puesto: int


class Referidos(BaseModel):
    codigo: str
    negocios_sumados: int


@router.get("/analitica/aciertos", response_model=Aciertos)
async def aciertos(db: AsyncSession = Depends(get_db_session), usuario: Usuario = Depends(requiere_rol(*TODOS_LOS_ROLES))) -> Aciertos:
    return Aciertos(**await crecimiento.aciertos(db, usuario.organizacion_id))


@router.get("/organizacion/primeros-pasos", response_model=list[Paso])
async def primeros_pasos(db: AsyncSession = Depends(get_db_session), usuario: Usuario = Depends(requiere_rol(*TODOS_LOS_ROLES))) -> list[Paso]:
    return [Paso(**p) for p in await crecimiento.primeros_pasos(db, usuario.organizacion_id)]


@router.get("/tendencias", response_model=list[Tendencia])
async def tendencias(db: AsyncSession = Depends(get_db_session), usuario: Usuario = Depends(requiere_rol(*TODOS_LOS_ROLES))) -> list[Tendencia]:
    organizacion = await db.get(Organizacion, usuario.organizacion_id)
    return [Tendencia(**t) for t in await crecimiento.tendencias(db, getattr(organizacion, "pais", "BO") or "BO")]


@router.get("/organizacion/referidos", response_model=Referidos)
async def referidos(db: AsyncSession = Depends(get_db_session), usuario: Usuario = Depends(requiere_rol(*TODOS_LOS_ROLES))) -> Referidos:
    return Referidos(**await crecimiento.referidos(db, usuario.organizacion_id))


@router.post("/inventario/desde-candidato/{producto_candidato_id}", response_model=ProductoInventario, status_code=status.HTTP_201_CREATED)
async def agregar_desde_candidato(
    producto_candidato_id: uuid.UUID,
    request: Request,
    db: AsyncSession = Depends(get_db_session),
    redis: Redis = Depends(get_redis_client),
    usuario: Usuario = Depends(requiere_rol(*ROLES_BORRADO)),
) -> ProductoInventario:
    """"Agregar a mi inventario" desde una sugerencia que aprobó una persona."""
    organizacion = await db.get(Organizacion, usuario.organizacion_id)
    tipo_cambio: Decimal | None = None
    if getattr(organizacion, "moneda", "USD") == "BOB":
        if organizacion.tipo_cambio:
            tipo_cambio = Decimal(organizacion.tipo_cambio)
        else:
            try:
                tipo_cambio = Decimal(str((await obtener_tipo_cambio(redis)).valor))
            except TipoCambioNoDisponibleError:
                raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="No pudimos obtener el dólar del BCB para convertir el precio.")
    org_id, usuario_id = usuario.organizacion_id, usuario.id
    try:
        producto = await crecimiento.desde_candidato(db, org_id, producto_candidato_id, tipo_cambio)
    except crecimiento.NoAprobadoError:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Solo se pueden agregar productos que aprobaste.")
    except crecimiento.YaEnInventarioError:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Ese producto ya está en tu inventario.")
    if producto is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No existe ese producto.")
    await registrar_evento("inventario_creado", organizacion_id=org_id, usuario_id=usuario_id, objetivo_tipo="inventario",
                           objetivo_id=producto.id, detalle={"nombre": producto.nombre, "origen": "aprobado"}, **contexto_peticion(request))
    return await obtener_vista(db, org_id, producto)
