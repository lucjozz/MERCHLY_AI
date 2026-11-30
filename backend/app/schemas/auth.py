"""Pydantic schemas para autenticación (docs/013-Seguridad/01 y 04)."""

import uuid
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, field_validator

from app.schemas.base import EntradaEstricta


def normalizar_email(valor: str) -> str:
    """Emails siempre en minúsculas y sin espacios (013-04, sección 3.2)."""
    return valor.strip().lower()


class LoginInput(EntradaEstricta):
    """Entrada de login. Límite de 128 caracteres en la contraseña: una
    contraseña enorme no llega a bcrypt (anti-DoS). Las contraseñas NO se
    recortan (un espacio al final es parte de la contraseña)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)

    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)

    normalizar_email_valido = field_validator("email")(normalizar_email)


class OlvidePasswordInput(EntradaEstricta):
    email: str = Field(min_length=3, max_length=255)

    normalizar_email_valido_olvido = field_validator("email")(normalizar_email)


class RestablecerPasswordInput(EntradaEstricta):
    """Las contraseñas no se recortan."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)

    token: str = Field(min_length=20, max_length=128)
    password: str = Field(min_length=12, max_length=128)


class RefreshInput(EntradaEstricta):
    refresh_token: str = Field(min_length=20, max_length=128)


class LogoutInput(EntradaEstricta):
    refresh_token: str | None = Field(default=None, min_length=20, max_length=128)


class GoogleLoginInput(EntradaEstricta):
    id_token: str = Field(min_length=20, max_length=4096)
    codigo_referido: str | None = Field(default=None, max_length=20)


class SesionOutput(BaseModel):
    """Par de tokens. Solo lo recibe el BFF de Next (servidor), que los
    guarda en cookies HttpOnly: el navegador nunca los ve."""

    access_token: str
    token_type: str = "bearer"  # noqa: S105 (tipo de token, no un secreto)
    expira_en: int
    refresh_token: str
    refresh_expira_en: int


class UsuarioActual(BaseModel):
    """El usuario autenticado actual."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    nombre: str
    rol: str
    activo: bool
    organizacion_id: uuid.UUID
    organizacion_nombre: str | None = None
    totp_activado: Annotated[bool, BeforeValidator(bool)] = False  # None (usuarios viejos) = no


# ------------------------------------------------------------ verificación en dos pasos (013-09)


class DesafioOutput(BaseModel):
    """La contraseña (o Google) estaba bien, pero falta el código del celular."""

    requiere_2fa: bool = True
    desafio: str


class VerificarDosPasosInput(EntradaEstricta):
    desafio: str = Field(min_length=20, max_length=100)
    codigo: str = Field(min_length=6, max_length=12)


class CodigoInput(EntradaEstricta):
    codigo: str = Field(min_length=6, max_length=12)


class ReautenticarInput(EntradaEstricta):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)

    codigo: str | None = Field(default=None, min_length=6, max_length=12)
    password: str | None = Field(default=None, min_length=1, max_length=128)


class DosPasosInicio(BaseModel):
    secreto: str
    uri: str
    qr: str  # data URI SVG para mostrar en <img>


class CodigosRespaldo(BaseModel):
    codigos: list[str]
