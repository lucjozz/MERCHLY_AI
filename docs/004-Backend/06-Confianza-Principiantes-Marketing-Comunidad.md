# 06 — Confianza, principiantes, marketing listo y comunidad

> Pedido de Daniel (2026-11-30), a partir de la lista de ideas para diferenciarnos. **Pendiente del visto bueno del CTO.** Decisión: DEC-041.

Todo funciona **sin claves de IA**: son cálculos sobre datos reales del negocio, contenido fijo o mejoras a los agentes que ya existen.

---

## 1. Confianza: "la IA recomienda, vos decidís"

### 1.1 Por qué te lo recomienda (detalle de producto)

Tarjeta con un **nivel de confianza** (alto / medio / bajo) y los motivos, calculados con reglas fijas sobre los datos del producto:

* cantidad de fuentes de evidencia (0 = baja; 1 a 2 = media; 3 o más = alta);
* demanda y competencia estimadas;
* margen estimado (precio sugerido contra costo del proveedor);
* cantidad de riesgos identificados.

Si no hay fuentes, la confianza nunca es alta y se dice explícitamente. Función pura y testeada (`frontend/lib/confianza.ts`).

### 1.2 Historial de aciertos

* **"Agregar a mi inventario"** en un producto aprobado: crea el producto en el inventario vinculado a la sugerencia (`origen = aprobado`), con el precio sugerido ya convertido a la moneda del negocio.
* **`GET /analitica/aciertos`** cuenta:
  * cuántos productos aprobaste;
  * cuántos llegaste a cargar en el inventario;
  * cuántos se vendieron (pedidos pagados o entregados);
  * cuántos de los vendidos dejaron margen positivo.
* Panel: *"De los 10 productos que aprobaste, 7 ya vendieron con ganancia"*.

### 1.3 Seguridad como argumento de venta

Página pública **`/seguridad`** que explica en criollo cómo se protege cada negocio:

* aislamiento en la base de datos;
* bitácora que nadie puede borrar;
* backups cifrados;
* verificación en dos pasos;
* re-verificación para pagos y QR;
* la IA nunca ve costos ni confirma pagos.

Se enlaza desde el login y desde Ayuda.

## 2. Pensado para quien recién empieza

### 2.1 "Tengo Bs 2.000, ¿qué vendo?" (plan de compra inicial)

Pantalla **`/plan-de-compra`**. El dueño pone su presupuesto (el del perfil viene precargado) y se arma un plan **de riesgo bajo** con los productos sugeridos que no descartó. Usa reglas fijas, sin IA:

* **Puntaje:** demanda alta, competencia baja, margen y cantidad de evidencia.
* **Reglas de riesgo:**
  * máximo 40 % del presupuesto en un solo producto;
  * al menos 2 productos si alcanza;
  * 15 % del presupuesto queda de reserva para imprevistos;
  * el costo por unidad incluye envío e impuestos del perfil;
  * se compran lotes chicos de prueba, de 3 a 10 unidades.
* **Resultado:** unidades, inversión, ganancia estimada y el porqué de cada producto.

Es una propuesta: no se compra nada.

### 2.2 Glosario y guías cortas

En Ayuda: qué es margen, costo puesto, CIF, gravamen, stock, catálogo público y reserva. Además, guías cortas sobre cómo importar por courier, cómo sacar el NIT y cómo fijar un precio. Contenido fijo, con la aclaración de que no es asesoramiento legal ni tributario.

### 2.3 Checklist de primera venta (7 pasos)

**`GET /organizacion/primeros-pasos`** calcula el avance real de cada paso:

1. Completar el perfil.
2. Investigar productos.
3. Aprobar uno.
4. Cargarlo al inventario con stock.
5. Publicarlo.
6. Armar una campaña.
7. Cerrar la primera venta (pedido pagado).

Va en el panel de inicio hasta que se completa.

## 3. Marketing que sale listo

* **Tono local boliviano**, cercano ("¡llegó, llegó!"), como opción de tono.
* **Idiomas de las campañas: español (variante de México, la más usada) e inglés.** El backend rechaza cualquier otro idioma. (Quechua y aymara se propusieron y Daniel los descartó el 2026-11-30.)
* **Formatos nuevos con reglas de largo y estructura en el prompt:**
  * **Estado de WhatsApp:** texto corto (hasta 140 caracteres) y llamado a la acción.
  * **Reel:** guion de 15 a 30 s con gancho en los primeros 3 s, escenas y texto en pantalla.
  * **Post de Marketplace:** título de hasta 100 caracteres, descripción con precio, estado, entrega y forma de pago.
* **Calendario semanal armado por la IA:** queda para cuando haya claves de IA.

## 4. Comunidad y crecimiento

### 4.1 Referidos

* Cada negocio tiene un **código de referido** (`organizaciones.codigo_referido`, legible, por ejemplo `MRCH-7K2Q`).
* Link: `/login?ref=CODIGO`. Si una cuenta nueva se registra desde ese link, queda `referida_por`.
* La pantalla Plan muestra el código, el link para copiar y cuántos negocios se sumaron.
* **El premio ("un mes gratis") se aplica cuando existan los planes pagos.** Hoy solo se registra.
* **Defensas:**
  * un negocio no puede referirse a sí mismo;
  * el código se valida;
  * el código no revela nada del negocio que invita.

### 4.2 Precio en Bs y pago por QR

La pantalla Plan muestra los precios en Bs y anuncia el pago por QR (sin tarjeta internacional). Los montos finales los define el CTO; el cobro llega con la pasarela.

### 4.3 Ranking anónimo de tendencias

**`GET /tendencias`** devuelve *"lo más buscado esta semana en Bolivia"*: las categorías que investigaron los negocios de Bolivia en los últimos 7 días.

**Privacidad (k-anonimato):** una categoría aparece solo si la investigaron **al menos 3 negocios distintos**. Nunca se devuelve quién buscó qué ni cuántos exactos, solo el puesto en el ranking.

**Implementación:** función `SECURITY DEFINER` en Postgres que devuelve únicamente el agregado. El rol de la app no puede leer los datos de otras organizaciones: solo puede ejecutar esa función.
