"""Sub-agente Catálogo, función 2: catálogo diseñado en PDF e imagen (docs/007-Agentes/08, sección 3.2).

Sin IA para dibujar: plantillas propias, así nunca aparecen precios o textos mal
escritos dentro de la imagen. Todo con Pillow; las fuentes (Bitstream Vera, con
tildes y ñ) vienen dentro del paquete ``reportlab``.

Único por negocio: la paleta y la plantilla salen del id de la organización, así
dos negocios con los mismos productos no reciben el mismo catálogo.
"""

import hashlib
import io
import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import lru_cache

import reportlab
from PIL import Image, ImageDraw, ImageFont, ImageOps

FORMATOS = {"pdf", "historia", "post"}
MAX_PRODUCTOS = {"pdf": 60, "historia": 6, "post": 4}
TAMANOS = {"historia": (1080, 1920), "post": (1080, 1080), "pdf": (1240, 1754)}  # A4 a 150 dpi
POR_PAGINA_PDF = 6

# (fondo, principal, texto sobre principal, acento)
PALETAS = [
    ("#FFF8F0", "#1F3A5F", "#FFFFFF", "#F4A259"),
    ("#F5F7F2", "#2D6A4F", "#FFFFFF", "#E9C46A"),
    ("#FDF2F4", "#9D174D", "#FFFFFF", "#F9A8D4"),
    ("#F3F4F8", "#312E81", "#FFFFFF", "#22D3EE"),
    ("#FFFBEB", "#92400E", "#FFFFFF", "#FCD34D"),
    ("#F0FDFA", "#115E59", "#FFFFFF", "#FB7185"),
    ("#111827", "#F59E0B", "#111827", "#F9FAFB"),
    ("#FAFAF9", "#B91C1C", "#FFFFFF", "#1C1917"),
]
SIMBOLOS = {"BOB": "Bs", "USD": "US$", "PEN": "S/", "ARS": "$", "MXN": "$", "CLP": "$", "COP": "$", "PYG": "₲"}


@dataclass
class ProductoCatalogo:
    nombre: str
    precio: Decimal | None
    descripcion: str | None
    foto: bytes | None  # WebP ya re-codificado (viene del inventario)
    agotado: bool = False
    imagen: Image.Image | None = None  # la foto ya decodificada y achicada (la llena _decodificar_fotos)


@dataclass
class Negocio:
    id: uuid.UUID
    nombre: str
    rubro: str | None
    moneda: str


@lru_cache(maxsize=16)
def _fuente(tamano: int, negrita: bool = False) -> ImageFont.FreeTypeFont:
    carpeta = os.path.join(os.path.dirname(reportlab.__file__), "fonts")
    return ImageFont.truetype(os.path.join(carpeta, "VeraBd.ttf" if negrita else "Vera.ttf"), tamano)


def _estilo(negocio_id: uuid.UUID) -> tuple[tuple[str, str, str, str], int]:
    h = hashlib.sha256(negocio_id.bytes).digest()
    return PALETAS[h[0] % len(PALETAS)], h[1] % 2  # paleta, plantilla (0 = tarjetas, 1 = franjas)


def formatear_precio(valor: Decimal | None, moneda: str) -> str:
    if valor is None:
        return "Consultar precio"
    entero = int(Decimal(valor).quantize(Decimal("1")))
    return f"{SIMBOLOS.get(moneda, moneda)} {entero:,}".replace(",", ".")


def _cortar(draw: ImageDraw.ImageDraw, texto: str, fuente, ancho: int, lineas: int) -> list[str]:
    """Parte el texto en renglones que entran en ``ancho``; el último lleva "…" si sobra."""
    palabras, salida, actual = texto.split(), [], ""
    for palabra in palabras:
        prueba = f"{actual} {palabra}".strip()
        if draw.textlength(prueba, font=fuente) <= ancho:
            actual = prueba
            continue
        if actual:
            salida.append(actual)
        actual = palabra
        if len(salida) == lineas:
            break
    if actual and len(salida) < lineas:
        salida.append(actual)
    usadas = sum(len(s.split()) for s in salida)
    if usadas < len(palabras) and salida:
        ultima = salida[-1]
        while ultima and draw.textlength(ultima + "…", font=fuente) > ancho:
            ultima = ultima[:-1]
        salida[-1] = ultima.rstrip() + "…"
    return salida


LADO_FOTO = 600  # más de lo que ocupa cada tarjeta: decodificar a tamaño completo era el 95 % del tiempo


def _abrir_foto(datos: bytes | None) -> Image.Image | None:
    if not datos:
        return None
    try:
        with Image.open(io.BytesIO(datos)) as im:
            im.draft("RGB", (LADO_FOTO, LADO_FOTO))
            chica = im.convert("RGB")
            chica.thumbnail((LADO_FOTO, LADO_FOTO))
            return chica
    except Exception:  # noqa: BLE001, S110 — una foto rota no tumba el catálogo
        return None


def _decodificar_fotos(productos: list[ProductoCatalogo]) -> None:
    """Decodifica las fotos en paralelo (el decodificador libera el GIL)."""
    with ThreadPoolExecutor(max_workers=4) as hilos:
        for p, imagen in zip(productos, hilos.map(lambda x: _abrir_foto(x.foto), productos), strict=True):
            p.imagen = imagen


def _foto(datos: bytes | None, ancho: int, alto: int, fondo: str, inicial: str, imagen: Image.Image | None = None) -> Image.Image:
    if imagen is not None:
        return ImageOps.fit(imagen, (ancho, alto), Image.Resampling.LANCZOS)
    if datos:
        try:
            with Image.open(io.BytesIO(datos)) as im:
                return ImageOps.fit(im.convert("RGB"), (ancho, alto), Image.Resampling.LANCZOS)
        except Exception:  # noqa: BLE001, S110 — una foto rota no tumba el catálogo
            pass
    lienzo = Image.new("RGB", (ancho, alto), fondo)
    d = ImageDraw.Draw(lienzo)
    f = _fuente(max(24, alto // 3), True)
    d.text((ancho / 2, alto / 2), (inicial or "?").upper(), font=f, fill="#FFFFFF", anchor="mm")
    return lienzo


def _tarjeta(lienzo: Image.Image, caja: tuple[int, int, int, int], p: ProductoCatalogo, paleta, moneda: str,
             plantilla: int, con_descripcion: bool) -> None:
    fondo, principal, sobre_principal, acento = paleta
    x0, y0, x1, y1 = caja
    ancho, alto = x1 - x0, y1 - y0
    d = ImageDraw.Draw(lienzo)
    oscuro = fondo.upper() == "#111827"
    tarjeta = "#1F2937" if oscuro else "#FFFFFF"
    texto = "#F9FAFB" if oscuro else "#111827"
    gris = "#9CA3AF" if oscuro else "#6B7280"
    d.rounded_rectangle(caja, radius=28, fill=tarjeta)
    margen = max(18, ancho // 18)
    base = min(ancho, int(alto * 1.1))  # tarjetas bajas (post) usan letra más chica y dejan lugar a la foto
    f_nombre = _fuente(max(18, base // 16), True)
    f_desc = _fuente(max(15, base // 25))
    f_precio = _fuente(max(20, base // 14), True)
    alto_precio = int(f_precio.size * 1.6)
    paso_nombre, paso_desc = int(f_nombre.size * 1.25), int(f_desc.size * 1.3)
    # El bloque de texto se reserva primero; la foto ocupa lo que sobra (así el precio nunca pisa el nombre).
    bloque = margen + 2 * paso_nombre + (2 * paso_desc if con_descripcion else 0) + margen // 2 + alto_precio + margen
    alto_foto = max(alto // 3, alto - bloque)
    foto = _foto(None if p.imagen is not None else p.foto, ancho, alto_foto, principal, p.nombre[:1], p.imagen)
    mascara = Image.new("L", (ancho, alto_foto), 0)
    ImageDraw.Draw(mascara).rounded_rectangle((0, 0, ancho, alto_foto + 28), radius=28, fill=255)
    lienzo.paste(foto, (x0, y0), mascara)
    y = y0 + alto_foto + margen
    for linea in _cortar(d, p.nombre, f_nombre, ancho - 2 * margen, 2):
        d.text((x0 + margen, y), linea, font=f_nombre, fill=texto)
        y += paso_nombre
    if con_descripcion and p.descripcion:
        for linea in _cortar(d, p.descripcion, f_desc, ancho - 2 * margen, 2):
            d.text((x0 + margen, y), linea, font=f_desc, fill=gris)
            y += paso_desc
    precio = "Agotado" if p.agotado else formatear_precio(p.precio, moneda)
    yp = y1 - margen - alto_precio
    if plantilla == 0:
        ancho_precio = int(d.textlength(precio, font=f_precio)) + 2 * margen
        d.rounded_rectangle((x0 + margen, yp, x0 + margen + ancho_precio, yp + alto_precio), radius=alto_precio // 2,
                            fill=gris if p.agotado else principal)
        d.text((x0 + 2 * margen, yp + alto_precio / 2), precio, font=f_precio, fill=sobre_principal, anchor="lm")
    else:
        d.rectangle((x0 + margen, yp + alto_precio - 6, x0 + margen + 60, yp + alto_precio - 2), fill=acento)
        d.text((x0 + margen, yp + alto_precio / 2 - 4), precio, font=f_precio, fill=gris if p.agotado else principal,
               anchor="lm")


def _encabezado(lienzo: Image.Image, negocio: Negocio, paleta, alto: int, subtitulo: str) -> None:
    fondo, principal, sobre_principal, acento = paleta
    ancho = lienzo.width
    d = ImageDraw.Draw(lienzo)
    d.rectangle((0, 0, ancho, alto), fill=principal)
    d.ellipse((ancho - alto * 0.9, -alto * 0.4, ancho + alto * 0.4, alto * 0.9), fill=acento)
    f_titulo = _fuente(max(32, int(alto * 0.25)), True)
    f_sub = _fuente(max(20, int(alto * 0.1)))
    lineas = _cortar(d, negocio.nombre, f_titulo, int(ancho * 0.72), 2)
    # Centrado vertical: título (1 o 2 renglones) + subtítulo, siempre dentro de la franja.
    total = len(lineas) * f_titulo.size * 1.15 + f_sub.size * 1.6
    y = (alto - total) / 2
    for linea in lineas:
        d.text((ancho * 0.07, y), linea, font=f_titulo, fill=sobre_principal)
        y += f_titulo.size * 1.15
    d.text((ancho * 0.07, y + f_sub.size * 0.4), subtitulo, font=f_sub, fill=sobre_principal)


def _pie(lienzo: Image.Image, texto: str, paleta) -> None:
    fondo, principal, _, _ = paleta
    d = ImageDraw.Draw(lienzo)
    f = _fuente(max(18, lienzo.width // 50))
    color = "#9CA3AF" if fondo.upper() == "#111827" else "#6B7280"
    d.text((lienzo.width / 2, lienzo.height - lienzo.width * 0.04), texto, font=f, fill=color, anchor="mm")


def _grilla(lienzo, productos, negocio, paleta, plantilla, y_inicio, columnas, filas, con_descripcion) -> None:
    ancho, alto = lienzo.size
    margen = int(ancho * 0.05)
    espacio = int(ancho * 0.03)
    alto_util = alto - y_inicio - margen - int(ancho * 0.07)
    ancho_celda = (ancho - 2 * margen - (columnas - 1) * espacio) // columnas
    alto_celda = (alto_util - (filas - 1) * espacio) // filas
    for i, p in enumerate(productos[: columnas * filas]):
        fila, col = divmod(i, columnas)
        x0 = margen + col * (ancho_celda + espacio)
        y0 = y_inicio + fila * (alto_celda + espacio)
        _tarjeta(lienzo, (x0, y0, x0 + ancho_celda, y0 + alto_celda), p, paleta, negocio.moneda, plantilla,
                 con_descripcion)


def renderizar(negocio: Negocio, productos: list[ProductoCatalogo], formato: str, hoy: date | None = None) -> bytes:
    """Devuelve los bytes del PDF o del PNG. ``productos`` ya viene filtrado y ordenado."""
    if formato not in FORMATOS:
        raise ValueError("formato inválido")
    paleta, plantilla = _estilo(negocio.id)
    hoy = hoy or date.today()
    productos = productos[: MAX_PRODUCTOS[formato]]
    _decodificar_fotos(productos)
    ancho, alto = TAMANOS[formato]
    pie = f"Precios sujetos a disponibilidad · {hoy.strftime('%d/%m/%Y')}"

    if formato in {"historia", "post"}:
        lienzo = Image.new("RGB", (ancho, alto), paleta[0])
        alto_cab = int(alto * (0.17 if formato == "historia" else 0.2))
        _encabezado(lienzo, negocio, paleta, alto_cab, "Catálogo" + (f" · {negocio.rubro}" if negocio.rubro else ""))
        filas = 3 if formato == "historia" else 2
        _grilla(lienzo, productos, negocio, paleta, plantilla, alto_cab + int(ancho * 0.05), 2, filas, False)
        _pie(lienzo, pie, paleta)
        salida = io.BytesIO()
        lienzo.save(salida, "PNG", optimize=True)
        return salida.getvalue()

    paginas = paginas_pdf(negocio, productos, paleta, plantilla, hoy, pie)
    salida = io.BytesIO()
    paginas[0].save(salida, "PDF", save_all=True, append_images=paginas[1:], resolution=150.0,
                    title=f"Catálogo {negocio.nombre}"[:120], author=negocio.nombre[:120])
    return salida.getvalue()


def paginas_pdf(negocio, productos, paleta, plantilla, hoy, pie) -> list[Image.Image]:
    ancho, alto = TAMANOS["pdf"]
    paginas: list[Image.Image] = []
    portada = Image.new("RGB", (ancho, alto), paleta[1])
    d = ImageDraw.Draw(portada)
    d.ellipse((ancho * 0.45, -alto * 0.1, ancho * 1.3, alto * 0.45), fill=paleta[3])
    f_t = _fuente(110, True)
    y = alto * 0.48
    for linea in _cortar(d, negocio.nombre, f_t, int(ancho * 0.84), 3):
        d.text((ancho * 0.08, y), linea, font=f_t, fill=paleta[2])
        y += 130
    d.text((ancho * 0.08, y + 20), "Catálogo de productos", font=_fuente(48), fill=paleta[2])
    if negocio.rubro:
        d.text((ancho * 0.08, y + 90), negocio.rubro[:60], font=_fuente(36), fill=paleta[2])
    d.text((ancho * 0.08, alto * 0.92), f"{len(productos)} productos · {hoy.strftime('%d/%m/%Y')}", font=_fuente(32),
           fill=paleta[2])
    paginas.append(portada)
    for n in range(0, max(len(productos), 1), POR_PAGINA_PDF):
        pagina = Image.new("RGB", (ancho, alto), paleta[0])
        _encabezado(pagina, negocio, paleta, int(alto * 0.1), "Catálogo")
        _grilla(pagina, productos[n : n + POR_PAGINA_PDF], negocio, paleta, plantilla, int(alto * 0.12), 2, 3, True)
        _pie(pagina, f"{pie} · Página {n // POR_PAGINA_PDF + 2}", paleta)
        paginas.append(pagina)
        if not productos:
            break
    return paginas
