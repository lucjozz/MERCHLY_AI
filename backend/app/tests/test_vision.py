"""Sub-agente Visión: huella de imagen (docs/007-Agentes/09, sección 3.4)."""

import io

from PIL import Image, ImageDraw

from app.services.atencion.vision import UMBRAL_ALTA
from app.services.huella import a_bigint, de_bigint, distancia, huella


def _img(color_barra: str, tamano: int = 300, formato: str = "PNG") -> bytes:
    im = Image.new("RGB", (tamano, tamano), "white")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, tamano // 2, tamano), fill=color_barra)
    d.ellipse((tamano // 3, tamano // 3, tamano, tamano), fill="#222")
    s = io.BytesIO()
    im.save(s, formato)
    return s.getvalue()


def test_misma_imagen_achicada_es_casi_igual() -> None:
    a, b = huella(_img("#c33")), huella(_img("#c33", 120, "JPEG"))
    assert a is not None and b is not None and distancia(a, b) <= UMBRAL_ALTA


def test_imagen_distinta_esta_lejos() -> None:
    im = Image.new("RGB", (300, 300), "white")
    ImageDraw.Draw(im).rectangle((150, 0, 300, 150), fill="#000")
    s = io.BytesIO()
    im.save(s, "PNG")
    assert distancia(huella(_img("#c33")), huella(s.getvalue())) > UMBRAL_ALTA


def test_basura_no_rompe() -> None:
    assert huella(b"no es una imagen") is None


def test_huella_entra_en_bigint_y_vuelve_igual() -> None:
    for valor in (0, 1, (1 << 63) - 1, 1 << 63, (1 << 64) - 1):
        guardado = a_bigint(valor)
        assert -(1 << 63) <= guardado < (1 << 63) and de_bigint(guardado) == valor
