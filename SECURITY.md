# Política de seguridad

## Cómo reportar una vulnerabilidad

**No abras un issue público.** Usá el reporte privado de GitHub:
*Security → Report a vulnerability* en este repositorio.

Incluí, si podés: qué encontraste, cómo reproducirlo, qué impacto tiene y qué versión o commit probaste.

## Qué esperar

* Confirmación de recepción en 72 horas.
* Una primera evaluación en 7 días.
* Aviso cuando esté corregido. Pedimos que no publiques el hallazgo hasta entonces.

## Alcance

Dentro del alcance: el backend, el frontend (incluido el BFF), las migraciones y la configuración de despliegue de este repositorio.

Fuera del alcance: servicios de terceros (Meta, Google, OpenAI, Render, Cloudflare), ataques de denegación de servicio por volumen y pruebas contra datos de otros negocios que no sean tuyos.

## Qué ya está cubierto

El diseño de seguridad (aislamiento entre negocios con Row-Level Security, sesiones, rate limiting, auditoría, retención de datos y respuesta a incidentes) está documentado en [`docs/013-Seguridad`](docs/013-Seguridad/README.md). El plan de respuesta a incidentes está en `docs/013-Seguridad/07-Plan-de-Respuesta-a-Incidentes.md`.
