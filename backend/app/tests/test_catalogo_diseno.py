"""Catálogo diseñado en PDF e imagen (docs/007-Agentes/08, sección 3.2)."""

import io
import uuid
from decimal import Decimal

import pytest
from PIL import Image

from app.services.catalogo.diseno import (
    MAX_PRODUCTOS,
    Negocio,
    ProductoCatalogo,
    _estilo,
    formatear_precio,
    renderizar,
)


def _foto() -> bytes:
    salida = io.BytesIO()
    Image.new("RGB", (640, 480), "#3a7").save(salida, "WEBP")
    return salida.getvalue()


PRODUCTOS = [
    ProductoCatalogo("Taladro percutor 800W con maletín y brocas para hormigón", Decimal("1250"), "Incluye 10 brocas", _foto()),
    ProductoCatalogo("Ñandú de peluche", Decimal("85.40"), None, None),
    ProductoCatalogo("Lámpara", None, None, b"no es una imagen", agotado=True),
]
NEGOCIO = Negocio(uuid.uuid4(), "Ferretería Don Ñato del Plan 3000 con nombre larguísimo", "Ferretería", "BOB")


@pytest.mark.parametrize("formato,tamano", [("post", (1080, 1080)), ("historia", (1080, 1920))])
def test_imagenes_con_tamano_exacto(formato, tamano) -> None:
    datos = renderizar(NEGOCIO, PRODUCTOS * 5, formato)
    with Image.open(io.BytesIO(datos)) as im:
        assert im.format == "PNG" and im.size == tamano


def test_pdf_con_portada_y_paginas() -> None:
    datos = renderizar(NEGOCIO, PRODUCTOS * 5, "pdf")  # 15 productos → portada + 3 páginas
    assert datos.startswith(b"%PDF") and datos.count(b"/Type /Page\n") + datos.count(b"/Type /Page\r") + datos.count(b"/Type /Page ") >= 1
    assert len(datos) < 5_000_000


def test_sin_productos_no_falla() -> None:
    assert renderizar(NEGOCIO, [], "pdf").startswith(b"%PDF")
    assert renderizar(NEGOCIO, [], "post").startswith(b"\x89PNG")


def test_formato_invalido() -> None:
    with pytest.raises(ValueError):
        renderizar(NEGOCIO, PRODUCTOS, "svg")


def test_precios_redondeados_y_consultar() -> None:
    assert formatear_precio(Decimal("1250"), "BOB") == "Bs 1.250"
    assert formatear_precio(Decimal("85.6"), "BOB") == "Bs 86"
    assert formatear_precio(None, "BOB") == "Consultar precio"
    assert formatear_precio(Decimal("10"), "XYZ") == "XYZ 10"


def test_estilo_distinto_segun_el_negocio() -> None:
    estilos = {_estilo(uuid.uuid4()) for _ in range(40)}
    assert len(estilos) > 4  # no todos los negocios reciben el mismo diseño
    org = uuid.uuid4()
    assert _estilo(org) == _estilo(org)  # y el de cada negocio es estable


def test_topes_de_productos() -> None:
    assert MAX_PRODUCTOS == {"pdf": 60, "historia": 6, "post": 4}
