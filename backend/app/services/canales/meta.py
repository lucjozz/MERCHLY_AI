"""Sub-agente Canales: WhatsApp Cloud API, Messenger e Instagram (docs/007-Agentes/09, sección 3.1). Sin FastAPI.

* ``leer_webhook``: convierte el JSON de Meta en mensajes entrantes simples.
  Solo texto, foto y ubicación; el resto se ignora. Los "ecos" (mensajes que
  manda la propia página) no se procesan.
* ``Enviador``: manda texto e imágenes con el token del negocio.
* Las fotos entrantes se bajan SOLO de dominios de Meta (evita SSRF) y con tope de tamaño.
"""

import io
import json
import logging
import re
from dataclasses import dataclass, field
from urllib.parse import urlparse

import httpx
from PIL import Image

from app.core.config import get_settings

logger = logging.getLogger(__name__)

CANALES_META = ("whatsapp", "messenger", "instagram")
MAX_BYTES_FOTO = 5 * 1024 * 1024
MAX_TEXTO = 1000
DOMINIOS_MEDIA = ("fbcdn.net", "facebook.com", "fbsbx.com", "cdninstagram.com", "whatsapp.net")


class CanalError(Exception):
    """El envío o la descarga fallaron (mensaje apto para logs, sin datos del comprador)."""


@dataclass
class MensajeEntrante:
    canal: str
    identificador: str  # phone_number_id / page id / IG id: dice a qué negocio va
    contacto: str  # wa_id / PSID / IGSID
    id_mensaje: str
    marca_tiempo: int  # segundos unix
    texto: str = ""
    nombre: str | None = None
    media_id: str | None = None  # WhatsApp: id para bajar la foto
    media_url: str | None = None  # Messenger/IG: URL de la foto
    ubicacion: tuple[float, float] | None = None
    extras: dict = field(default_factory=dict)


_CLIENTE: httpx.AsyncClient | None = None


def cliente_compartido() -> httpx.AsyncClient:
    """Un solo cliente HTTP para todo el proceso: no se abre (ni se pierde) una conexión por mensaje."""
    global _CLIENTE
    if _CLIENTE is None or _CLIENTE.is_closed:
        _CLIENTE = httpx.AsyncClient(timeout=15.0, follow_redirects=False,
                                     limits=httpx.Limits(max_connections=50, max_keepalive_connections=10))
    return _CLIENTE


def _entero(valor) -> int:
    try:
        return int(valor or 0)
    except (TypeError, ValueError):
        return 0  # marca inválida: es_reciente() lo descarta


def _texto(valor) -> str:
    return str(valor or "")[:MAX_TEXTO]


def leer_webhook(cuerpo: dict) -> list[MensajeEntrante]:
    mensajes: list[MensajeEntrante] = []
    objeto = cuerpo.get("object")
    for entrada in cuerpo.get("entry") or []:
        if objeto == "whatsapp_business_account":
            for cambio in entrada.get("changes") or []:
                valor = cambio.get("value") or {}
                numero = str((valor.get("metadata") or {}).get("phone_number_id") or "")
                nombres = {c.get("wa_id"): (c.get("profile") or {}).get("name") for c in valor.get("contacts") or []}
                for m in valor.get("messages") or []:
                    tipo = m.get("type")
                    base = MensajeEntrante(
                        canal="whatsapp", identificador=numero, contacto=str(m.get("from") or ""),
                        id_mensaje=str(m.get("id") or ""), marca_tiempo=_entero(m.get("timestamp")),
                        nombre=_texto(nombres.get(m.get("from")))[:120] or None,
                    )
                    if tipo == "text":
                        base.texto = _texto((m.get("text") or {}).get("body"))
                    elif tipo == "image":
                        base.media_id = str((m.get("image") or {}).get("id") or "") or None
                        base.texto = _texto((m.get("image") or {}).get("caption"))
                    elif tipo == "location":
                        loc = m.get("location") or {}
                        try:
                            base.ubicacion = (float(loc["latitude"]), float(loc["longitude"]))
                        except (KeyError, TypeError, ValueError):
                            continue
                    else:
                        continue  # audio, stickers, etc.: no se procesan
                    if base.identificador and base.contacto and base.id_mensaje:
                        mensajes.append(base)
        elif objeto in ("page", "instagram"):
            canal = "messenger" if objeto == "page" else "instagram"
            cuenta = str(entrada.get("id") or "")
            for evento in entrada.get("messaging") or []:
                m = evento.get("message") or {}
                if not m or m.get("is_echo"):
                    continue
                base = MensajeEntrante(
                    canal=canal, identificador=cuenta, contacto=str((evento.get("sender") or {}).get("id") or ""),
                    id_mensaje=str(m.get("mid") or ""), marca_tiempo=_entero(evento.get("timestamp")) // 1000,
                    texto=_texto(m.get("text")),
                )
                for adjunto in m.get("attachments") or []:
                    payload = adjunto.get("payload") or {}
                    if adjunto.get("type") == "image" and payload.get("url"):
                        base.media_url = str(payload["url"])
                        break
                    if adjunto.get("type") == "location" and payload.get("coordinates"):
                        c = payload["coordinates"]
                        try:
                            base.ubicacion = (float(c["lat"]), float(c["long"]))
                        except (KeyError, TypeError, ValueError):
                            pass
                if (base.texto or base.media_url or base.ubicacion) and base.contacto and base.id_mensaje:
                    mensajes.append(base)
    return mensajes


def url_media_permitida(url: str) -> bool:
    try:
        partes = urlparse(url)
    except ValueError:
        return False
    host = (partes.hostname or "").lower()
    return partes.scheme == "https" and any(host == d or host.endswith("." + d) for d in DOMINIOS_MEDIA)


def a_jpeg(datos: bytes) -> bytes:
    """WhatsApp no acepta WebP como imagen: se convierte a JPEG (las fotos ya están limpias)."""
    with Image.open(io.BytesIO(datos)) as im:
        salida = io.BytesIO()
        im.convert("RGB").save(salida, "JPEG", quality=85)
        return salida.getvalue()


_ID_META = re.compile(r"^[A-Za-z0-9_.\-]{1,128}$")


async def verificar_propiedad(canal: str, identificador: str, token: str, cliente: httpx.AsyncClient | None = None) -> bool:
    """¿El token controla de verdad ese número/página/cuenta? Sin esto, un negocio podría
    conectar el número de OTRO y recibir los mensajes de sus clientes."""
    if not _ID_META.match(identificador):
        return False
    base = get_settings().meta_graph_url.rstrip("/")
    ruta = "me" if canal == "messenger" else identificador
    cliente = cliente or cliente_compartido()
    try:
        r = await cliente.get(f"{base}/{ruta}", params={"fields": "id"}, headers={"Authorization": f"Bearer {token}"})
        return r.status_code == 200 and str(r.json().get("id")) == identificador
    except (httpx.HTTPError, ValueError):
        return False


class Enviador:
    """Habla con la Graph API con el token de UN negocio. ``cliente`` se inyecta en los tests."""

    def __init__(self, canal: str, identificador: str, token: str, cliente: httpx.AsyncClient | None = None) -> None:
        self.canal, self.identificador, self.token = canal, identificador, token
        self.cliente = cliente or cliente_compartido()
        self.base = get_settings().meta_graph_url.rstrip("/")

    @property
    def _auth(self) -> dict:
        return {"Authorization": f"Bearer {self.token}"}

    async def _post(self, ruta: str, **kwargs) -> dict:
        try:
            r = await self.cliente.post(f"{self.base}/{ruta}", headers=self._auth, **kwargs)
        except httpx.HTTPError as error:
            raise CanalError(f"{self.canal}: sin conexión con Meta ({type(error).__name__})") from error
        if r.status_code >= 400:
            # Nunca se loguea el cuerpo completo: puede traer datos del comprador.
            codigo = (r.json().get("error") or {}).get("code") if r.headers.get("content-type", "").startswith("application/json") else None
            raise CanalError(f"{self.canal}: Meta respondió {r.status_code} (código {codigo})")
        return r.json() if r.content else {}

    async def enviar_texto(self, destino: str, texto: str) -> None:
        texto = texto[:4000]
        if self.canal == "whatsapp":
            await self._post(f"{self.identificador}/messages", json={
                "messaging_product": "whatsapp", "to": destino, "type": "text", "text": {"body": texto, "preview_url": False},
            })
        else:
            await self._post("me/messages", json={
                "recipient": {"id": destino}, "messaging_type": "RESPONSE", "message": {"text": texto},
            })

    async def enviar_imagen(self, destino: str, datos: bytes) -> None:
        jpeg = a_jpeg(datos)
        if self.canal == "whatsapp":
            subida = await self._post(
                f"{self.identificador}/media",
                data={"messaging_product": "whatsapp", "type": "image/jpeg"},
                files={"file": ("imagen.jpg", jpeg, "image/jpeg")},
            )
            await self._post(f"{self.identificador}/messages", json={
                "messaging_product": "whatsapp", "to": destino, "type": "image", "image": {"id": subida.get("id")},
            })
        else:
            subida = await self._post(
                "me/message_attachments",
                data={"message": json.dumps({"attachment": {"type": "image", "payload": {"is_reusable": False}}})},
                files={"filedata": ("imagen.jpg", jpeg, "image/jpeg")},
            )
            await self._post("me/messages", json={
                "recipient": {"id": destino}, "messaging_type": "RESPONSE",
                "message": {"attachment": {"type": "image", "payload": {"attachment_id": subida.get("attachment_id")}}},
            })

    async def bajar_foto(self, mensaje: MensajeEntrante) -> bytes | None:
        """Bytes de la foto del comprador (con tope). None si no se pudo."""
        try:
            url = mensaje.media_url
            if mensaje.media_id:
                if not _ID_META.match(mensaje.media_id):
                    return None
                r = await self.cliente.get(f"{self.base}/{mensaje.media_id}", headers=self._auth)
                url = r.json().get("url") if r.status_code == 200 else None
            if not url or not url_media_permitida(url):
                return None
            headers = self._auth if mensaje.media_id else {}
            async with self.cliente.stream("GET", url, headers=headers) as r:
                if r.status_code != 200:
                    return None
                datos = bytearray()
                async for parte in r.aiter_bytes():
                    datos.extend(parte)
                    if len(datos) > MAX_BYTES_FOTO:
                        return None
                return bytes(datos)
        except (httpx.HTTPError, ValueError) as error:
            logger.warning("No se pudo bajar la foto de %s: %s", mensaje.canal, type(error).__name__)
            return None
