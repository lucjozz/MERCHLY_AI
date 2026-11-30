"""Canales de Meta: WhatsApp, Messenger e Instagram (docs/007-Agentes/09, sección 3.1)."""

import hashlib
import hmac
import io
import json
import time
from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.core.config import get_settings
from app.main import app
from app.services.canales.meta import CanalError, Enviador, MensajeEntrante, leer_webhook, url_media_permitida

SECRETO = "secreto-de-la-app-de-meta"


def _wa(texto="hola", tipo="text", ts=None, **extra) -> dict:
    mensaje = {"from": "59170000000", "id": "wamid.1", "timestamp": str(ts or int(time.time())), "type": tipo}
    mensaje |= {"text": {"body": texto}} if tipo == "text" else extra
    return {"object": "whatsapp_business_account", "entry": [{"changes": [{"value": {
        "metadata": {"phone_number_id": "1234567890"}, "contacts": [{"wa_id": "59170000000", "profile": {"name": "Ana"}}],
        "messages": [mensaje],
    }}]}]}


def test_lee_whatsapp_texto_foto_y_ubicacion() -> None:
    [m] = leer_webhook(_wa("¿tenés taladros?"))
    assert (m.canal, m.identificador, m.contacto, m.nombre, m.texto) == (
        "whatsapp", "1234567890", "59170000000", "Ana", "¿tenés taladros?")
    [f] = leer_webhook(_wa(tipo="image", image={"id": "media-9", "caption": "esto"}))
    assert f.media_id == "media-9" and f.texto == "esto"
    [u] = leer_webhook(_wa(tipo="location", location={"latitude": -17.78, "longitude": -63.18}))
    assert u.ubicacion == (-17.78, -63.18)
    assert leer_webhook(_wa(tipo="audio", audio={"id": "x"})) == []  # audios no se procesan


def test_lee_messenger_e_instagram_sin_ecos() -> None:
    cuerpo = {"object": "page", "entry": [{"id": "PAGE1", "messaging": [
        {"sender": {"id": "PSID1"}, "timestamp": 1_700_000_000_000, "message": {"mid": "m1", "text": "hola"}},
        {"sender": {"id": "PAGE1"}, "timestamp": 1_700_000_000_000, "message": {"mid": "m2", "text": "eco", "is_echo": True}},
    ]}]}
    [m] = leer_webhook(cuerpo)
    assert (m.canal, m.identificador, m.contacto, m.marca_tiempo) == ("messenger", "PAGE1", "PSID1", 1_700_000_000)
    cuerpo["object"] = "instagram"
    assert leer_webhook(cuerpo)[0].canal == "instagram"
    assert leer_webhook({"object": "otra", "entry": [{}]}) == []
    assert leer_webhook({}) == []


def test_fotos_solo_de_dominios_de_meta() -> None:
    assert url_media_permitida("https://scontent.xx.fbcdn.net/v/t1/foto.jpg")
    assert url_media_permitida("https://lookaside.fbsbx.com/whatsapp_business/attachments/?mid=1")
    for mala in ("http://scontent.fbcdn.net/x", "https://fbcdn.net.atacante.com/x", "https://169.254.169.254/latest",
                 "https://localhost/x", "file:///etc/passwd", "https://evilfbcdn.net/x"):
        assert not url_media_permitida(mala), mala


def _cliente_meta(registro: list) -> httpx.AsyncClient:
    def manejar(pedido: httpx.Request) -> httpx.Response:
        registro.append(pedido)
        if "fallar" in pedido.url.path:
            return httpx.Response(400, json={"error": {"code": 131047, "message": "fuera de las 24 h: +591 7000"}})
        if pedido.url.path.endswith("/media"):
            return httpx.Response(200, json={"id": "media-subida"})
        if pedido.url.path.endswith("/message_attachments"):
            return httpx.Response(200, json={"attachment_id": "adj-1"})
        if pedido.url.path.endswith("/media-9"):
            return httpx.Response(200, json={"url": "https://lookaside.fbsbx.com/foto"})
        if pedido.url.host == "lookaside.fbsbx.com":
            return httpx.Response(200, content=b"bytes-de-la-foto")
        return httpx.Response(200, json={"messages": [{"id": "ok"}]})
    return httpx.AsyncClient(transport=httpx.MockTransport(manejar))


def _webp() -> bytes:
    s = io.BytesIO()
    Image.new("RGB", (20, 20), "red").save(s, "WEBP")
    return s.getvalue()


async def test_enviador_whatsapp_texto_imagen_y_descarga() -> None:
    registro: list[httpx.Request] = []
    e = Enviador("whatsapp", "1234567890", "TOKEN-NEGOCIO", _cliente_meta(registro))
    await e.enviar_texto("59170000000", "Hola Ana")
    cuerpo = json.loads(registro[0].content)
    assert registro[0].url.path.endswith("/1234567890/messages") and cuerpo["text"]["body"] == "Hola Ana"
    assert registro[0].headers["authorization"] == "Bearer TOKEN-NEGOCIO"
    await e.enviar_imagen("59170000000", _webp())  # sube JPEG (WhatsApp no acepta WebP) y lo manda por id
    assert b"image/jpeg" in registro[1].content and json.loads(registro[2].content)["image"]["id"] == "media-subida"
    foto = await e.bajar_foto(MensajeEntrante("whatsapp", "1234567890", "5917", "m", 0, media_id="media-9"))
    assert foto == b"bytes-de-la-foto"


async def test_enviador_messenger_y_error_sin_datos_del_comprador() -> None:
    registro: list[httpx.Request] = []
    e = Enviador("messenger", "PAGE1", "TOKEN", _cliente_meta(registro))
    await e.enviar_texto("PSID1", "Hola")
    assert registro[0].url.path.endswith("/me/messages") and json.loads(registro[0].content)["recipient"]["id"] == "PSID1"
    await e.enviar_imagen("PSID1", _webp())
    assert json.loads(registro[2].content)["message"]["attachment"]["payload"]["attachment_id"] == "adj-1"
    e.canal, e.identificador = "whatsapp", "fallar"
    with pytest.raises(CanalError) as error:
        await e.enviar_texto("5917", "x")
    assert "131047" in str(error.value) and "+591" not in str(error.value)  # el código sí, el texto de Meta no
    sin_url = await e.bajar_foto(MensajeEntrante("messenger", "P", "S", "m", 0, media_url="https://evil.com/x.jpg"))
    assert sin_url is None


def _firmar(cuerpo: bytes) -> str:
    return "sha256=" + hmac.new(SECRETO.encode(), cuerpo, hashlib.sha256).hexdigest()


@pytest.fixture
def cliente(monkeypatch):
    monkeypatch.setattr(get_settings(), "meta_app_secret", SECRETO)
    monkeypatch.setattr(get_settings(), "meta_verify_token", "token-de-verificacion")
    return TestClient(app)


async def _nada(*args, **kwargs) -> None:
    return None


def test_webhook_sin_firma_o_con_firma_mala_401(cliente) -> None:
    cuerpo = json.dumps(_wa()).encode()
    with patch("app.api.canales.entrantes.procesar", side_effect=_nada) as procesar:
        assert cliente.post("/webhooks/meta", content=cuerpo).status_code == 401
        assert cliente.post("/webhooks/meta", content=cuerpo, headers={"X-Hub-Signature-256": "sha256=00"}).status_code == 401
        otro = cuerpo.replace(b"hola", b"HOLA")  # cuerpo alterado con la firma del original
        assert cliente.post("/webhooks/meta", content=otro, headers={"X-Hub-Signature-256": _firmar(cuerpo)}).status_code == 401
        procesar.assert_not_called()


def test_webhook_firmado_procesa_una_vez_y_descarta_viejos(cliente) -> None:
    cuerpo = json.dumps(_wa()).encode()
    with patch("app.api.canales.entrantes.procesar", side_effect=_nada) as procesar:
        for _ in range(2):  # Meta reintenta: el segundo es repetido
            r = cliente.post("/webhooks/meta", content=cuerpo, headers={"X-Hub-Signature-256": _firmar(cuerpo)})
            assert r.status_code == 200
        assert procesar.call_count == 1
        viejo = json.dumps(_wa(ts=int(time.time()) - 3 * 86400)).replace("wamid.1", "wamid.2").encode()
        cliente.post("/webhooks/meta", content=viejo, headers={"X-Hub-Signature-256": _firmar(viejo)})
        assert procesar.call_count == 1  # un webhook capturado y re-enviado días después no entra


def test_webhook_sin_secreto_configurado_falla_cerrado(cliente, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "meta_app_secret", None)
    cuerpo = b"{}"
    assert cliente.post("/webhooks/meta", content=cuerpo, headers={"X-Hub-Signature-256": _firmar(cuerpo)}).status_code == 401


def test_suscripcion_del_webhook(cliente) -> None:
    params = {"hub.mode": "subscribe", "hub.verify_token": "token-de-verificacion", "hub.challenge": "123"}
    ok = cliente.get("/webhooks/meta", params=params)
    assert ok.status_code == 200 and ok.text == "123"
    assert cliente.get("/webhooks/meta", params=params | {"hub.verify_token": "otro"}).status_code == 403


def test_conectar_canal_exige_sesion_rol_y_reverificacion() -> None:
    from app.core.dependencias import obtener_usuario_autenticado
    from app.tests.conftest import override_usuario_autenticado

    c = TestClient(app)
    datos = {"canal": "whatsapp", "identificador": "1234567890", "token": "EAAG-token-largo-de-meta"}
    assert c.post("/canales", json=datos).status_code == 401
    app.dependency_overrides[obtener_usuario_autenticado] = override_usuario_autenticado("usuario_operativo")
    try:
        assert c.post("/canales", json=datos).status_code == 403
        app.dependency_overrides[obtener_usuario_autenticado] = override_usuario_autenticado("admin_principal")
        r = c.post("/canales", json=datos)
        assert r.status_code == 403 and "Confirmá" in r.json()["detail"]  # pide re-verificación
    finally:
        app.dependency_overrides.pop(obtener_usuario_autenticado, None)


async def test_solo_se_conecta_una_cuenta_que_el_token_controla() -> None:
    from app.services.canales.meta import verificar_propiedad

    def meta(pedido: httpx.Request) -> httpx.Response:
        token = pedido.headers["authorization"].removeprefix("Bearer ")
        if token == "TOKEN-DUENO" and pedido.url.path.endswith(("/1234567890", "/me")):
            return httpx.Response(200, json={"id": "1234567890"})
        return httpx.Response(400, json={"error": {"code": 100}})
    cliente = httpx.AsyncClient(transport=httpx.MockTransport(meta))
    assert await verificar_propiedad("whatsapp", "1234567890", "TOKEN-DUENO", cliente)
    assert not await verificar_propiedad("whatsapp", "1234567890", "TOKEN-DE-OTRO", cliente)  # robar el número ajeno
    assert await verificar_propiedad("messenger", "1234567890", "TOKEN-DUENO", cliente)
    assert not await verificar_propiedad("messenger", "999", "TOKEN-DUENO", cliente)  # token de otra página
    assert not await verificar_propiedad("whatsapp", "../me/accounts", "TOKEN-DUENO", cliente)  # sin rutas raras


async def test_media_id_manipulado_no_sale_hacia_meta() -> None:
    registro: list = []
    e = Enviador("whatsapp", "1", "T", _cliente_meta(registro))
    assert await e.bajar_foto(MensajeEntrante("whatsapp", "1", "5", "m", 0, media_id="../1234/messages?x=1")) is None
    assert registro == []


def test_marca_de_tiempo_rota_no_tumba_el_webhook() -> None:
    cuerpo = _wa()
    cuerpo["entry"][0]["changes"][0]["value"]["messages"][0]["timestamp"] = "no-es-numero"
    [m] = leer_webhook(cuerpo)
    assert m.marca_tiempo == 0  # después es_reciente() lo descarta
