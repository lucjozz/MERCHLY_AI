import Link from "next/link";
import { BookOpen, Compass, LifeBuoy, MessageCircle, ShieldCheck } from "lucide-react";
import PageHeader from "@/components/ui/PageHeader";
import Card from "@/components/ui/Card";

export const dynamic = "force-dynamic";

const NUMERO = (process.env.NEXT_PUBLIC_SOPORTE_WHATSAPP ?? "").replace(/\D/g, "");

const PREGUNTAS: [string, string][] = [
  ["¿Cómo encuentro productos para vender?", "En Productos escribí una categoría (por ejemplo, \"mochilas antirrobo\") y elegí tu país. La IA te sugiere productos con demanda, competencia, precios estimados y riesgos."],
  ["¿La IA decide por mí?", "No. La IA solo recomienda. Vos aprobás o descartás cada producto, y esa decisión queda guardada con tu motivo."],
  ["¿Cómo veo los precios en bolivianos?", "En Configuración elegí \"Bolivianos\". Usamos el dólar oficial del BCB del día; si comprás dólares a otro precio, cargá tu propio tipo de cambio."],
  ["¿Por dónde empiezo si nunca vendí?", "Mirá la lista \"Tu primera venta en 7 pasos\" en el inicio y usá el Plan de compra: le decís cuánto tenés y te arma una primera compra de riesgo bajo."],
  ["¿Cómo calculo si me conviene un producto?", "En el detalle del producto está la calculadora de margen: cargá tu costo, el envío y los impuestos, y ves cuánto ganás por unidad."],
  ["¿Dónde se guardan mis campañas?", "En Mis campañas. Cada campaña que generás se guarda sola; podés editar los textos y compartirlos por WhatsApp o email."],
  ["¿MERCHLY publica en mis redes?", "No publica nada por su cuenta. Copiás o compartís el texto y vos decidís dónde y cuándo publicarlo."],
  ["¿Cómo sumo a mi socio o a un empleado?", "Si sos el administrador, en Equipo creás una invitación y le mandás el link. Elegís qué rol tiene."],
  ["¿Qué significa \"Simulado\"?", "Que ese resultado se generó sin IA real (modo de prueba). No lo uses para decisiones reales."],
  ["¿Mis datos los ven otros negocios?", "No. Cada negocio está aislado: ni otros clientes ni sus empleados pueden ver tus productos, decisiones o campañas."],
];

// Glosario en criollo (docs/004-Backend/06, sección 2.2).
const GLOSARIO: [string, string][] = [
  ["Margen", "Lo que te queda de cada venta, en %. Si vendés a Bs 100 y te costó Bs 70 puesto acá, tu margen es 30%."],
  ["Costo puesto", "Lo que te cuesta el producto ya en tus manos: precio del proveedor + envío + aduana + despachante."],
  ["CIF", "Precio del proveedor + flete + seguro. Es la base sobre la que la aduana calcula los impuestos."],
  ["Gravamen arancelario (GA)", "Impuesto de aduana que depende del tipo de producto (de 0% a 40%). Lo confirma tu despachante."],
  ["Stock", "Las unidades que tenés para vender. \"Disponibles\" es el stock menos lo reservado por pedidos sin pagar."],
  ["Catálogo público", "Los productos que publicaste: lo único que ve el asistente para responder a tus clientes. Nunca ve tus costos."],
  ["Reserva", "Unidades apartadas por un pedido que todavía no se pagó. Si no pagan a tiempo, vuelven solas al stock."],
];

// Guías cortas. Orientativas: no son asesoramiento legal ni tributario.
const GUIAS: [string, string[]][] = [
  ["Importar por courier", [
    "Pedí al proveedor el precio, el peso y las medidas del paquete.",
    "Cotizá el envío con 2 o 3 couriers (incluí el desaduanizado).",
    "Usá la calculadora del producto para ver el costo puesto con gravamen e IVA.",
    "Empezá con un lote chico de prueba antes de comprar en cantidad.",
  ]],
  ["Sacar el NIT", [
    "Se tramita en el Servicio de Impuestos Nacionales (SIN), en línea o en sus oficinas.",
    "Necesitás tu carnet de identidad y una factura de luz o agua de tu domicilio.",
    "Elegí el régimen que corresponde a tu volumen de ventas: preguntale a un contador.",
  ]],
  ["Ponerle precio a un producto", [
    "Partí del costo puesto, no del precio del proveedor.",
    "Sumá la comisión de cobro (QR o tarjeta) y el envío al cliente si lo pagás vos.",
    "Mirá a cuánto lo venden otros en Marketplace y en tiendas de tu ciudad.",
    "Buscá un margen de al menos 30% para cubrir imprevistos.",
  ]],
];

export default function Ayuda() {
  return (
    <>
      <PageHeader titulo="Ayuda" icono={LifeBuoy} descripcion="Respuestas rápidas a las dudas más comunes." />
      <div className="grid gap-6 lg:grid-cols-[1fr_320px]">
        <div className="space-y-3">
          {PREGUNTAS.map(([pregunta, respuesta]) => (
            <details key={pregunta} className="group rounded-2xl border border-borde bg-superficie p-4 open:border-borde-fuerte">
              <summary className="cursor-pointer list-none font-medium text-texto marker:hidden">
                <span className="mr-2 inline-block text-acento-claro transition-transform group-open:rotate-90">›</span>
                {pregunta}
              </summary>
              <p className="mt-2 pl-5 text-sm leading-relaxed text-texto-2">{respuesta}</p>
            </details>
          ))}
          <h2 className="flex items-center gap-2 pt-6 text-base font-semibold text-texto"><BookOpen className="h-4 w-4 text-acento-claro" aria-hidden="true" /> Glosario en criollo</h2>
          <dl className="grid gap-3 sm:grid-cols-2">
            {GLOSARIO.map(([termino, definicion]) => (
              <div key={termino} className="rounded-2xl border border-borde bg-superficie p-4">
                <dt className="font-medium text-texto">{termino}</dt>
                <dd className="mt-1 text-sm leading-relaxed text-texto-2">{definicion}</dd>
              </div>
            ))}
          </dl>
          <h2 className="flex items-center gap-2 pt-6 text-base font-semibold text-texto"><Compass className="h-4 w-4 text-ambar" aria-hidden="true" /> Guías cortas</h2>
          <div className="grid gap-3 md:grid-cols-3">
            {GUIAS.map(([titulo, pasos]) => (
              <div key={titulo} className="rounded-2xl border border-borde bg-superficie p-4">
                <p className="font-medium text-texto">{titulo}</p>
                <ol className="mt-2 list-decimal space-y-1 pl-5 text-sm text-texto-2">
                  {pasos.map((paso) => <li key={paso}>{paso}</li>)}
                </ol>
              </div>
            ))}
          </div>
          <p className="text-xs text-texto-3">Las guías son orientativas: no reemplazan a un contador, un despachante ni un abogado.</p>
        </div>
        <div className="space-y-4">
        <Card className="h-fit">
          <p className="flex items-center gap-2 font-semibold text-texto">
            <MessageCircle className="h-4 w-4 text-verde" aria-hidden="true" /> ¿No encontrás lo que buscás?
          </p>
          {NUMERO ? (
            <>
              <p className="mt-2 text-sm text-texto-2">Escribinos por WhatsApp y te ayudamos.</p>
              <a
                href={`https://wa.me/${NUMERO}?text=${encodeURIComponent("Hola, necesito ayuda con MERCHLY AI.")}`}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-4 inline-flex w-full items-center justify-center gap-2 rounded-lg bg-verde px-4 py-2.5 text-sm font-semibold text-fondo"
              >
                <MessageCircle className="h-4 w-4" aria-hidden="true" /> Escribir por WhatsApp
              </a>
            </>
          ) : (
            <p className="mt-2 text-sm text-texto-2">El canal de soporte por WhatsApp todavía no está configurado. Consultá con el administrador de tu negocio.</p>
          )}
        </Card>
        <Link href="/seguridad" className="flex items-center gap-2 rounded-2xl border border-borde bg-superficie p-4 text-sm text-texto hover:border-acento-borde">
          <ShieldCheck className="h-4 w-4 text-verde" aria-hidden="true" /> Cómo protegemos tu negocio
        </Link>
        </div>
      </div>
    </>
  );
}
