/**
 * "Por qué te lo recomienda" (docs/004-Backend/06, sección 1.1).
 * Reglas fijas y visibles sobre los datos del producto: nada de cajas negras.
 */

export type Nivel = "alto" | "medio" | "bajo";

export interface DatosRecomendacion {
  fuentes: number;
  riesgos: number;
  demanda: string; // alto | medio | bajo
  competencia: string;
  costoUsd: number | null;
  precioUsd: number | null;
}

export interface Confianza {
  nivel: Nivel;
  puntos: number; // 0 a 100, para la barra
  motivos: { texto: string; favorable: boolean }[];
}

const VALOR: Record<string, number> = { alto: 2, medio: 1, bajo: 0 };

export function margenEstimado(costoUsd: number | null, precioUsd: number | null): number | null {
  if (costoUsd === null || precioUsd === null || precioUsd <= 0 || costoUsd < 0) return null;
  return ((precioUsd - costoUsd) / precioUsd) * 100;
}

export function evaluarConfianza(d: DatosRecomendacion): Confianza {
  const motivos: Confianza["motivos"] = [];
  let puntos = 0;

  // Evidencia: lo que más pesa. Sin fuentes nunca puede ser "alta".
  if (d.fuentes >= 3) {
    puntos += 40;
    motivos.push({ texto: `Respaldado por ${d.fuentes} fuentes`, favorable: true });
  } else if (d.fuentes >= 1) {
    puntos += 20;
    motivos.push({ texto: d.fuentes === 1 ? "Solo 1 fuente de evidencia" : `${d.fuentes} fuentes de evidencia`, favorable: d.fuentes >= 2 });
  } else {
    motivos.push({ texto: "Sin fuentes: tomalo como una idea, no como un dato", favorable: false });
  }

  const demanda = VALOR[d.demanda] ?? 0;
  puntos += demanda * 12;
  motivos.push({ texto: `Demanda estimada ${d.demanda}`, favorable: demanda >= 1 });

  const competencia = VALOR[d.competencia] ?? 2;
  puntos += (2 - competencia) * 8;
  motivos.push({ texto: `Competencia estimada ${d.competencia}`, favorable: competencia <= 1 });

  const margen = margenEstimado(d.costoUsd, d.precioUsd);
  if (margen === null) {
    motivos.push({ texto: "Sin precios para calcular el margen", favorable: false });
  } else {
    puntos += margen >= 40 ? 12 : margen >= 20 ? 6 : 0;
    motivos.push({ texto: `Margen estimado ${Math.round(margen)}% antes de envío e impuestos`, favorable: margen >= 30 });
  }

  if (d.riesgos > 0) {
    puntos -= Math.min(d.riesgos, 3) * 4;
    motivos.push({ texto: d.riesgos === 1 ? "1 riesgo identificado" : `${d.riesgos} riesgos identificados`, favorable: false });
  }

  puntos = Math.max(0, Math.min(100, puntos));
  let nivel: Nivel = puntos >= 65 ? "alto" : puntos >= 40 ? "medio" : "bajo";
  if (d.fuentes === 0 && nivel === "alto") nivel = "medio";
  return { nivel, puntos, motivos };
}
