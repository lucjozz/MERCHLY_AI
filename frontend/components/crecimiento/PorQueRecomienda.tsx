/** "Por qué te lo recomienda" (docs/004-Backend/06, sección 1.1): reglas visibles, sin cajas negras. */
import { CircleCheck, CircleAlert, Lightbulb } from "lucide-react";
import Card, { TituloCard } from "@/components/ui/Card";
import Badge from "@/components/ui/Badge";
import { evaluarConfianza, type DatosRecomendacion } from "@/lib/confianza";

const TONO = { alto: "verde", medio: "ambar", bajo: "rojo" } as const;

export default function PorQueRecomienda({ datos }: { datos: DatosRecomendacion }) {
  const c = evaluarConfianza(datos);
  return (
    <Card>
      <TituloCard
        descripcion="Cómo llegamos a esta sugerencia. Vos decidís."
        accion={<Badge tono={TONO[c.nivel]} punto>Confianza {c.nivel}</Badge>}
      >
        <span className="inline-flex items-center gap-2"><Lightbulb className="h-4 w-4 text-ambar" aria-hidden="true" /> Por qué te lo recomienda</span>
      </TituloCard>
      <div className="mb-4 h-2 overflow-hidden rounded-full bg-fondo" role="meter" aria-valuenow={c.puntos} aria-valuemin={0} aria-valuemax={100} aria-label="Nivel de confianza">
        <div className={`h-full rounded-full ${c.nivel === "alto" ? "bg-verde" : c.nivel === "medio" ? "bg-ambar" : "bg-rojo"}`} style={{ width: `${Math.max(c.puntos, 6)}%` }} />
      </div>
      <ul className="space-y-2">
        {c.motivos.map((m) => (
          <li key={m.texto} className="flex items-start gap-2 text-sm">
            {m.favorable ? <CircleCheck className="mt-0.5 h-4 w-4 shrink-0 text-verde" aria-hidden="true" /> : <CircleAlert className="mt-0.5 h-4 w-4 shrink-0 text-ambar" aria-hidden="true" />}
            <span className="text-texto">{m.texto}</span>
          </li>
        ))}
      </ul>
    </Card>
  );
}
