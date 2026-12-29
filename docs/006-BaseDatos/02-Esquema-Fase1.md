# 02-Esquema-Fase1.md

---

title: Esquema de Base de Datos — Fase 1
document: 006-02
version: 1.1.0
status: Aprobado
owner: CTO
last_updated: 2026-12-16
next_review: 2027-03-02
related:

* 01-Convenciones-de-Base-de-Datos.md
* ../007-Agentes/03-Agente-Investigador-de-Producto.md
* ../003-CEO/03-Criterios-de-Exito-Fase0.md
* ../004-Backend/02-Referencia-de-Endpoints.md

---

# Esquema de Base de Datos — Fase 1

## Propósito

Documentar el esquema real y actual de PostgreSQL. Hoy existe **una sola tabla**, `productos_candidatos`, que es la que el Agente Investigador de Producto necesita para persistir sus resultados, conforme a la sección 3 ("Salidas") de su contrato técnico en `007-Agentes/03-Agente-Investigador-de-Producto.md`.

No se documentan tablas para funcionalidad futura (agentes de SEO, contenido, marketing, etc.) hasta que esos agentes tengan su propio contrato técnico aprobado, conforme al Principio Rector de este volumen.

---

# 1. Tabla `productos_candidatos`

Almacena cada producto recomendado por el Agente Investigador de Producto en una investigación, junto con la evidencia que sustenta la recomendación.

| Columna | Tipo | Nulo | Default | Descripción |
|---|---|---|---|---|
| `id` | `UUID` | No | `uuid4()` | Clave primaria. |
| `nombre_producto` | `VARCHAR(255)` | No | — | Nombre del producto candidato. |
| `categoria` | `VARCHAR(120)` | No | — | Categoría consultada en la investigación. |
| `mercado_objetivo` | `VARCHAR(2)` | No | — | Código ISO 3166-1 alpha-2 del mercado. |
| `precio_estimado_proveedor` | `NUMERIC(12,2)` | Sí | `NULL` | Precio estimado de costo (USD). |
| `precio_sugerido_venta` | `NUMERIC(12,2)` | Sí | `NULL` | Precio sugerido de venta (USD). |
| `nivel_demanda_estimado` | `VARCHAR(10)` | No | — | Uno de: `alto`, `medio`, `bajo`. |
| `nivel_competencia_estimado` | `VARCHAR(10)` | No | — | Uno de: `alto`, `medio`, `bajo`. |
| `fuentes_evidencia` | `JSONB` | No | `'[]'` | Lista de URLs o referencias que sustentan la recomendación. |
| `riesgos_identificados` | `JSONB` | No | `'[]'` | Lista de riesgos detectados por el agente. |
| `estado` | `VARCHAR(20)` | No | `'candidato'` | Uno de: `candidato`, `en_catalogo`, `descartado`. Cambia solo por acción humana (ver sección 3). |
| `investigacion_id` | `UUID` | No | — | Agrupa todos los productos devueltos por una misma ejecución del agente. No es clave foránea a otra tabla todavía (no existe tabla `investigaciones` — ver sección 4). |
| `creado_en` | `TIMESTAMP WITH TIME ZONE` | No | `now()` | Conforme a `01-Convenciones-de-Base-de-Datos.md`. |
| `actualizado_en` | `TIMESTAMP WITH TIME ZONE` | No | `now()` | Ídem. |
| `eliminado_en` | `TIMESTAMP WITH TIME ZONE` | Sí | `NULL` | Borrado lógico. Ídem. |

## Índices

* `ix_productos_candidatos_categoria` sobre `categoria`.
* `ix_productos_candidatos_investigacion_id` sobre `investigacion_id`.
* `ix_productos_candidatos_estado` sobre `estado`.

## Restricciones (`CHECK`)

* `nivel_demanda_estimado IN ('alto', 'medio', 'bajo')`.
* `nivel_competencia_estimado IN ('alto', 'medio', 'bajo')`.
* `estado IN ('candidato', 'en_catalogo', 'descartado')`.

---

# 2. Correspondencia con el Contrato del Agente

Cada columna de `productos_candidatos` corresponde directamente a un campo de la sección 3 ("Salidas") del contrato técnico del Agente Investigador de Producto:

| Campo del contrato (JSON) | Columna |
|---|---|
| `productos[].nombre_producto` | `nombre_producto` |
| `productos[].categoria` | `categoria` |
| `productos[].precio_estimado_proveedor` | `precio_estimado_proveedor` |
| `productos[].precio_sugerido_venta` | `precio_sugerido_venta` |
| `productos[].nivel_demanda_estimado` | `nivel_demanda_estimado` |
| `productos[].nivel_competencia_estimado` | `nivel_competencia_estimado` |
| `productos[].fuentes_evidencia` | `fuentes_evidencia` |
| `productos[].riesgos_identificados` | `riesgos_identificados` |
| `metadata.mercado_objetivo` | `mercado_objetivo` (se copia a cada fila) |

El campo `metadata` completo del contrato (fecha, totales evaluados/devueltos) no se persiste como columnas propias en esta tabla; se puede reconstruir agrupando por `investigacion_id`, o se registra en el log de actividad del agente (`007-Agentes/03-...`, sección 10) mientras no exista la tabla `investigaciones`.

---

# 3. Regla de Negocio: Cambios de Estado

* Toda fila nace con `estado = 'candidato'`.
* El cambio a `estado = 'en_catalogo'` requiere aprobación humana explícita, conforme a la sección 7 del contrato del agente ("Límites Explícitos"). Ningún proceso automático puede hacer ese cambio.
* El cambio a `estado = 'descartado'` puede hacerlo un humano, o un proceso automático de limpieza si el producto lleva más de un umbral de tiempo sin decisión (umbral a definir cuando exista ese proceso; no implementado todavía).
* **Mecanismo real (ver sección 5):** la aprobación humana se ejecuta vía `POST /decisiones` (`004-Backend/02-Referencia-de-Endpoints.md`, sección 6), no con un `PATCH` directo sobre `productos_candidatos`. El cambio de `estado` es un efecto secundario de registrar la decisión, no una operación independiente — así cada cambio de estado queda siempre acompañado de su motivo, contexto y evidencia.

---

# 4. Tablas `decision_records`, `decision_context`, `decision_evidence`, `decision_outcomes`

**Estado:** implementadas en código (migración `202608260001_crear_tablas_decisiones.py`), documentadas en retrospectiva en DEC-030 — el código llegó antes que esta documentación, lo cual viola la disciplina habitual del proyecto y quedó registrado explícitamente como tal en esa decisión.

Registran las decisiones humanas sobre entidades del sistema (hoy, en la práctica, solo sobre `productos_candidatos`, vía `entity_type = 'product_candidate'`).

| Tabla | Propósito |
|---|---|
| `decision_records` | El registro central: qué se decidió (`action`: `approve` / `discard` / `request_review`), sobre qué entidad (`entity_type` + `entity_id`), quién y por qué (`user_id`, `reason`). |
| `decision_context` | La "foto" de los datos disponibles al momento de decidir (`context_data`, JSONB de formato libre) — se guarda aparte porque los datos del producto pueden cambiar después. Relación 1:1 con `decision_records`. |
| `decision_evidence` | Las fuentes que respaldaron la decisión (`source_type`, `source_url`, `source_title`, `evidence`). Relación 1:N con `decision_records` — una decisión puede tener varias evidencias. |
| `decision_outcomes` | El resultado real, medido después (`outcome_type`, `outcome_data`, `measured_at`). Pensada para que un futuro agente de automatización pueda aprender qué decisiones funcionaron. **Sin endpoint todavía** — la tabla existe mediante migración pero nada la escribe ni la lee hoy; queda fuera de esta versión del feature. |

Las cuatro heredan las columnas estándar (`id`, `creado_en`, `actualizado_en`, `eliminado_en`) de `01-Convenciones-de-Base-de-Datos.md`. `entity_id` en `decision_records` no es clave foránea real, a propósito: `entity_type` puede apuntar a distintas tablas en el futuro, no solo a `productos_candidatos`.

**Restricción (`CHECK`):** `decision_records.action IN ('approve', 'discard', 'request_review')`.

**Bug corregido en DEC-030:** el modelo SQLAlchemy (`backend/app/models/decisiones.py`) inicialmente no declaraba las relaciones ORM entre `DecisionRecord` y `DecisionContext`/`DecisionEvidence`. Los datos sí se guardaban bien en sus tablas, pero la API siempre devolvía `context_data: null` y `evidencias: []`, sin ningún error visible — la información quedaba persistida pero invisible. Corregido agregando las relaciones (`relationship()`) y cargándolas explícitamente (`selectinload`) al leer.

---

# 5. Fuera de Alcance de Este Esquema (por ahora)

No se crean todavía, por no tener un agente o proceso concreto que las necesite hoy (Principio Rector de este volumen):

* `investigaciones` (metadatos de cada ejecución del agente, independiente de sus productos).
* Cualquier tabla para SEO, contenido, publicidad o automatización — corresponden a agentes sin contrato técnico aprobado todavía.
* Uso real de `decision_outcomes` (existe la tabla, pero ningún endpoint la usa — ver sección 4).
* Columnas de embeddings (`vector`, pgvector) — se agregan cuando exista un caso de uso real de búsqueda semántica sobre productos (ej. deduplicación de candidatos similares), no antes.

---

# Anexo 2026-11-23 — Multi-tenancy, usuarios y sesiones (013-04 / DEC-032)

Migraciones `202611230001_multi_tenancy_y_endurecimiento` y `202611230002_refresh_rotado_en`.

## `organizaciones` (nueva)

| Columna | Tipo | Notas |
|---|---|---|
| `id` | UUID PK | |
| `nombre` | VARCHAR(120) | |
| `activo` | BOOLEAN | inactiva = sus usuarios reciben 401 |
| `creado_en` / `actualizado_en` / `eliminado_en` | TIMESTAMPTZ | convención estándar |

Los datos existentes se asignaron a la organización inicial **"MERCHLY (organización inicial)"**.

## `organizacion_id` (nueva columna, UUID NOT NULL, FK, indexada)

En `usuarios`, `productos_candidatos`, `decision_records`, `decision_context`, `decision_evidence` y `decision_outcomes`.

## `usuarios` (documentada acá por primera vez; creada en `202609150001`)

| Columna | Tipo | Notas |
|---|---|---|
| `id` | UUID PK | |
| `organizacion_id` | UUID FK | un usuario pertenece a una sola organización |
| `email` | VARCHAR(255) UNIQUE | `CHECK (email = lower(email))` |
| `password_hash` | VARCHAR(255) NULL | bcrypt costo 12; NULL para usuarios solo-Google |
| `google_sub` | VARCHAR(255) UNIQUE NULL | cuenta de Google vinculada |
| `nombre` | VARCHAR(120) | |
| `rol` | VARCHAR(30) | `CHECK` con los 4 roles |
| `activo` | BOOLEAN | |
| `token_version` | INTEGER | +1 invalida todas las sesiones |
| timestamps estándar | | |

`CHECK (password_hash IS NOT NULL OR google_sub IS NOT NULL)`.

## `refresh_tokens` (nueva)

`id`, `usuario_id` (FK), `token_hash` (SHA-256, UNIQUE — nunca el token en claro), `familia` (UUID), `expira_en`, `rotado_en`, `revocado_en`, timestamps.

## `productos_candidatos.estado`

Nuevo valor `en_revision`: `CHECK (estado IN ('candidato','en_revision','en_catalogo','descartado'))`. El borrado es **lógico** (`eliminado_en`) y todas las consultas filtran `eliminado_en IS NULL`.

## Seguridad a nivel de base

* **Row-Level Security** con `FORCE` en `productos_candidatos` y las 4 tablas `decision_*`. Política `aislamiento_organizacion`: `organizacion_id = NULLIF(current_setting('app.organizacion_id', true), '')::uuid` (USING y WITH CHECK). La app fija la organización por transacción con `set_config(..., true)`.
* Rol **`merchly_app`** (el que usa el backend): sin superusuario, sin `BYPASSRLS`, no es dueño de ninguna tabla. `SELECT, INSERT, UPDATE` en `productos_candidatos`, `usuarios`, `organizaciones`, `refresh_tokens`; **solo `SELECT, INSERT`** en `decision_*` (decisiones append-only); sin `DELETE` ni DDL. `statement_timeout = 15s`, `idle_in_transaction_session_timeout = 30s`.
* Rol **`merchly`** (dueño): solo migraciones y administración.
* **Regla para migraciones futuras:** toda tabla nueva con datos de negocio lleva `organizacion_id` + RLS con `FORCE`, y sus `GRANT` explícitos a `merchly_app`.

---

# 5. Esquema completo actual (generado de la base migrada)

Generado el 2026-12-16 aplicando las 15 migraciones sobre PostgreSQL 16 y leyendo el catálogo del sistema. Son **22 tablas**; **17 tienen RLS con `FORCE`**. Las 5 sin RLS (`usuarios`, `organizaciones`, `invitaciones`, `refresh_tokens`, `restablecimientos_password`) son de autenticación y se consultan antes de conocer la organización (ver `docs/013-Seguridad/04` y `09`).

`?` junto al tipo = admite NULL. *Permisos* = lo que puede hacer el rol `merchly_app` (el del backend); nunca `DELETE` salvo en `inventario_fotos`.

| Tabla | RLS forzado | Permisos de la app |
|---|---|---|
| `atencion_config` | sí | INSERT, SELECT, UPDATE |
| `campanas` | sí | INSERT, SELECT, UPDATE |
| `canales_conectados` | sí | INSERT, SELECT, UPDATE |
| `conversaciones` | sí | INSERT, SELECT, UPDATE |
| `decision_context` | sí | INSERT, SELECT |
| `decision_evidence` | sí | INSERT, SELECT |
| `decision_outcomes` | sí | INSERT, SELECT |
| `decision_records` | sí | INSERT, SELECT |
| `eventos_auditoria` | sí | INSERT, SELECT |
| `inventario_fotos` | sí | DELETE, INSERT, SELECT, UPDATE |
| `inventario_productos` | sí | INSERT, SELECT, UPDATE |
| `invitaciones` | no | INSERT, SELECT, UPDATE |
| `mensajes` | sí | INSERT, SELECT |
| `notificaciones` | sí | INSERT, SELECT, UPDATE |
| `organizaciones` | no | INSERT, SELECT, UPDATE |
| `pedidos` | sí | INSERT, SELECT, UPDATE |
| `productos_candidatos` | sí | INSERT, SELECT, UPDATE |
| `qr_pagos` | sí | INSERT, SELECT, UPDATE |
| `refresh_tokens` | no | INSERT, SELECT, UPDATE |
| `restablecimientos_password` | no | INSERT, SELECT, UPDATE |
| `usuarios` | no | INSERT, SELECT, UPDATE |
| `zonas_envio` | sí | INSERT, SELECT, UPDATE |

## Columnas por tabla

**`atencion_config`** — id uuid, organizacion_id uuid, encendido boolean, completar_ventas boolean, presentacion character varying(300)?, info_negocio text?, minutos_reserva integer, creado_en timestamp with time zone, actualizado_en timestamp with time zone, eliminado_en timestamp with time zone?, origen_lat numeric(9,6)?, origen_lon numeric(9,6)?

**`campanas`** — id uuid, organizacion_id uuid, creado_por uuid, titulo character varying(150), productos_candidato_ids jsonb, canales jsonb, tono character varying(20), idioma character varying(2), modelo character varying(80)?, contenido jsonb, editada boolean, creado_en timestamp with time zone, actualizado_en timestamp with time zone, eliminado_en timestamp with time zone?

**`canales_conectados`** — id uuid, organizacion_id uuid, canal character varying(20), identificador character varying(64), nombre character varying(120)?, token_cifrado text, activo boolean, creado_en timestamp with time zone, actualizado_en timestamp with time zone, eliminado_en timestamp with time zone?

**`conversaciones`** — id uuid, organizacion_id uuid, canal character varying(20), contacto character varying(120), nombre_contacto character varying(120)?, atendida_por character varying(10), ultimo_mensaje_en timestamp with time zone?, creado_en timestamp with time zone, actualizado_en timestamp with time zone, eliminado_en timestamp with time zone?

**`decision_context`** — id uuid, decision_id uuid, context_data jsonb, creado_en timestamp with time zone, actualizado_en timestamp with time zone, eliminado_en timestamp with time zone?, organizacion_id uuid

**`decision_evidence`** — id uuid, decision_id uuid, source_type character varying(50), source_url character varying(500)?, source_title character varying(255)?, evidence text, creado_en timestamp with time zone, actualizado_en timestamp with time zone, eliminado_en timestamp with time zone?, organizacion_id uuid

**`decision_outcomes`** — id uuid, decision_id uuid, outcome_type character varying(50), outcome_data jsonb, measured_at timestamp with time zone, creado_en timestamp with time zone, actualizado_en timestamp with time zone, eliminado_en timestamp with time zone?, organizacion_id uuid

**`decision_records`** — id uuid, decision_type character varying(50), entity_type character varying(50), entity_id uuid, action character varying(20), user_id character varying(120), reason text, creado_en timestamp with time zone, actualizado_en timestamp with time zone, eliminado_en timestamp with time zone?, organizacion_id uuid

**`eventos_auditoria`** — id uuid, organizacion_id uuid?, usuario_id uuid?, accion character varying(50), objetivo_tipo character varying(30)?, objetivo_id uuid?, detalle jsonb, ip character varying(64)?, user_agent character varying(200)?, creado_en timestamp with time zone

**`inventario_fotos`** — id uuid, organizacion_id uuid, producto_id uuid, orden integer, tipo character varying(20), tamano integer, contenido bytea, creado_en timestamp with time zone, actualizado_en timestamp with time zone, eliminado_en timestamp with time zone?, huella bigint?

**`inventario_productos`** — id uuid, organizacion_id uuid, nombre character varying(200), descripcion text?, especificaciones jsonb, precio_venta numeric(12,2)?, publicado boolean, sku character varying(60)?, costo_unitario numeric(12,2)?, gastos_unitarios numeric(12,2)?, proveedor character varying(200)?, notas_internas text?, stock integer, stock_reservado integer, origen character varying(20), producto_candidato_id uuid?, creado_en timestamp with time zone, actualizado_en timestamp with time zone, eliminado_en timestamp with time zone?

**`invitaciones`** — id uuid, organizacion_id uuid, email character varying(255), rol character varying(30), token_hash character varying(64), expira_en timestamp with time zone, aceptada_en timestamp with time zone?, revocada_en timestamp with time zone?, creado_por uuid, creado_en timestamp with time zone, actualizado_en timestamp with time zone, eliminado_en timestamp with time zone?

**`mensajes`** — id uuid, organizacion_id uuid, conversacion_id uuid, rol character varying(10), texto text, adjuntos jsonb, simulado boolean, creado_en timestamp with time zone

**`notificaciones`** — id uuid, organizacion_id uuid, tipo character varying(30), titulo character varying(150), cuerpo character varying(500)?, pedido_id uuid?, conversacion_id uuid?, leida_en timestamp with time zone?, creado_en timestamp with time zone, actualizado_en timestamp with time zone, eliminado_en timestamp with time zone?

**`organizaciones`** — id uuid, nombre character varying(120), activo boolean, creado_en timestamp with time zone, actualizado_en timestamp with time zone, eliminado_en timestamp with time zone?, plan character varying(20), pais character varying(2), rubro character varying(120)?, presupuesto_mensual numeric(12,2)?, moneda character varying(3), tipo_cambio numeric(10,4)?, costo_envio_unitario_usd numeric(10,2), impuestos_importacion_pct numeric(5,2), onboarding_completo boolean, codigo_referido character varying(20)?, referida_por uuid?

**`pedidos`** — id uuid, organizacion_id uuid, conversacion_id uuid?, estado character varying(20), items jsonb, subtotal numeric(12,2), zona_envio character varying(80)?, costo_envio numeric(10,2), total numeric(12,2), nombre_comprador character varying(120)?, direccion character varying(300)?, qr_id uuid?, reservado_hasta timestamp with time zone?, stock_reservado boolean, decidido_por uuid?, decidido_en timestamp with time zone?, simulado boolean, creado_en timestamp with time zone, actualizado_en timestamp with time zone, eliminado_en timestamp with time zone?

**`productos_candidatos`** — id uuid, nombre_producto character varying(255), categoria character varying(120), mercado_objetivo character varying(2), precio_estimado_proveedor numeric(12,2)?, precio_sugerido_venta numeric(12,2)?, nivel_demanda_estimado character varying(10), nivel_competencia_estimado character varying(10), fuentes_evidencia jsonb, riesgos_identificados jsonb, estado character varying(20), investigacion_id uuid, creado_en timestamp with time zone, actualizado_en timestamp with time zone, eliminado_en timestamp with time zone?, organizacion_id uuid

**`qr_pagos`** — id uuid, organizacion_id uuid, etiqueta character varying(80), tipo character varying(20), tamano integer, contenido bytea, creado_en timestamp with time zone, actualizado_en timestamp with time zone, eliminado_en timestamp with time zone?

**`refresh_tokens`** — id uuid, usuario_id uuid, token_hash character varying(64), familia uuid, expira_en timestamp with time zone, revocado_en timestamp with time zone?, creado_en timestamp with time zone, actualizado_en timestamp with time zone, eliminado_en timestamp with time zone?, rotado_en timestamp with time zone?

**`restablecimientos_password`** — id uuid, usuario_id uuid, token_hash character varying(64), expira_en timestamp with time zone, usado_en timestamp with time zone?, creado_en timestamp with time zone, actualizado_en timestamp with time zone, eliminado_en timestamp with time zone?

**`usuarios`** — id uuid, email character varying(255), password_hash character varying(255)?, nombre character varying(120), rol character varying(30), activo boolean, creado_en timestamp with time zone, actualizado_en timestamp with time zone, eliminado_en timestamp with time zone?, organizacion_id uuid, google_sub character varying(255)?, token_version integer, totp_secreto text?, totp_pendiente text?, totp_activado boolean, totp_ultimo_paso bigint?, codigos_respaldo jsonb

**`zonas_envio`** — id uuid, organizacion_id uuid, nombre character varying(80), precio numeric(10,2), notas character varying(200)?, creado_en timestamp with time zone, actualizado_en timestamp with time zone, eliminado_en timestamp with time zone?


---

# Resumen Ejecutivo para IA

**(1.1.0, 2026-12-16) El esquema vigente tiene 22 tablas; ver la sección 5. El texto siguiente describe el esquema de Fase 1.**

El esquema real de la base de datos hoy tiene dos grupos de tablas: `productos_candidatos` (resultados del Agente Investigador de Producto) y el grupo de decisiones humanas (`decision_records`, `decision_context`, `decision_evidence`, `decision_outcomes` — esta última sin uso todavía), que registra por qué un humano aprobó o descartó un producto candidato y ejecuta ese cambio de `estado` como efecto secundario, vía `POST /decisiones`. Todas usan UUID como clave primaria, timestamps estándar y borrado lógico. `productos_candidatos.estado` solo puede pasar a `en_catalogo` mediante ese mecanismo de aprobación humana. No existen todavía tablas para otros agentes ni columnas de embeddings; se agregan solo cuando haya un caso de uso concreto que las necesite.
