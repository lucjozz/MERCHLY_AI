"""Huella de imagen (dHash de 64 bits) para el sub-agente Visión. Sin dependencias de la app.

Se calcula UNA vez al subir la foto y se guarda en ``inventario_fotos.huella``: comparar
una foto del comprador contra el catálogo es comparar números, no decodificar imágenes.
Postgres no tiene enteros sin signo: se guarda desplazada al rango de BIGINT.
"""

import io

from PIL import Image

_DESPLAZAMIENTO = 1 << 63


def huella(datos: bytes) -> int | None:
    """dHash de 64 bits: resiste cambios de tamaño, compresión y brillo."""
    try:
        with Image.open(io.BytesIO(datos)) as im:
            im.draft("L", (64, 64))  # JPEG: decodifica directo en chico (mucho más rápido)
            gris = im.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
    except Exception:  # noqa: BLE001 — una foto ilegible simplemente no se compara
        return None
    pixeles = list(gris.getdata())
    bits = 0
    for fila in range(8):
        for col in range(8):
            bits = (bits << 1) | int(pixeles[fila * 9 + col] > pixeles[fila * 9 + col + 1])
    return bits


def distancia(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def a_bigint(valor: int | None) -> int | None:
    return None if valor is None else valor - _DESPLAZAMIENTO


def de_bigint(valor: int | None) -> int | None:
    return None if valor is None else valor + _DESPLAZAMIENTO
