/**
 * "Tengo Bs 2.000, ¿qué vendo?" (docs/004-Backend/06, sección 2.1).
 * Plan de compra inicial de RIESGO BAJO con reglas fijas (sin IA):
 * - 15 % del presupuesto queda de reserva para imprevistos;
 * - máximo 40 % del presupuesto en un solo producto;
 * - lotes chicos de prueba (3 a 10 unidades);
 * - al menos 2 productos si alcanza;
 * - el costo por unidad incluye envío e impuestos del perfil.
 * Es una propuesta: nada se compra.
 */

export interface Candidato {
  id: string;
  nombre: string;
  costoUsd: number | null;
  precioUsd: number | null;
  demanda: string;
  competencia: string;
  fuentes: number;
}

export interface Supuestos {
  presupuesto: number; // en la moneda del negocio
  tipoCambio: number; // moneda del negocio por USD (1 si el negocio usa USD)
  envioUsd: number; // por unidad
  impuestosPct: number;
}

export interface Linea {
  id: string;
  nombre: string;
  unidades: number;
  costoUnidad: number; // moneda del negocio, puesto
  inversion: number;
  gananciaEstimada: number;
  motivo: string;
}

export interface Plan {
  lineas: Linea[];
  invertido: number;
  reserva: number;
  libre: number;
  gananciaEstimada: number;
  avisos: string[];
}

export const RESERVA_PCT = 15;
export const TOPE_POR_PRODUCTO_PCT = 40;
export const LOTE_MIN = 3;
export const LOTE_MAX = 10;

const VALOR: Record<string, number> = { alto: 2, medio: 1, bajo: 0 };

function puntaje(c: Candidato, margenPct: number): number {
  return (VALOR[c.demanda] ?? 0) * 3 + (2 - (VALOR[c.competencia] ?? 2)) * 2 + Math.min(margenPct, 60) / 15 + Math.min(c.fuentes, 3);
}

export function armarPlan(candidatos: Candidato[], s: Supuestos): Plan {
  const avisos: string[] = [];
  if (!(s.presupuesto > 0) || !(s.tipoCambio > 0)) {
    return { lineas: [], invertido: 0, reserva: 0, libre: 0, gananciaEstimada: 0, avisos: ["Poné un presupuesto mayor a cero."] };
  }
  const reserva = Math.round(s.presupuesto * RESERVA_PCT) / 100;
  const disponible = s.presupuesto - reserva;
  const tope = s.presupuesto * (TOPE_POR_PRODUCTO_PCT / 100);

  const opciones = candidatos
    .filter((c) => c.costoUsd !== null && c.precioUsd !== null && c.costoUsd > 0)
    .map((c) => {
      const costoUnidad = ((c.costoUsd as number) + s.envioUsd) * (1 + s.impuestosPct / 100) * s.tipoCambio;
      const precio = (c.precioUsd as number) * s.tipoCambio;
      const margenPct = ((precio - costoUnidad) / precio) * 100;
      return { c, costoUnidad, precio, margenPct, puntaje: puntaje(c, margenPct) };
    })
    .filter((o) => o.margenPct > 10) // si casi no deja ganancia, no es para empezar
    .sort((a, b) => b.puntaje - a.puntaje || a.costoUnidad - b.costoUnidad);

  const descartados = candidatos.length - opciones.length;
  if (descartados > 0) avisos.push(`${descartados} producto(s) quedaron afuera por no tener precios o dejar poco margen.`);

  const lineas: Linea[] = [];
  let restante = disponible;
  for (const o of opciones) {
    const maxPorTope = Math.floor(Math.min(tope, restante) / o.costoUnidad);
    const unidades = Math.min(LOTE_MAX, maxPorTope);
    if (unidades < LOTE_MIN) continue;
    const inversion = Math.round(unidades * o.costoUnidad * 100) / 100;
    restante -= inversion;
    const motivo = [
      `demanda ${o.c.demanda}`,
      `competencia ${o.c.competencia}`,
      `margen aprox. ${Math.round(o.margenPct)}%`,
      o.c.fuentes > 0 ? `${o.c.fuentes} fuente(s)` : "sin fuentes: probá con poco",
    ].join(" · ");
    lineas.push({
      id: o.c.id, nombre: o.c.nombre, unidades, costoUnidad: Math.round(o.costoUnidad * 100) / 100, inversion,
      gananciaEstimada: Math.round(unidades * (o.precio - o.costoUnidad) * 100) / 100, motivo,
    });
    if (lineas.length >= 5) break;
  }

  if (lineas.length === 1) avisos.push("Con este presupuesto alcanza para un solo producto: empezá con poco y medí.");
  if (lineas.length === 0 && opciones.length > 0) avisos.push("El presupuesto no alcanza para un lote de prueba de 3 unidades.");
  if (opciones.length === 0 && candidatos.length === 0) avisos.push("Primero pedile a la IA que investigue productos.");

  const invertido = Math.round(lineas.reduce((n, l) => n + l.inversion, 0) * 100) / 100;
  return {
    lineas, invertido, reserva, libre: Math.round((disponible - invertido) * 100) / 100,
    gananciaEstimada: Math.round(lineas.reduce((n, l) => n + l.gananciaEstimada, 0) * 100) / 100, avisos,
  };
}
