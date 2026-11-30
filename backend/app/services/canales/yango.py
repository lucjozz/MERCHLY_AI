"""Sub-agente Envíos con Yango Delivery (docs/007-Agentes/09, sección 3.6). Sin FastAPI.

Solo COTIZA (``check-price``): no crea envíos. El envío lo pide el vendedor.
Siempre es un costo ESTIMADO. Si Yango falla, tarda o cobra en otra moneda,
devuelve None y el agente usa las tarifas por zona del dueño.

La URL y el formato salen de la API B2B de Yango (``/check-price``); se confirman
con Yango Bolivia al pedir las credenciales (configurable en ``YANGO_API_URL``).
"""

import logging
import re
from decimal import Decimal, InvalidOperation

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)
_COORDENADAS = re.compile(r"Ubicación compartida: (-?\d{1,2}\.\d+), (-?\d{1,3}\.\d+)")


def coordenadas_en(texto: str) -> tuple[float, float] | None:
    """Las coordenadas que dejó el canal cuando el comprador compartió su ubicación."""
    m = _COORDENADAS.search(texto or "")
    if not m:
        return None
    lat, lon = float(m.group(1)), float(m.group(2))
    return (lat, lon) if -90 <= lat <= 90 and -180 <= lon <= 180 else None


async def cotizar(token: str, origen: tuple[float, float], destino: tuple[float, float], moneda: str,
                  cliente: httpx.AsyncClient | None = None) -> Decimal | None:
    cuerpo = {
        "items": [{"quantity": 1, "size": {"length": 0.3, "width": 0.3, "height": 0.3}, "weight": 3}],
        "route_points": [{"coordinates": [origen[1], origen[0]]}, {"coordinates": [destino[1], destino[0]]}],
        "requirements": {"taxi_class": "express"},
    }
    if cliente is None:
        from app.services.canales.meta import cliente_compartido

        cliente = cliente_compartido()
    try:
        r = await cliente.post(
            f"{get_settings().yango_api_url.rstrip('/')}/check-price", json=cuerpo,
            headers={"Authorization": f"Bearer {token}", "Accept-Language": "es"}, timeout=8.0,
        )
        if r.status_code != 200:
            logger.warning("Yango respondió %s al cotizar", r.status_code)
            return None
        datos = r.json()
        codigo = ((datos.get("currency_rules") or {}).get("code") or "").upper()
        if codigo and codigo != moneda.upper():
            return None  # nunca se muestra un monto en otra moneda como si fuera la del negocio
        precio = Decimal(str(datos.get("price")))
        return precio.quantize(Decimal("1")) if precio > 0 else None
    except (httpx.HTTPError, ValueError, InvalidOperation, TypeError) as error:
        logger.warning("No se pudo cotizar con Yango: %s", type(error).__name__)
        return None
