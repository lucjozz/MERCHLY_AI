"use client";

/** "Tengo Bs 2.000, ¿qué vendo?" (docs/004-Backend/06, sección 2.1). Propuesta: no se compra nada. */
import { useMemo, useState } from "react";
import Link from "next/link";
import { AlertTriangle, PiggyBank, ShoppingCart, TrendingUp } from "lucide-react";
import Card from "@/components/ui/Card";
import { CAMPO, ETIQUETA_CAMPO } from "@/components/ui/estilos";
import { armarPlan, LOTE_MAX, LOTE_MIN, RESERVA_PCT, TOPE_POR_PRODUCTO_PCT, type Candidato } from "@/lib/plan-compra";
import { formatearPrecioLocal } from "@/lib/moneda";

interface Props {
  candidatos: Candidato[];
  presupuestoInicial: number | null;
  moneda: string;
  tipoCambio: number;
  envioUsd: number;
  impuestosPct: number;
}

export default function PlanDeCompra({ candidatos, presupuestoInicial, moneda, tipoCambio, envioUsd, impuestosPct }: Props) {
  const [presupuesto, setPresupuesto] = useState(presupuestoInicial ? String(presupuestoInicial) : "2000");
  const valor = Number(presupuesto.replace(/\./g, "").replace(",", "."));
  const plan = useMemo(
    () => armarPlan(candidatos, { presupuesto: valor, tipoCambio, envioUsd, impuestosPct }),
    [candidatos, valor, tipoCambio, envioUsd, impuestosPct]
  );
  const p = (n: number) => formatearPrecioLocal(n, moneda);
  const simbolo = moneda === "USD" ? "US$" : "Bs";

  return (
    <div className="space-y-6">
      <Card>
        <label htmlFor="pc-presupuesto" className={ETIQUETA_CAMPO}>¿Cuánto tenés para tu primera compra? ({simbolo})</label>
        <input id="pc-presupuesto" inputMode="decimal" value={presupuesto} onChange={(e) => setPresupuesto(e.target.value)} className={`${CAMPO} max-w-xs text-lg`} />
        <p className="mt-3 text-xs text-texto-3">
          Reglas para arriesgar poco: {RESERVA_PCT}% queda de reserva, nunca más del {TOPE_POR_PRODUCTO_PCT}% en un solo producto,
          lotes de prueba de {LOTE_MIN} a {LOTE_MAX} unidades. El costo incluye el envío y los impuestos de tu perfil.
        </p>
      </Card>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {[
          { icono: ShoppingCart, etiqueta: "Invertís", valor: p(plan.invertido) },
          { icono: PiggyBank, etiqueta: "Reserva", valor: p(plan.reserva) },
          { icono: TrendingUp, etiqueta: "Ganancia estimada", valor: p(plan.gananciaEstimada) },
          { icono: PiggyBank, etiqueta: "Te queda libre", valor: p(plan.libre) },
        ].map(({ icono: Icono, etiqueta, valor: v }) => (
          <div key={etiqueta} className="rounded-2xl border border-borde bg-superficie p-4">
            <p className="flex items-center gap-1.5 text-xs text-texto-2"><Icono className="h-3.5 w-3.5" aria-hidden="true" /> {etiqueta}</p>
            <p className="mt-1 text-lg font-semibold tabular-nums text-texto">{v}</p>
          </div>
        ))}
      </div>

      {plan.avisos.map((a) => (
        <p key={a} className="flex items-start gap-2 rounded-xl border border-ambar-borde bg-ambar-fondo/40 px-3 py-2 text-sm text-texto">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-ambar" aria-hidden="true" /> {a}
        </p>
      ))}

      {plan.lineas.length > 0 && (
        <ol className="space-y-3">
          {plan.lineas.map((l, i) => (
            <li key={l.id} className="rounded-2xl border border-borde bg-superficie p-4">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <p className="font-semibold text-texto">{i + 1}. {l.nombre}</p>
                <p className="text-sm tabular-nums text-texto">{l.unidades} u. × {p(l.costoUnidad)} = <strong>{p(l.inversion)}</strong></p>
              </div>
              <p className="mt-1 text-xs text-texto-2">{l.motivo}</p>
              <p className="mt-2 text-sm text-verde">Si vendés todo: ganás aprox. {p(l.gananciaEstimada)}</p>
              <Link href={`/productos/${l.id}`} className="mt-2 inline-block text-xs text-acento-claro hover:underline">Ver la evidencia</Link>
            </li>
          ))}
        </ol>
      )}
      <p className="text-xs text-texto-3">Es una propuesta con estimaciones: confirmá precios y costos con tu proveedor antes de comprar. Nada se compra desde acá.</p>
    </div>
  );
}
