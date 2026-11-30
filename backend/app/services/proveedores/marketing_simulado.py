"""Proveedor de marketing provisional (sin integración real con ChatGPT).

**Este proveedor es un placeholder.** Devuelve contenido sintético pero
estructuralmente válido, marcado explícitamente como simulado en
``advertencias``, para que el resto del sistema (validación, orquestación,
API) pueda construirse y probarse de punta a punta antes de integrar el
proveedor real (ChatGPT, ver ``docs/100-Organizacion/06-Agentes-IA.md``).
Mismo criterio ya usado en ``app/services/proveedores/simulado.py`` para
el Agente Investigador de Producto.

No usar en decisiones de negocio reales — ver
``docs/007-Agentes/04-Registro-de-Agentes.md`` para el seguimiento de
este pendiente.
"""

from app.models.producto_candidato import ProductoCandidato
from app.schemas.marketing import IDIOMAS_ORIGINARIOS, CanalMarketing, CopyVariante, MarketingInput
from app.services.proveedores.marketing_base import (
    ProveedorMarketing,
    ResultadoProveedorMarketing,
)


def _variante(canal: CanalMarketing, nombre: str) -> CopyVariante:
    """Copy simulado que respeta el largo y la estructura de cada formato."""
    if canal == CanalMarketing.ESTADO_WHATSAPP:
        return CopyVariante(titulo=f"[Simulado] {nombre}"[:150], cuerpo=f"¡Llegó {nombre}! Escribinos y pedí el tuyo."[:140])
    if canal == CanalMarketing.REEL:
        return CopyVariante(
            titulo=f"[Simulado] ¿Todavía no tenés {nombre}?"[:150],
            cuerpo=f"1. Gancho (0-3 s): el problema.\n2. {nombre} en uso (3-15 s).\n3. Precio y cómo pedirlo (15-25 s).\nTexto en pantalla: «Pedilo hoy»."[:1500],
        )
    if canal == CanalMarketing.MARKETPLACE:
        return CopyVariante(
            titulo=f"[Simulado] {nombre} nuevo"[:100],
            cuerpo=f"{nombre}. Estado: nuevo. Entrega a domicilio o en el local. Pago por QR o efectivo."[:1500],
        )
    return CopyVariante(
        titulo=f"[Simulado] {nombre} — {canal.value}"[:150],
        cuerpo=f"Copy simulado para {nombre} en {canal.value}. No usar en publicaciones reales.",
    )


class ProveedorMarketingSimulado(ProveedorMarketing):
    """Proveedor determinístico usado hasta que exista integración real."""

    async def generar_campana(
        self, entrada: MarketingInput, productos: list[ProductoCandidato]
    ) -> ResultadoProveedorMarketing:
        """Devuelve contenido sintético, claramente marcado como tal.

        Args:
            entrada: solicitud validada, con productos ya verificados.
            productos: filas reales de los productos referenciados.

        Returns:
            ResultadoProveedorMarketing: contenido simulado.
        """
        nombres = ", ".join(producto.nombre_producto for producto in productos)

        angulos = [
            f"Angulo simulado para {nombres} (tono: {entrada.tono.value})",
        ]

        copy_por_canal: dict[CanalMarketing, list[CopyVariante]] = {
            canal: [_variante(canal, producto.nombre_producto) for producto in productos]
            for canal in entrada.canales_objetivo
        }

        advertencias = [
            "Resultado generado por el proveedor simulado "
            "(ProveedorMarketingSimulado); no usar en campañas reales."
        ]
        if entrada.idioma_destino in IDIOMAS_ORIGINARIOS:
            advertencias.append(
                f"Texto en {IDIOMAS_ORIGINARIOS[entrada.idioma_destino]}: revisalo con un hablante nativo antes de publicarlo."
            )
        productos_sin_evidencia = [
            producto.nombre_producto for producto in productos if not producto.fuentes_evidencia
        ]
        if productos_sin_evidencia:
            advertencias.append(
                "Sin evidencia registrada para: " + ", ".join(productos_sin_evidencia)
            )

        return ResultadoProveedorMarketing(
            angulos_de_campana=angulos,
            copy_por_canal=copy_por_canal,
            publico_objetivo_sugerido=f"Público objetivo simulado para: {nombres}",
            advertencias=advertencias,
        )
