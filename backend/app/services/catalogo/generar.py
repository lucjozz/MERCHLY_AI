"""Junta los datos del catálogo PÚBLICO (nunca costos ni stock real) y lo dibuja (docs/007-Agentes/08, sección 3.2)."""

import asyncio
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.inventario import InventarioFoto, InventarioProducto
from app.models.organizacion import Organizacion
from app.services.catalogo.diseno import (
    MAX_PRODUCTOS,
    Negocio,
    ProductoCatalogo,
    renderizar,
)
from app.services.inventario import disponibles

TIPOS = {"pdf": "application/pdf", "historia": "image/png", "post": "image/png"}


async def productos_para_catalogo(
    db: AsyncSession, org: uuid.UUID, formato: str, incluir_agotados: bool
) -> list[ProductoCatalogo]:
    productos = list(
        (
            await db.execute(
                select(InventarioProducto)
                .where(
                    InventarioProducto.organizacion_id == org,
                    InventarioProducto.eliminado_en.is_(None),
                    InventarioProducto.publicado.is_(True),
                )
                .order_by(InventarioProducto.nombre, InventarioProducto.id)
            )
        ).scalars()
    )
    if not incluir_agotados:
        productos = [p for p in productos if disponibles(p) > 0]
    productos = productos[: MAX_PRODUCTOS[formato]]
    ids = [p.id for p in productos]
    fotos: dict[uuid.UUID, bytes] = {}
    if ids:
        filas = await db.execute(
            select(InventarioFoto.producto_id, InventarioFoto.contenido)
            .where(InventarioFoto.organizacion_id == org, InventarioFoto.producto_id.in_(ids))
            .order_by(InventarioFoto.orden, InventarioFoto.creado_en)
        )
        for producto_id, contenido in filas:
            fotos.setdefault(producto_id, contenido)  # solo la primera foto de cada producto
    return [
        ProductoCatalogo(
            nombre=p.nombre, precio=p.precio_venta, descripcion=p.descripcion, foto=fotos.get(p.id),
            agotado=disponibles(p) <= 0,
        )
        for p in productos
    ]


async def generar(db: AsyncSession, org: uuid.UUID, formato: str, incluir_agotados: bool) -> tuple[bytes, int]:
    """(bytes, cantidad de productos). El dibujo corre en un hilo para no frenar al servidor."""
    organizacion = await db.get(Organizacion, org)
    productos = await productos_para_catalogo(db, org, formato, incluir_agotados)
    negocio = Negocio(id=org, nombre=organizacion.nombre, rubro=organizacion.rubro, moneda=organizacion.moneda)
    return await asyncio.to_thread(renderizar, negocio, productos, formato), len(productos)
