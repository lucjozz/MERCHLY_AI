"""Envíos con Yango: solo cotiza, en la moneda del negocio (docs/007-Agentes/09, sección 3.6)."""

import json
from decimal import Decimal

import httpx

from app.services.canales.yango import coordenadas_en, cotizar


def _cliente(respuesta: httpx.Response, registro: list) -> httpx.AsyncClient:
    def manejar(pedido: httpx.Request) -> httpx.Response:
        registro.append(pedido)
        return respuesta
    return httpx.AsyncClient(transport=httpx.MockTransport(manejar))


def test_coordenadas_del_mensaje() -> None:
    assert coordenadas_en("hola [Ubicación compartida: -17.783300, -63.182100]") == (-17.7833, -63.1821)
    assert coordenadas_en("vivo en el Plan 3000") is None
    assert coordenadas_en("[Ubicación compartida: 95.0, 10.0]") is None


async def test_cotiza_en_bolivianos_y_redondea() -> None:
    registro: list = []
    r = httpx.Response(200, json={"price": "23.40", "currency_rules": {"code": "BOB"}})
    precio = await cotizar("TOKEN-Y", (-17.78, -63.18), (-17.80, -63.15), "BOB", _cliente(r, registro))
    assert precio == Decimal("23")
    cuerpo = json.loads(registro[0].content)
    assert registro[0].url.path.endswith("/check-price") and registro[0].headers["authorization"] == "Bearer TOKEN-Y"
    assert cuerpo["route_points"][0]["coordinates"] == [-63.18, -17.78]  # Yango usa [longitud, latitud]


async def test_otra_moneda_o_error_no_cotiza() -> None:
    usd = httpx.Response(200, json={"price": "5", "currency_rules": {"code": "USD"}})
    assert await cotizar("T", (0, 0), (1, 1), "BOB", _cliente(usd, [])) is None
    assert await cotizar("T", (0, 0), (1, 1), "BOB", _cliente(httpx.Response(401, json={}), [])) is None
    assert await cotizar("T", (0, 0), (1, 1), "BOB", _cliente(httpx.Response(200, content=b"no json"), [])) is None
