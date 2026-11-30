import { Wallet } from "lucide-react";
import PageHeader from "@/components/ui/PageHeader";
import Alerta from "@/components/ui/Alerta";
import PlanDeCompra from "@/components/crecimiento/PlanDeCompra";
import { listarProductosCandidatos } from "@/lib/api/productos-candidatos";
import { obtenerOrganizacion } from "@/lib/api/organizacion";
import { obtenerTipoCambioBcb, tipoCambioEfectivo } from "@/lib/api/tipo-cambio";
import { mensajeDeErrorDePagina } from "@/lib/api/errores-pagina";
import { usaBolivianos } from "@/lib/moneda";
import { nombreLimpio } from "@/lib/etiquetas";
import type { Candidato } from "@/lib/plan-compra";

export const dynamic = "force-dynamic";

/** "Tengo Bs 2.000, ¿qué vendo?" (docs/004-Backend/06, sección 2.1). */
export default async function PaginaPlanDeCompra() {
  let candidatos: Candidato[] = [];
  let datos: { presupuesto: number | null; moneda: string; tipoCambio: number; envio: number; impuestos: number } | null = null;
  let error: string | null = null;
  try {
    const [sugeridos, aprobados, organizacion, bcb] = await Promise.all([
      listarProductosCandidatos(1, 100, undefined, "candidato"),
      listarProductosCandidatos(1, 100, undefined, "en_catalogo"),
      obtenerOrganizacion(),
      obtenerTipoCambioBcb(),
    ]);
    const moneda = { moneda: organizacion.moneda, tipo_cambio: tipoCambioEfectivo(organizacion.tipo_cambio, bcb) };
    const enBs = usaBolivianos(moneda);
    datos = {
      presupuesto: organizacion.presupuesto_mensual,
      moneda: enBs ? "BOB" : "USD",
      tipoCambio: enBs ? (moneda.tipo_cambio as number) : 1,
      envio: organizacion.costo_envio_unitario_usd,
      impuestos: organizacion.impuestos_importacion_pct,
    };
    candidatos = [...aprobados.productos, ...sugeridos.productos].map((p) => ({
      id: p.id,
      nombre: nombreLimpio(p.nombre_producto),
      costoUsd: p.precio_estimado_proveedor,
      precioUsd: p.precio_sugerido_venta,
      demanda: p.nivel_demanda_estimado,
      competencia: p.nivel_competencia_estimado,
      fuentes: p.cantidad_fuentes ?? p.fuentes_evidencia?.length ?? 0,
    }));
  } catch (e) {
    error = mensajeDeErrorDePagina(e);
  }
  return (
    <>
      <PageHeader
        titulo="Plan de compra inicial"
        icono={Wallet}
        descripcion="Decinos cuánto tenés y te armamos una primera compra de riesgo bajo con los productos que encontró la IA (los descartados no entran)."
      />
      {error && <Alerta>{error}</Alerta>}
      {datos && (
        <PlanDeCompra
          candidatos={candidatos}
          presupuestoInicial={datos.presupuesto}
          moneda={datos.moneda}
          tipoCambio={datos.tipoCambio}
          envioUsd={datos.envio}
          impuestosPct={datos.impuestos}
        />
      )}
    </>
  );
}
