# 02-Referencia-de-Endpoints.md

---

title: Referencia de Endpoints
document: 004-02
version: 1.2.0
status: Aprobado (1.0.0) — cambios de 1.1.0 pendientes de visto bueno del CTO (DEC-032)
owner: CTO
last_updated: 2026-12-16
next_review: 2027-03-02
related:

* 01-Arquitectura-del-Backend.md
* ../007-Agentes/03-Agente-Investigador-de-Producto.md
* ../006-BaseDatos/02-Esquema-Fase1.md

---

# Referencia de Endpoints

## Propósito

Catálogo real de los endpoints HTTP que expone el backend hoy.

> **Desde 1.1.0 (013-04 / DEC-032):** todos los endpoints exigen `Authorization: Bearer <access token>` salvo `/health`, `/health/ready`, `/auth/login`, `/auth/refresh` y `/auth/google`. Sin token → **401** (antes 403). Todo dato está limitado a la **organización** del usuario: un recurso de otra organización responde **404**. Los schemas de entrada rechazan campos extra (**422**). Los 422 no devuelven el valor enviado. Las respuestas llevan `Cache-Control: no-store` y headers de seguridad. `/docs` y `/openapi.json` solo con `EXPONER_DOCS=true`. Los agentes que cuestan dinero tienen cuota por organización (**429** con `Retry-After`).

| Endpoint | Auth | Roles |
|---|---|---|
| `POST /auth/login` | pública | — (429 tras 5 fallos email+IP / 10 email / 20 IP en 15 min; 503 si Redis cae) |
| `POST /auth/refresh` | pública (refresh token) | — |
| `POST /auth/google` | pública (ID token de Google) | — (503 si no hay `GOOGLE_CLIENT_ID`) |
| `POST /auth/logout` | Bearer | todos |
| `POST /auth/cerrar-todas-las-sesiones` | Bearer | todos |
| `GET /auth/me` | Bearer | todos |
| `POST /agentes/investigador-producto` | Bearer | admin, técnico, negocio (cuota 30/h por organización) |
| `POST /agentes/analitica-basica` | Bearer | los 4 |
| `POST /agentes/marketing` | Bearer | admin, técnico, negocio (cuota 60/h por organización) |
| `POST /decisiones` | Bearer | admin, técnico, negocio |
| `GET /decisiones/{id}` | Bearer | los 4 |
| `GET /productos-candidatos` | Bearer | los 4 |
| `GET /productos-candidatos/{id}` | Bearer | los 4 |
| `DELETE /productos-candidatos/{id}` | Bearer | admin, negocio (borrado lógico) |
| `GET /campanas`, `GET /campanas/{id}` | Bearer | los 4 (004-03, DEC-034) |
| `PATCH /campanas/{id}`, `DELETE /campanas/{id}` | Bearer | admin, técnico, negocio |
| `GET /organizacion`, `GET /organizacion/uso` | Bearer | los 4 |
| `PUT /organizacion/perfil` | Bearer | solo admin |
| `GET /usuarios`, `PATCH /usuarios/{id}`, `GET/POST /usuarios/invitaciones`, `DELETE /usuarios/invitaciones/{id}` | Bearer | solo admin (en su organización) |
| `POST /auth/aceptar-invitacion` | pública (token de invitación) | — (límite de intentos por IP) |
| `POST /agentes/marketing` | — | además guarda la campaña en el historial (`metadata.campana_id`) | Se actualiza en el mismo cambio que agrega o modifica un endpoint — no es una API pública versionada todavía (eso corresponde a una decisión futura, cuando exista Fase 7 o consumidores externos reales).

---

# 1. `GET /health`

**Propósito:** liveness — confirma que el proceso está corriendo, sin depender de nada externo.

**Respuesta 200:**

```json
{
  "status": "ok",
  "service": "MERCHLY AI Backend",
  "version": "0.1.0",
  "environment": "local",
  "timestamp": "2026-08-04T12:00:00+00:00"
}
```

No requiere autenticación. No consulta PostgreSQL ni Redis — para eso existe `/health/ready`.

---

# 2. `GET /health/ready`

**Propósito:** readiness — confirma que las dependencias reales (PostgreSQL, Redis) están alcanzables.

**Respuesta 200 (todo bien):**

```json
{
  "status": "ok",
  "database": "ok",
  "redis": "ok",
  "timestamp": "2026-08-04T12:00:00+00:00"
}
```

**Respuesta 200 (alguna dependencia falla — no es un 5xx):**

```json
{
  "status": "degraded",
  "database": "error",
  "redis": "ok",
  "timestamp": "2026-08-04T12:00:00+00:00"
}
```

Este endpoint siempre responde `200`, incluso si `status` es `"degraded"` — el código HTTP indica que el propio endpoint funcionó; el campo `status` indica el resultado del chequeo. Un orquestador (Kubernetes, Docker healthcheck) debe mirar el campo `status`, no solo el código HTTP.

---

# 3. `POST /agentes/investigador-producto`

**Propósito:** ejecuta una investigación de producto con el Agente Investigador de Producto (`007-Agentes/03-...`).

**Request:**

```json
{
  "categoria": "audífonos bluetooth",
  "mercado_objetivo": "MX",
  "presupuesto_max_producto": 50,
  "excluir_marcas": ["MarcaX"],
  "cantidad_resultados": 5
}
```

Solo `categoria` y `mercado_objetivo` son obligatorios. Ver `007-Agentes/03-...`, sección 2, para las reglas de validación completas (código ISO del mercado, categorías prohibidas, truncado de `cantidad_resultados` a 50).

**Respuesta 200:**

```json
{
  "productos": [
    {
      "nombre_producto": "...",
      "categoria": "audífonos bluetooth",
      "precio_estimado_proveedor": 12.5,
      "precio_sugerido_venta": 29.99,
      "nivel_demanda_estimado": "alto",
      "nivel_competencia_estimado": "medio",
      "fuentes_evidencia": ["https://..."],
      "riesgos_identificados": []
    }
  ],
  "metadata": {
    "categoria_consultada": "audífonos bluetooth",
    "mercado_objetivo": "MX",
    "fecha_investigacion": "2026-08-04T12:00:00+00:00",
    "total_productos_evaluados": 5,
    "total_productos_devueltos": 5,
    "confianza": "normal",
    "investigacion_id": "uuid-generado"
  }
}
```

**Respuesta 422:** la entrada no pasó las validaciones del contrato (ej. categoría prohibida, código de mercado inválido). El cuerpo del error sigue el formato estándar de validación de FastAPI/Pydantic.

**Efecto secundario:** si hay productos en la respuesta, quedan persistidos en `productos_candidatos` con `estado = 'candidato'` (`006-BaseDatos/02-Esquema-Fase1.md`). Ningún producto pasa a `en_catalogo` desde este endpoint — eso requiere una acción humana separada, todavía no implementada como endpoint.

**Proveedor usado:** automático — `ProveedorInvestigacionGemini` si `GEMINI_API_KEY` está configurada, si no `ProveedorInvestigacionSimulado` (`004-Backend/03-...`, o directamente `app/api/agentes.py`, función `_obtener_proveedor`).

**Requiere:** que la migración de `productos_candidatos` ya esté aplicada (`docker compose exec backend alembic upgrade head`) — de lo contrario, la persistencia falla con un error de base de datos.

---

# 4. `POST /agentes/analitica-basica`

**Propósito:** genera un reporte agregado de solo lectura sobre `productos_candidatos` (`007-Agentes/05-Agente-Analitica-Basica.md`).

**Request:**

```json
{
  "fecha_desde": "2026-07-06",
  "fecha_hasta": "2026-08-05",
  "categoria": "audífonos bluetooth",
  "mercado_objetivo": "MX",
  "agrupar_por": "categoria"
}
```

Todos los campos son opcionales — sin body (`{}`), usa los defaults del contrato (últimos 30 días, agrupado por categoría, sin filtros de categoría/mercado).

**Respuesta 200:**

```json
{
  "periodo": {"fecha_desde": "2026-07-06", "fecha_hasta": "2026-08-05"},
  "resumen_catalogo": {
    "total_productos_candidatos": 12,
    "agrupado_por": "categoria",
    "grupos": [{"clave": "audífonos bluetooth", "cantidad": 8, "porcentaje_del_total": 66.67}]
  },
  "tasa_conversion_catalogo": {
    "candidato": 9, "en_catalogo": 2, "descartado": 1,
    "tasa_candidato_a_en_catalogo": 0.1667
  },
  "actividad_agente_investigador": {
    "total_investigaciones": 3,
    "promedio_productos_por_investigacion": 4.0,
    "categorias_mas_investigadas": ["audífonos bluetooth"]
  },
  "metadata": {"fecha_generacion_reporte": "...", "filtros_aplicados": {"...": "..."}}
}
```

Un catálogo sin resultados en el rango pedido devuelve `200` con totales en cero — nunca es un error (contrato, sección 8).

**Respuesta 422:** `fecha_desde` posterior a `fecha_hasta`, rango mayor a 365 días, `mercado_objetivo` inválido, o `agrupar_por` fuera del enum permitido.

**Efecto secundario:** ninguno — es de solo lectura (Nivel de permiso 0). Nunca escribe en `productos_candidatos` ni en ninguna otra tabla.

**Nota de implementación:** la agregación se hace en Python sobre las filas ya filtradas por SQL, no con `GROUP BY`. Es la opción más simple mientras el catálogo es pequeño; revisar si el volumen crece (ver `backend/app/services/agente_analitica_basica.py`).

---

# 5. `POST /agentes/marketing`

**Propósito:** genera una propuesta de campaña publicitaria para productos ya aprobados en catálogo (`007-Agentes/06-Agente-de-Marketing.md`).

**Request:**

```json
{
  "productos_candidato_ids": ["uuid"],
  "canales_objetivo": ["email", "redes_sociales"],
  "idioma_destino": "es",
  "tono": "entusiasta",
  "presupuesto_mensual_referencia": 500
}
```

Solo `productos_candidato_ids`, `canales_objetivo` e `idioma_destino` son obligatorios. Cada producto debe existir y estar en `estado = 'en_catalogo'` — de lo contrario, `422`.

**Respuesta 200:**

```json
{
  "productos_candidato_ids": ["uuid"],
  "angulos_de_campana": ["..."],
  "copy_por_canal": {"email": [{"titulo": "...", "cuerpo": "..."}]},
  "publico_objetivo_sugerido": "...",
  "distribucion_presupuesto_sugerida": {"email": 0.5, "redes_sociales": 0.5},
  "advertencias": [],
  "metadata": {"idioma_destino": "es", "tono": "entusiasta", "fecha_generacion": "...", "campana_id": "uuid"}
}
```

**Respuesta 422:** algún producto no existe, no está en `estado = 'en_catalogo'`, o la entrada no cumple las validaciones del contrato (canales vacíos/duplicados, idioma inválido, más de 10 productos).

**Efecto secundario:** ninguno — no persiste nada (contrato, sección 3). Nunca publica anuncios ni ejecuta gasto real; `distribucion_presupuesto_sugerida` es siempre orientativa.

**Proveedor usado:** hoy siempre `ProveedorMarketingSimulado` — la integración real con ChatGPT todavía no existe (ver `007-Agentes/04-Registro-de-Agentes.md`, "Pendientes Conocidos").

---

# 6. `POST /decisiones`

**Propósito:** registra una decisión humana sobre una entidad del sistema y, si aplica, ejecuta el cambio de estado real correspondiente. Es el mecanismo que resuelve el endpoint que antes figuraba como pendiente en la sección 8 ("cambiar `estado` de un producto candidato") — no como un `PATCH` directo sobre el producto, sino como un registro auditable de por qué se tomó la decisión, del que el cambio de estado es un efecto secundario. Ver DEC-030.

**Request:**

```json
{
  "decision_type": "product_selection",
  "entity_type": "product_candidate",
  "entity_id": "uuid-de-un-producto-candidato",
  "action": "approve",
  "user_id": "lucas",
  "reason": "Buen margen y demanda alta en el mercado objetivo.",
  "context_data": {"margen": 0.35, "demanda": "alta"},
  "evidencias": [
    {
      "source_type": "market_research",
      "source_url": "https://ejemplo.test/informe",
      "source_title": "Informe de mercado",
      "evidence": "Demanda creciente en el segmento durante Q3."
    }
  ]
}
```

Obligatorios: `decision_type`, `entity_type`, `entity_id`, `action`, `user_id`, `reason`. `action` es uno de `approve` / `discard` / `request_review`. `context_data` y `evidencias` son opcionales.

**Respuesta 201:**

```json
{
  "id": "uuid-de-la-decision",
  "decision_type": "product_selection",
  "entity_type": "product_candidate",
  "entity_id": "uuid-de-un-producto-candidato",
  "action": "approve",
  "user_id": "lucas",
  "reason": "Buen margen y demanda alta en el mercado objetivo.",
  "creado_en": "2026-09-02T12:00:00+00:00",
  "context_data": {"margen": 0.35, "demanda": "alta"},
  "evidencias": [{"id": "uuid", "source_type": "market_research", "source_url": "...", "source_title": "...", "evidence": "..."}]
}
```

**Respuesta 404:** `entity_type = "product_candidate"` pero no existe ningún producto con ese `entity_id`.

**Respuesta 422:** `action` fuera del enum permitido, `reason` vacío, u otro campo obligatorio faltante.

**Efecto secundario:** si `entity_type = "product_candidate"`, el producto cambia de estado según la acción — `approve` → `en_catalogo`, `discard` → `descartado`, `request_review` → sin cambio de estado. Además se persiste el registro de la decisión (tabla `decision_records`) y, si se enviaron, su contexto (`decision_context`) y evidencias (`decision_evidence`).

**Límite importante — sin autenticación real:** `user_id` es un campo de texto libre en el body, no un usuario autenticado. Cualquiera con acceso al endpoint puede declarar cualquier `user_id`. Esto es aceptable mientras el sistema lo usa una sola persona (Lucas) desde un entorno controlado, pero es un límite explícito a resolver cuando exista `013-Seguridad` (autenticación/autorización real).

---

# 7. `GET /decisiones/{decision_id}`

**Propósito:** consulta una decisión ya registrada, con su contexto y evidencias incluidos.

**Respuesta 200:** mismo formato que la respuesta 201 de `POST /decisiones`.

**Respuesta 404:** no existe ninguna decisión con ese `decision_id` en la organización del usuario.

---

# 8. `GET /productos-candidatos`

**Propósito:** lista productos candidatos ya persistidos, con filtros y paginación. Resuelve el segundo endpoint que figuraba como pendiente en la sección 8 anterior.

**Query params (todos opcionales):** `pagina` (default 1, mínimo 1), `tamano_pagina` (default 20, entre 1 y 100), `categoria` (máx. 120), `estado` (`candidato` / `en_revision` / `en_catalogo` / `descartado`), `mercado_objetivo` (2 letras).

**Desde 1.1.0:** el listado usa un schema **resumido** (sin `fuentes_evidencia` ni `investigacion_id`) y excluye los productos borrados lógicamente.

**Respuesta 200:**

```json
{
  "productos": [{"id": "uuid", "nombre_producto": "...", "categoria": "...", "estado": "candidato", "...": "..."}],
  "total": 12,
  "pagina": 1,
  "tamano_pagina": 20
}
```

**Respuesta 422:** `estado` fuera del enum permitido, o parámetros de paginación fuera de rango.

**Efecto secundario:** ninguno — solo lectura.

---

# 9. `GET /productos-candidatos/{producto_id}`

**Propósito:** busca un producto candidato específico por su ID.

**Respuesta 200:** el producto, con el mismo formato de objeto que aparece en el listado de la sección 8.

**Respuesta 404:** no existe ningún producto con ese ID (o es de otra organización, o fue borrado).

---

# 10. `DELETE /productos-candidatos/{producto_id}`

**Propósito:** borrado **lógico** (`eliminado_en = now()`): el producto deja de aparecer en todas las consultas, pero sus decisiones históricas no quedan huérfanas.

**Roles:** `admin_principal`, `responsable_negocio`.

**Respuesta 204:** borrado. **404:** no existe / otra organización / ya borrado. **403:** rol sin permiso.

---

# 11. `POST /decisiones` — máquina de estados (1.1.0)

`candidato` →(approve) `en_catalogo` · →(discard) `descartado` · →(request_review) `en_revision`; `en_revision` →(approve) `en_catalogo` · →(discard) `descartado`. Los estados `en_catalogo` y `descartado` son **finales**: cualquier otra acción responde **409 Conflict** y no se registra nada. La fila se bloquea (`SELECT ... FOR UPDATE`): dos envíos simultáneos no pueden decidir los dos. `user_id` y `organizacion_id` salen del token, nunca del body. Topes: `reason` ≤ 2000, `evidencias` ≤ 20, `context_data` ≤ 16 KB. La respuesta incluye `estado_resultante`.

---

# 12. `/auth/*`

* `POST /auth/login` `{email, password}` → `{access_token, expira_en: 900, refresh_token, refresh_expira_en}`. Email sin distinción de mayúsculas; mismo mensaje y mismo tiempo para usuario inexistente, inactivo o contraseña incorrecta. Contraseña > 128 caracteres → 422.
* `POST /auth/refresh` `{refresh_token}` → par nuevo (rotación). Reusar un refresh token ya rotado (fuera de una ventana de 20 s) revoca toda la familia (detección de robo) → 401.
* `POST /auth/google` `{id_token}` → login o auto-registro (crea organización + admin).
* `POST /auth/logout` `{refresh_token?}` → 204; el access token queda revocado (denylist por `jti`).
* `POST /auth/cerrar-todas-las-sesiones` → 204; invalida todos los tokens del usuario (`token_version`).
* `GET /auth/me` → `{id, email, nombre, rol, activo, organizacion_id, organizacion_nombre}` (nunca el hash).

El frontend **no** llama a estos endpoints desde el navegador: pasa por el BFF de Next (`/api/auth/*`, `/api/backend/*`), que guarda los tokens en cookies HttpOnly.

---

# 13. Mapa completo de endpoints (generado del código)

Generado el 2026-12-16 a partir de la aplicación FastAPI y de las dependencias de cada ruta. Es la lista **autoritativa**: las secciones anteriores explican en detalle solo parte de estos endpoints; para el resto, el contrato es el código en `backend/app/api/` y los esquemas en `backend/app/schemas/`.

Significado de *Acceso*: **todos los roles** = admin_principal, responsable_tecnico, responsable_negocio y usuario_operativo; **editores** = los que pueden modificar inventario y catálogo; **+ reautenticación** = además exige contraseña reciente o código 2FA (acciones sensibles). **Pública** significa sin sesión: los endpoints de `auth` se protegen con rate limiting, y `/webhooks/meta` con la firma HMAC `X-Hub-Signature-256`.

Total: **78 operaciones**.

| Método | Ruta | Grupo | Acceso |
|---|---|---|---|
| POST | `/agentes/analitica-basica` | agentes | todos los roles |
| POST | `/agentes/investigador-producto` | agentes | decisión (admin, resp. técnico, resp. negocio) |
| POST | `/agentes/marketing` | agentes | decisión (admin, resp. técnico, resp. negocio) |
| GET | `/analitica/aciertos` | crecimiento | todos los roles |
| GET | `/atencion/config` | atencion | todos los roles |
| PUT | `/atencion/config` | atencion | editores + reautenticación |
| GET | `/atencion/conversaciones` | atencion | todos los roles |
| GET | `/atencion/conversaciones/{conversacion_id}` | atencion | todos los roles |
| PATCH | `/atencion/conversaciones/{conversacion_id}` | atencion | todos los roles |
| POST | `/atencion/conversaciones/{conversacion_id}/mensajes` | atencion | todos los roles |
| GET | `/atencion/notificaciones` | atencion | todos los roles |
| POST | `/atencion/notificaciones/leer` | atencion | todos los roles |
| GET | `/atencion/pedidos` | atencion | todos los roles |
| POST | `/atencion/pedidos/{pedido_id}/{accion}` | atencion | editores |
| GET | `/atencion/qr` | atencion | todos los roles |
| POST | `/atencion/qr` | atencion | editores + reautenticación |
| DELETE | `/atencion/qr/{qr_id}` | atencion | editores + reautenticación |
| GET | `/atencion/qr/{qr_id}/imagen` | atencion | todos los roles |
| POST | `/atencion/simulador` | atencion | todos los roles |
| GET | `/atencion/zonas` | atencion | todos los roles |
| PUT | `/atencion/zonas` | atencion | editores |
| GET | `/auditoria` | auditoria | solo admin_principal |
| POST | `/auth/2fa/activar` | auth | sesión |
| POST | `/auth/2fa/desactivar` | auth | sesión |
| POST | `/auth/2fa/iniciar` | auth | sesión |
| POST | `/auth/2fa/verificar` | auth | pública (o firma/clave propia) |
| POST | `/auth/aceptar-invitacion` | auth | pública (o firma/clave propia) |
| POST | `/auth/cerrar-todas-las-sesiones` | auth | sesión |
| POST | `/auth/google` | auth | pública (o firma/clave propia) |
| POST | `/auth/login` | auth | pública (o firma/clave propia) |
| POST | `/auth/logout` | auth | sesión |
| GET | `/auth/me` | auth | sesión |
| POST | `/auth/olvide-password` | auth | pública (o firma/clave propia) |
| POST | `/auth/reautenticar` | auth | sesión |
| POST | `/auth/refresh` | auth | pública (o firma/clave propia) |
| POST | `/auth/restablecer-password` | auth | pública (o firma/clave propia) |
| GET | `/campanas` | campanas | todos los roles |
| GET | `/campanas/{campana_id}` | campanas | todos los roles |
| PATCH | `/campanas/{campana_id}` | campanas | editores |
| DELETE | `/campanas/{campana_id}` | campanas | editores |
| GET | `/canales` | canales | todos los roles |
| POST | `/canales` | canales | borrado (admin, resp. negocio) + reautenticación |
| DELETE | `/canales/{conexion_id}` | canales | borrado (admin, resp. negocio) + reautenticación |
| POST | `/decisiones` | decisiones | decisión (admin, resp. técnico, resp. negocio) |
| GET | `/decisiones/{decision_id}` | decisiones | todos los roles |
| GET | `/health` | infra | pública (o firma/clave propia) |
| GET | `/health/ready` | infra | pública (o firma/clave propia) |
| GET | `/inventario` | inventario | todos los roles |
| POST | `/inventario` | inventario | editores |
| GET | `/inventario/catalogo-diseno` | inventario | todos los roles |
| GET | `/inventario/catalogo-publico` | inventario | todos los roles |
| POST | `/inventario/desde-candidato/{producto_candidato_id}` | crecimiento | borrado (admin, resp. negocio) |
| GET | `/inventario/fotos/{foto_id}` | inventario | todos los roles |
| POST | `/inventario/importar` | inventario | editores |
| POST | `/inventario/importar/vista-previa` | inventario | editores |
| GET | `/inventario/{producto_id}` | inventario | todos los roles |
| PATCH | `/inventario/{producto_id}` | inventario | editores |
| DELETE | `/inventario/{producto_id}` | inventario | editores |
| POST | `/inventario/{producto_id}/fotos` | inventario | editores |
| DELETE | `/inventario/{producto_id}/fotos/{foto_id}` | inventario | editores |
| GET | `/organizacion` | organizacion | todos los roles |
| PUT | `/organizacion/perfil` | organizacion | solo admin_principal |
| GET | `/organizacion/primeros-pasos` | crecimiento | todos los roles |
| GET | `/organizacion/referidos` | crecimiento | todos los roles |
| GET | `/organizacion/uso` | organizacion | todos los roles |
| GET | `/productos-candidatos` | productos-candidatos | todos los roles |
| GET | `/productos-candidatos/{producto_id}` | productos-candidatos | todos los roles |
| DELETE | `/productos-candidatos/{producto_id}` | productos-candidatos | borrado (admin, resp. negocio) |
| GET | `/temporadas` | temporadas | todos los roles |
| GET | `/tendencias` | crecimiento | todos los roles |
| GET | `/tipo-cambio` | tipo-cambio | todos los roles |
| GET | `/usuarios` | usuarios | solo admin_principal |
| GET | `/usuarios/invitaciones` | usuarios | solo admin_principal |
| POST | `/usuarios/invitaciones` | usuarios | solo admin_principal + reautenticación |
| DELETE | `/usuarios/invitaciones/{invitacion_id}` | usuarios | solo admin_principal + reautenticación |
| PATCH | `/usuarios/{miembro_id}` | usuarios | solo admin_principal + reautenticación |
| GET | `/webhooks/meta` | webhooks | pública (o firma/clave propia) |
| POST | `/webhooks/meta` | webhooks | pública (o firma/clave propia) |

---

# Resumen Ejecutivo para IA

**(1.2.0, 2026-12-16)** El backend expone hoy **78 operaciones** (ver sección 13); las cifras siguientes corresponden a 1.1.0. **(1.1.0)** El backend exponía 15 endpoints; todos exigen autenticación salvo health, login, refresh y Google, y todo dato está aislado por organización (RLS). Antes de 1.1.0 eran 9: `GET /health` (liveness), `GET /health/ready` (readiness), `POST /agentes/investigador-producto` (proveedor real Gemini + fallback simulado, persiste resultados), `POST /agentes/analitica-basica` (solo lectura, sin proveedor de IA), `POST /agentes/marketing` (proveedor simulado, no persiste nada), `POST /decisiones` y `GET /decisiones/{id}` (registro humano de decisiones; `approve`/`discard` cambian el `estado` de un producto candidato como efecto secundario — sin autenticación real todavía), y `GET /productos-candidatos` / `GET /productos-candidatos/{id}` (listado y consulta, solo lectura). Con esto, el flujo candidato → decisión humana → en_catalogo → marketing ya es end-to-end.
