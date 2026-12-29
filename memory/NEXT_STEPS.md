# MERCHLY AI NEXT STEPS

Última actualización: 2026-12-16 (reescrito: la versión anterior describía el proyecto de agosto).

## Prioridad actual

Llegar a una **beta cerrada pública**. El código está listo y verificado (564 tests en verde con Postgres y Redis reales). Lo que falta son decisiones de Daniel, cuentas externas y trabajo operativo.

---

## A. Decisiones que le tocan a Daniel

1. **Licencia.** El repositorio no tiene `LICENSE` (archivo vacío). Elegir entre propietaria ("todos los derechos reservados") o una abierta. Hasta entonces, no abrir el repositorio.
2. **Estilo de código.** Hoy `black` reformatearía 146 de 176 archivos y `ruff` completo da 1.902 avisos (el CI solo exige las reglas S y F). Elegir: (a) un único commit de formato con black + isort + ruff --fix, o (b) relajar la configuración a lo que realmente se exige.
3. **2FA obligatorio para administradores.** Decidir si es obligatorio o opcional en la beta.
4. **Fase 7 adelantada.** El producto ya es multi-negocio con planes. El roadmap exige una decisión explícita del CEO: registrarla (DEC-043).
5. **Versión única.** Se propone `1.5.0-beta` para todo (backend `app_version`, frontend `package.json`, docs). Hoy: backend 0.2.0, frontend 0.1.0.
6. **Pasarela de pagos, montos de los planes y premio de referidos.** Sin esto no hay cobro.
7. **Visto bueno del CTO** a DEC-032 a DEC-042 (todas figuran como pendientes).

## B. Cuentas y operación (requieren a una persona)

- Rotar la contraseña del admin (se expuso en un chat): `docker compose exec backend python -m scripts.seed_admin --rotar`.
- GitHub: subir el repositorio, activar secret scanning, push protection y branch protection, y **confirmar que el CI corre en verde** (nunca corrió).
- Hosting y dominio; Cloudflare (WAF, SSL strict, origen cerrado).
- Backups a un bucket externo y probar la restauración (`ops/`).
- Monitoreo (UptimeRobot o Better Stack, Sentry) y topes de gasto en OpenAI y Gemini.
- **Meta:** app verificada, permisos `whatsapp_business_messaging`, `pages_messaging`, `instagram_manage_messages`; cargar `META_APP_SECRET` y `META_VERIFY_TOKEN` en Render.
- **Yango Bolivia:** credenciales y confirmar la URL de la API.
- Clave de OpenAI, Resend (email), número de WhatsApp de soporte, Client ID de Google (probar con cuenta real).
- Abogado: términos y privacidad (hoy son borradores).

## C. Trabajo de código pendiente

1. Integrar la pasarela de pagos (depende de A6).
2. Prueba de carga (k6) cuando exista hosting.
3. Cola persistente para los webhooks de Meta (hoy `asyncio.create_task`: un mensaje aceptado puede perderse si el proceso se reinicia). Aceptable para beta.
4. Autoalojar las fuentes Geist (`next/font/local`): el build hoy depende de Google Fonts.
5. Documentar el frontend (`docs/005-Frontend` está vacío) y los volúmenes vacíos 008, 009, 011, 012, 014 a 020.
6. Confirmar qué muestra la pantalla `/automatizacion`: no hay ningún flujo n8n implementado.
7. Avisos menores: `Image.getdata()` en `services/huella.py` (se elimina en Pillow 14) y corrutinas "never awaited" en algunos tests de seguridad.

---

## Ya resuelto (no repetir)

- Implementación de 013-Seguridad (multi-tenancy, RLS, JWT, 2FA, auditoría): DEC-031, DEC-032, DEC-040.
- Proveedor real de OpenAI para Marketing (DEC-033).
- Agente de Atención al Cliente y sub-agentes (DEC-039, DEC-042).
- `render.yaml` con las variables de Meta, Yango y tipo de cambio, `SECURITY.md`, regex de `seguridad_llm.py` y sincronización de documentación (2026-12-16).
