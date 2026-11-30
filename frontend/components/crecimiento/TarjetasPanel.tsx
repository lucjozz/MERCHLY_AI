/** Tarjetas del panel: primera venta, aciertos y tendencias (docs/004-Backend/06). */
import Link from "next/link";
import { CheckCircle2, Circle, Flame, Target } from "lucide-react";
import Card, { TituloCard } from "@/components/ui/Card";
import type { Aciertos, Paso, Tendencia } from "@/lib/api/crecimiento";

export function PrimeraVenta({ pasos }: { pasos: Paso[] }) {
  const hechos = pasos.filter((p) => p.hecho).length;
  if (pasos.length === 0 || hechos === pasos.length) return null;
  const siguiente = pasos.find((p) => !p.hecho);
  return (
    <Card as="section" aria-label="Tu primera venta">
      <TituloCard descripcion={`Llevás ${hechos} de ${pasos.length} pasos. Seguí por el próximo.`}>Tu primera venta en 7 pasos</TituloCard>
      <div className="mb-4 h-2 overflow-hidden rounded-full bg-fondo" role="progressbar" aria-valuenow={hechos} aria-valuemin={0} aria-valuemax={pasos.length} aria-label="Avance">
        <div className="h-full rounded-full bg-verde transition-all" style={{ width: `${(hechos / pasos.length) * 100}%` }} />
      </div>
      <ol className="grid gap-2 sm:grid-cols-2">
        {pasos.map((p, i) => (
          <li key={p.clave}>
            <Link
              href={p.enlace}
              className={`flex items-center gap-2 rounded-lg px-2 py-2 text-sm transition-colors hover:bg-superficie-2 ${
                p.clave === siguiente?.clave ? "font-medium text-texto" : p.hecho ? "text-texto-3 line-through" : "text-texto-2"
              }`}
            >
              {p.hecho ? <CheckCircle2 className="h-4 w-4 shrink-0 text-verde" aria-hidden="true" /> : <Circle className="h-4 w-4 shrink-0" aria-hidden="true" />}
              <span>{i + 1}. {p.titulo}</span>
              <span className="sr-only">{p.hecho ? "(hecho)" : "(pendiente)"}</span>
            </Link>
          </li>
        ))}
      </ol>
    </Card>
  );
}

export function HistorialAciertos({ aciertos }: { aciertos: Aciertos | null }) {
  if (!aciertos || aciertos.aprobados === 0) return null;
  const { aprobados, en_inventario, vendidos, con_margen } = aciertos;
  return (
    <Card as="section" aria-label="Tus aciertos">
      <TituloCard descripcion="Lo que pasó con los productos que aprobaste.">
        <span className="inline-flex items-center gap-2"><Target className="h-4 w-4 text-acento-claro" aria-hidden="true" /> Tus aciertos</span>
      </TituloCard>
      <p className="text-sm text-texto">
        De los <strong>{aprobados}</strong> productos que aprobaste, <strong>{en_inventario}</strong> llegaron a tu inventario,{" "}
        <strong>{vendidos}</strong> ya vendieron y <strong className="text-verde">{con_margen}</strong> te dejaron ganancia.
      </p>
      <dl className="mt-4 grid grid-cols-4 gap-2 text-center">
        {[
          ["Aprobados", aprobados],
          ["En inventario", en_inventario],
          ["Vendidos", vendidos],
          ["Con ganancia", con_margen],
        ].map(([etiqueta, valor]) => (
          <div key={etiqueta} className="rounded-xl bg-fondo p-2">
            <dt className="text-[11px] text-texto-2">{etiqueta}</dt>
            <dd className="text-lg font-semibold tabular-nums text-texto">{valor}</dd>
          </div>
        ))}
      </dl>
    </Card>
  );
}

export function Tendencias({ tendencias }: { tendencias: Tendencia[] }) {
  return (
    <Card as="section" aria-label="Lo más buscado esta semana">
      <TituloCard descripcion="Lo que más investigaron los negocios de tu país estos 7 días. Anónimo: nunca se muestra quién.">
        <span className="inline-flex items-center gap-2"><Flame className="h-4 w-4 text-ambar" aria-hidden="true" /> Lo más buscado esta semana</span>
      </TituloCard>
      {tendencias.length === 0 ? (
        <p className="text-sm text-texto-2">Todavía no hay suficientes negocios buscando lo mismo. Para cuidar la privacidad, solo mostramos lo que buscaron al menos 3 negocios distintos.</p>
      ) : (
        <ol className="space-y-1.5">
          {tendencias.map((t) => (
            <li key={t.categoria}>
              <Link href={`/productos?buscar=${encodeURIComponent(t.categoria)}`} className="flex items-center gap-3 rounded-lg px-2 py-1.5 text-sm text-texto hover:bg-superficie-2">
                <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-ambar-fondo text-xs font-semibold text-ambar">{t.puesto}</span>
                <span className="capitalize">{t.categoria}</span>
              </Link>
            </li>
          ))}
        </ol>
      )}
    </Card>
  );
}
