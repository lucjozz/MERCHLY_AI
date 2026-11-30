"""Base para schemas de ENTRADA (docs/013-Seguridad/04, sección 5).

``extra="forbid"``: un campo que el cliente no debería mandar (``rol``,
``estado``, ``user_id``, ``organizacion_id``...) produce 422 en vez de
ignorarse en silencio (protección contra mass assignment).
``str_strip_whitespace``: quita espacios de los extremos.
"""

import re
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict

# Caracteres de control y de dirección (RLO, etc.): sirven para disfrazar textos ("gpj.exe" → "exe.jpg").
_INVISIBLES = re.compile(r"[\x00-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2066-\u2069]")


def limpiar_nombre(valor: str) -> str:
    """Nombres de personas y negocios: sin invisibles y sin < > (defensa extra contra HTML/scripts,
    aunque la interfaz ya escapa todo)."""
    return _INVISIBLES.sub("", valor).replace("<", "").replace(">", "").strip()


def _validar_nombre(valor: str) -> str:
    if "<" in valor or ">" in valor:
        raise ValueError("El nombre no puede tener los signos < ni >.")
    limpio = limpiar_nombre(valor)
    if len(limpio) < 2:
        raise ValueError("El nombre es demasiado corto.")
    return limpio


NombreSeguro = Annotated[str, AfterValidator(_validar_nombre)]


class EntradaEstricta(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
