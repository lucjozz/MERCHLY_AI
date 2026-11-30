import { test } from "node:test";
import assert from "node:assert/strict";
import { evaluarConfianza } from "./confianza.ts";
import { armarPlan, LOTE_MAX, LOTE_MIN, type Candidato } from "./plan-compra.ts";

test("confianza alta con evidencia, demanda alta y buen margen", () => {
  const c = evaluarConfianza({ fuentes: 4, riesgos: 0, demanda: "alto", competencia: "bajo", costoUsd: 5, precioUsd: 15 });
  assert.equal(c.nivel, "alto");
  assert.ok(c.motivos.some((m) => m.texto.includes("4 fuentes") && m.favorable));
});

test("sin fuentes nunca es confianza alta, y lo dice", () => {
  const c = evaluarConfianza({ fuentes: 0, riesgos: 0, demanda: "alto", competencia: "bajo", costoUsd: 1, precioUsd: 100 });
  assert.notEqual(c.nivel, "alto");
  assert.ok(c.motivos.some((m) => m.texto.startsWith("Sin fuentes") && !m.favorable));
});

test("riesgos y competencia alta bajan la confianza", () => {
  const c = evaluarConfianza({ fuentes: 1, riesgos: 3, demanda: "bajo", competencia: "alto", costoUsd: 9, precioUsd: 10 });
  assert.equal(c.nivel, "bajo");
});

const base: Candidato[] = [
  { id: "a", nombre: "Linterna", costoUsd: 5, precioUsd: 15, demanda: "alto", competencia: "bajo", fuentes: 3 },
  { id: "b", nombre: "Termo", costoUsd: 8, precioUsd: 20, demanda: "medio", competencia: "medio", fuentes: 1 },
  { id: "c", nombre: "Sin precio", costoUsd: null, precioUsd: null, demanda: "alto", competencia: "bajo", fuentes: 5 },
  { id: "d", nombre: "Margen flaco", costoUsd: 9.5, precioUsd: 10, demanda: "alto", competencia: "bajo", fuentes: 5 },
];

test("plan de compra: reserva, tope por producto y lotes chicos", () => {
  const p = armarPlan(base, { presupuesto: 2000, tipoCambio: 11.75, envioUsd: 1, impuestosPct: 25 });
  assert.equal(p.reserva, 300);
  assert.ok(p.lineas.length >= 2);
  for (const l of p.lineas) {
    assert.ok(l.unidades >= LOTE_MIN && l.unidades <= LOTE_MAX);
    assert.ok(l.inversion <= 2000 * 0.4 + 0.01, `${l.nombre} supera el 40%`);
  }
  assert.ok(p.invertido + p.libre <= 1700 + 0.01);
  assert.equal(p.lineas[0].id, "a"); // el mejor puntaje primero
  assert.ok(!p.lineas.some((l) => l.id === "c" || l.id === "d"));
  assert.ok(p.avisos.some((a) => a.includes("2 producto(s) quedaron afuera")));
});

test("plan de compra con poco presupuesto o datos inválidos", () => {
  assert.deepEqual(armarPlan(base, { presupuesto: 0, tipoCambio: 11.75, envioUsd: 0, impuestosPct: 0 }).lineas, []);
  const chico = armarPlan(base, { presupuesto: 100, tipoCambio: 11.75, envioUsd: 0, impuestosPct: 0 });
  assert.equal(chico.lineas.length, 0);
  assert.ok(chico.avisos.some((a) => a.includes("no alcanza")));
});
