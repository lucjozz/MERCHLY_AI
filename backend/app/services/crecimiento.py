"""Confianza, principiantes y comunidad (docs/004-Backend/06). Sin FastAPI.

* ``aciertos``: aprobados → en inventario → vendidos → con margen.
* ``primeros_pasos``: checklist de la primera venta con el avance REAL.
* ``tendencias``: ranking anónimo (función SECURITY DEFINER con k-anonimato).
* ``referidos``: código propio y cuántos negocios se sumaron.
* ``desde_candidato``: "Agregar a mi inventario" desde una sugerencia aprobada.
"""

import secrets
import uuid
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.atencion import Pedido
from app.models.campana import Campana
from app.models.inventario import InventarioProducto
from app.models.organizacion import Organizacion
from app.models.producto_candidato import ProductoCandidato

VENDIDO = ("pagado", "entregado")
ALFABETO = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"


def generar_codigo_referido() -> str:
    return "MRCH-" + "".join(secrets.choice(ALFABETO) for _ in range(6))


def _vigente(modelo, org: uuid.UUID):
    return (modelo.organizacion_id == org, modelo.eliminado_en.is_(None))


async def _ids_vendidos(db: AsyncSession, org: uuid.UUID) -> set[str]:
    """Productos del inventario que aparecen en pedidos pagados o entregados (los simulados no cuentan)."""
    items = (
        await db.execute(
            select(Pedido.items).where(Pedido.organizacion_id == org, Pedido.estado.in_(VENDIDO), Pedido.simulado.is_(False))
        )
    ).scalars()
    return {str(i["producto_id"]) for lista in items for i in lista}


async def aciertos(db: AsyncSession, org: uuid.UUID) -> dict:
    aprobados = await db.scalar(
        select(func.count()).select_from(ProductoCandidato).where(
            *_vigente(ProductoCandidato, org), ProductoCandidato.estado == "en_catalogo"
        )
    ) or 0
    vinculados = list(
        (
            await db.execute(
                select(InventarioProducto).where(
                    *_vigente(InventarioProducto, org), InventarioProducto.producto_candidato_id.is_not(None)
                )
            )
        ).scalars()
    )
    vendidos_ids = await _ids_vendidos(db, org)
    vendidos = [p for p in vinculados if str(p.id) in vendidos_ids]
    con_margen = [
        p for p in vendidos
        if p.precio_venta is not None and p.costo_unitario is not None
        and p.precio_venta - p.costo_unitario - (p.gastos_unitarios or Decimal("0")) > 0
    ]
    return {
        "aprobados": aprobados,
        "en_inventario": len({p.producto_candidato_id for p in vinculados}),
        "vendidos": len(vendidos),
        "con_margen": len(con_margen),
    }


PASOS = [
    ("perfil", "Completá el perfil de tu negocio", "/configuracion"),
    ("investigar", "Pedile a la IA que investigue productos", "/productos"),
    ("aprobar", "Aprobá un producto que te convenza", "/productos?estado=candidato"),
    ("inventario", "Cargalo a tu inventario con stock", "/inventario"),
    ("publicar", "Publicalo en tu catálogo", "/inventario"),
    ("campana", "Armá una campaña para promocionarlo", "/marketing"),
    ("venta", "Cerrá tu primera venta", "/atencion"),
]


async def primeros_pasos(db: AsyncSession, org: uuid.UUID) -> list[dict]:
    organizacion = await db.get(Organizacion, org)

    async def contar(modelo, *condiciones) -> int:
        return await db.scalar(select(func.count()).select_from(modelo).where(*_vigente(modelo, org), *condiciones)) or 0

    hecho = {
        "perfil": bool(organizacion and organizacion.onboarding_completo),
        "investigar": await contar(ProductoCandidato) > 0,
        "aprobar": await contar(ProductoCandidato, ProductoCandidato.estado == "en_catalogo") > 0,
        "inventario": await contar(InventarioProducto, InventarioProducto.stock > 0) > 0,
        "publicar": await contar(InventarioProducto, InventarioProducto.publicado.is_(True)) > 0,
        "campana": await contar(Campana) > 0,
        "venta": (
            await db.scalar(
                select(func.count()).select_from(Pedido).where(
                    Pedido.organizacion_id == org, Pedido.estado.in_(VENDIDO), Pedido.simulado.is_(False)
                )
            ) or 0
        ) > 0,
    }
    return [{"clave": c, "titulo": t, "enlace": e, "hecho": hecho[c]} for c, t, e in PASOS]


async def tendencias(db: AsyncSession, mercado: str, dias: int = 7) -> list[dict]:
    """Solo categorías investigadas por al menos 3 negocios distintos (lo impone la función en la base)."""
    filas = await db.execute(
        text("SELECT categoria, puesto FROM tendencias_anonimas(:m, :d, 3)"), {"m": mercado[:2], "d": dias}
    )
    return [{"categoria": c, "puesto": p} for c, p in filas]


async def referidos(db: AsyncSession, org: uuid.UUID) -> dict:
    organizacion = await db.get(Organizacion, org)
    codigo = organizacion.codigo_referido
    if codigo is None:
        organizacion.codigo_referido = codigo = generar_codigo_referido()
        try:
            await db.commit()
        except IntegrityError:
            # Dos pedidos a la vez: gana el primero y se usa su código (sin error 500).
            await db.rollback()
            codigo = await db.scalar(select(Organizacion.codigo_referido).where(Organizacion.id == org))
    sumados = await db.scalar(select(func.count()).select_from(Organizacion).where(Organizacion.referida_por == org)) or 0
    return {"codigo": codigo, "negocios_sumados": sumados}


async def organizacion_por_codigo(db: AsyncSession, codigo: str | None) -> uuid.UUID | None:
    if not codigo:
        return None
    limpio = codigo.strip().upper()
    if not limpio.startswith("MRCH-") or len(limpio) != 11 or any(ch not in ALFABETO for ch in limpio[5:]):
        return None
    return await db.scalar(select(Organizacion.id).where(Organizacion.codigo_referido == limpio, Organizacion.activo.is_(True)))


class YaEnInventarioError(Exception):
    pass


class NoAprobadoError(Exception):
    pass


@dataclass
class DatosDesdeCandidato:
    nombre: str
    precio_venta: Decimal | None
    costo_unitario: Decimal | None


async def desde_candidato(
    db: AsyncSession, org: uuid.UUID, candidato_id: uuid.UUID, tipo_cambio: Decimal | None
) -> InventarioProducto | None:
    """Crea el producto en el inventario a partir de una sugerencia APROBADA. Precios convertidos a la moneda del negocio."""
    candidato = (
        # FOR UPDATE: dos clics a la vez no crean dos productos (el segundo espera y ve el primero).
        await db.execute(select(ProductoCandidato).where(ProductoCandidato.id == candidato_id, *_vigente(ProductoCandidato, org)).with_for_update())
    ).scalar_one_or_none()
    if candidato is None:
        return None
    if candidato.estado != "en_catalogo":
        raise NoAprobadoError()
    ya = await db.scalar(
        select(func.count()).select_from(InventarioProducto).where(
            *_vigente(InventarioProducto, org), InventarioProducto.producto_candidato_id == candidato_id
        )
    )
    if ya:
        raise YaEnInventarioError()
    factor = tipo_cambio if tipo_cambio and tipo_cambio > 0 else Decimal("1")

    def convertir(usd) -> Decimal | None:
        return None if usd is None else (Decimal(str(usd)) * factor).quantize(Decimal("1"))

    nombre = candidato.nombre_producto.removesuffix(" (simulado)").strip()[:200]
    producto = InventarioProducto(
        id=uuid.uuid4(), organizacion_id=org, nombre=nombre, especificaciones={},
        precio_venta=convertir(candidato.precio_sugerido_venta), costo_unitario=convertir(candidato.precio_estimado_proveedor),
        stock=0, publicado=False, origen="aprobado", producto_candidato_id=candidato.id,
    )
    db.add(producto)
    await db.commit()
    await db.refresh(producto)
    return producto
