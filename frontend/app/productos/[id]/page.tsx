import { obtenerProductoCandidato } from "@/lib/api/productos-candidatos";
import AccionesDecision from "@/components/AccionesDecision";
import CampanaMarketingPanel from "@/components/CampanaMarketing";
import CalculadoraMargen from "@/components/CalculadoraMargen";
import EnlacesProveedor from "@/components/EnlacesProveedor";
import PorQueRecomienda from "@/components/crecimiento/PorQueRecomienda";
import AgregarAInventario from "@/components/crecimiento/AgregarAInventario";
import { obtenerUsuarioActual } from "@/lib/api/usuario";
import { obtenerOrganizacion, type Organizacion } from "@/lib/api/organizacion";
import { obtenerTipoCambioBcb, tipoCambioEfectivo, type TipoCambioBcb } from "@/lib/api/tipo-cambio";
import { equivalenteUsd, formatearMonto, type ConfigMoneda } from "@/lib/moneda";
import Link from "next/link";
import { notFound } from "next/navigation";
import {
  ArrowLeft,
  ExternalLink,
  FileSearch,
  MapPin,
  ShieldAlert,
  Tag,
  DollarSign,
  TrendingUp,
} from "lucide-react";
import { BadgeEstado, BadgeSimulado } from "@/components/ui/Badge";
import Card, { TituloCard } from "@/components/ui/Card";
import Medidor from "@/components/ui/Medidor";
import Alerta from "@/components/ui/Alerta";
import { ENLACE } from "@/components/ui/estilos";
import {
  esProductoSimulado,
  etiquetaMercado,
  formatearFecha,
  infoEstado,
  nombreLimpio,
} from "@/lib/etiquetas";
import { mensajeDeErrorDePagina } from "@/lib/api/errores-pagina";

export const dynamic = "force-dynamic";

interface PageProps {
  params: Promise<{ id: string }>;
}

/** Solo se enlazan URLs http(s); cualquier otro texto de la IA se muestra como texto. */
function esUrlSegura(texto: string): boolean {
  try {
    const url = new URL(texto);
    return url.protocol === "https:" || url.protocol === "http:";
  } catch {
    return false;
  }
}

export default async function DetalleProducto({ params }: PageProps) {
  const { id } = await params;
  let producto;
  let organizacion: Organizacion | null = null;
  let bcb: TipoCambioBcb | null = null;
  let rol = "";

  let mensajeError: string | null = null;
  try {
    let usuario;
    [producto, organizacion, bcb, usuario] = await Promise.all([
      obtenerProductoCandidato(id),
      // Sin perfil no se bloquea la página: se muestran los precios en USD.
      obtenerOrganizacion().catch(() => null),
      obtenerTipoCambioBcb(),
      obtenerUsuarioActual().catch(() => null),
    ]);
    rol = usuario?.rol ?? "";
  } catch (e) {
    mensajeError = mensajeDeErrorDePagina(e);
  }
  if (mensajeError) {
    return (
      <div className="mx-auto max-w-md py-16">
        <Alerta>{mensajeError}</Alerta>
        <Link href="/productos" className={`mt-6 ${ENLACE}`}>
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Volver a productos
        </Link>
      </div>
    );
  }

  if (!producto) {
    notFound();
  }

  const moneda: ConfigMoneda = {
    moneda: organizacion?.moneda ?? "USD",
    tipo_cambio: tipoCambioEfectivo(organizacion?.tipo_cambio, bcb),
  };
  const fuenteCambio =
    moneda.moneda === "BOB" && moneda.tipo_cambio
      ? organizacion?.tipo_cambio
        ? `Tipo de cambio propio: Bs ${moneda.tipo_cambio} por US$ 1`
        : `Dólar oficial BCB: Bs ${moneda.tipo_cambio}${bcb?.fecha ? ` (${bcb.fecha.split("-").reverse().join("/")})` : ""}${bcb?.desactualizado ? " · puede estar desactualizado" : ""}`
      : null;
  const simulado = esProductoSimulado(producto);
  const estado = infoEstado(producto.estado);
  const margen =
    producto.precio_estimado_proveedor !== null &&
    producto.precio_sugerido_venta !== null
      ? producto.precio_sugerido_venta - producto.precio_estimado_proveedor
      : null;

  return (
    <div className="mx-auto max-w-4xl">
      <Link href="/productos" className={`mb-6 ${ENLACE}`}>
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        Volver a productos
      </Link>

      {/* Encabezado */}
      <header className="animate-aparecer">
        <div className="flex flex-wrap items-center gap-2">
          <BadgeEstado estado={producto.estado} />
          {simulado && <BadgeSimulado />}
        </div>
        <h1 className="mt-3 text-2xl font-bold leading-tight tracking-tight text-texto sm:text-3xl">
          {nombreLimpio(producto.nombre_producto)}
        </h1>
        <p className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-texto-2">
          <span className="inline-flex items-center gap-1.5">
            <Tag className="h-4 w-4" aria-hidden="true" />
            {producto.categoria}
          </span>
          <span className="inline-flex items-center gap-1.5">
            <MapPin className="h-4 w-4" aria-hidden="true" />
            {etiquetaMercado(producto.mercado_objetivo)}
          </span>
          <span>Encontrado el {formatearFecha(producto.creado_en)}</span>
        </p>
        {estado.descripcion && (
          <p className="mt-3 text-sm text-texto-2">{estado.descripcion}</p>
        )}
      </header>

      {simulado && (
        <Alerta tipo="info" className="mt-6">
          Este resultado viene de un <strong className="text-texto">proveedor simulado</strong>:
          sirve para probar el flujo, pero no refleja el mercado real.
        </Alerta>
      )}

      {/* Paso 2: evidencia */}
      <section aria-labelledby="titulo-evidencia" className="mt-8">
        <p className="text-xs font-semibold uppercase tracking-wider text-acento-claro">
          Paso 2 · Revisá la evidencia
        </p>
        <h2 id="titulo-evidencia" className="sr-only">
          Evidencia del producto
        </h2>

        <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Card className="!p-4 animate-aparecer">
            <p className="flex items-center gap-1.5 text-xs text-texto-2">
              <DollarSign className="h-3.5 w-3.5" aria-hidden="true" />
              Te cuesta (aprox.)
            </p>
            <p className="mt-2 text-lg font-semibold tabular-nums text-texto">
              {formatearMonto(producto.precio_estimado_proveedor, moneda)}
            </p>
            {equivalenteUsd(producto.precio_estimado_proveedor, moneda) && (
              <p className="text-xs text-texto-3">{equivalenteUsd(producto.precio_estimado_proveedor, moneda)}</p>
            )}
          </Card>
          <Card className="!p-4 animate-aparecer [animation-delay:60ms]">
            <p className="flex items-center gap-1.5 text-xs text-texto-2">
              <Tag className="h-3.5 w-3.5" aria-hidden="true" />
              Precio de venta sugerido
            </p>
            <p className="mt-2 text-lg font-semibold tabular-nums text-texto">
              {formatearMonto(producto.precio_sugerido_venta, moneda)}
            </p>
            {equivalenteUsd(producto.precio_sugerido_venta, moneda) && (
              <p className="text-xs text-texto-3">{equivalenteUsd(producto.precio_sugerido_venta, moneda)}</p>
            )}
          </Card>
          <Card className="!p-4 animate-aparecer [animation-delay:120ms]">
            <Medidor etiqueta="Demanda estimada" nivel={producto.nivel_demanda_estimado} sentido="favorable-alto" />
          </Card>
          <Card className="!p-4 animate-aparecer [animation-delay:180ms]">
            <Medidor etiqueta="Competencia estimada" nivel={producto.nivel_competencia_estimado} sentido="favorable-bajo" />
          </Card>
        </div>

        {margen !== null && (
          <p className="mt-3 text-sm leading-relaxed text-texto-2">
            <TrendingUp className={`mr-1.5 inline h-4 w-4 align-[-3px] ${margen > 0 ? "text-verde" : "text-ambar"}`} aria-hidden="true" />
            Ganancia bruta estimada por unidad:{" "}
            <span className={`font-semibold ${margen > 0 ? "text-verde" : "text-ambar"}`}>
              {formatearMonto(margen, moneda)}
            </span>
            {" "}<span className="text-texto-2">(antes de envío, impuestos y comisiones)</span>
          </p>
        )}

        {fuenteCambio && <p className="mt-2 text-xs text-texto-3">{fuenteCambio}</p>}

        <div className="mt-6 grid gap-4 lg:grid-cols-2">
          <PorQueRecomienda
            datos={{
              fuentes: producto.fuentes_evidencia.length,
              riesgos: producto.riesgos_identificados.length,
              demanda: producto.nivel_demanda_estimado,
              competencia: producto.nivel_competencia_estimado,
              costoUsd: producto.precio_estimado_proveedor,
              precioUsd: producto.precio_sugerido_venta,
            }}
          />
          {producto.estado === "en_catalogo" && ["admin_principal", "responsable_negocio"].includes(rol) ? (
            <div className="rounded-2xl border border-acento-borde bg-acento-hondo/30 p-5">
              <p className="font-semibold text-texto">¿Lo vas a vender?</p>
              <p className="mb-4 mt-1 text-sm text-texto-2">Pasalo a tu inventario con el precio sugerido ya convertido. Después le cargás el stock, las fotos y lo publicás.</p>
              <AgregarAInventario productoId={producto.id} />
            </div>
          ) : <div className="hidden lg:block" />}
        </div>

        <div className="mt-6 grid gap-4 lg:grid-cols-[1.4fr_1fr]">
          <CalculadoraMargen
            costoUsd={producto.precio_estimado_proveedor}
            precioUsd={producto.precio_sugerido_venta}
            envioUsd={organizacion?.costo_envio_unitario_usd ?? 0}
            impuestosPct={organizacion?.impuestos_importacion_pct ?? 0}
            moneda={moneda}
            pais={organizacion?.pais}
          />
          <EnlacesProveedor producto={producto.nombre_producto} />
        </div>

        <div className="mt-6 grid gap-4 md:grid-cols-2">
          <Card>
            <TituloCard descripcion="De dónde sacó la IA esta información.">
              <span className="inline-flex items-center gap-2">
                <FileSearch className="h-4 w-4 text-acento-claro" aria-hidden="true" />
                Fuentes
              </span>
            </TituloCard>
            {producto.fuentes_evidencia.length === 0 ? (
              <p className="text-sm leading-relaxed text-texto-2">
                La IA no trajo fuentes para este producto. Si decidís, hacelo con
                más cuidado.
              </p>
            ) : (
              <ul className="space-y-2">
                {producto.fuentes_evidencia.map((fuente, i) => (
                  <li key={i} className="min-w-0 text-sm">
                    {esUrlSegura(fuente) ? (
                      <a
                        href={fuente}
                        target="_blank"
                        rel="noopener noreferrer nofollow"
                        className="inline-flex max-w-full items-center gap-1.5 text-acento-claro hover:text-texto"
                      >
                        <span className="truncate">{fuente}</span>
                        <ExternalLink className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                      </a>
                    ) : (
                      <span className="break-words text-texto">{fuente}</span>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card>
            <TituloCard descripcion="Cosas a tener en cuenta antes de decidir.">
              <span className="inline-flex items-center gap-2">
                <ShieldAlert className="h-4 w-4 text-ambar" aria-hidden="true" />
                Riesgos
              </span>
            </TituloCard>
            {producto.riesgos_identificados.length === 0 ? (
              <p className="text-sm text-texto-2">La IA no identificó riesgos.</p>
            ) : (
              <ul className="space-y-2">
                {producto.riesgos_identificados.map((riesgo, i) => (
                  <li
                    key={i}
                    className="flex gap-2 rounded-lg border border-ambar-borde/60 bg-ambar-fondo/40 px-3 py-2 text-sm leading-relaxed text-texto"
                  >
                    <span className="mt-0.5 text-ambar" aria-hidden="true">⚠</span>
                    <span className="break-words">{riesgo}</span>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      </section>

      <AccionesDecision productoId={producto.id} estado={producto.estado} />
      <CampanaMarketingPanel productoId={producto.id} estado={producto.estado} />
    </div>
  );
}
