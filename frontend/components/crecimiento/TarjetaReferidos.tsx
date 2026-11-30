"use client";

/** Código de referido (docs/004-Backend/06, sección 4.1). El premio llega con los planes pagos. */
import { useState } from "react";
import { Check, Copy, Gift, MessageCircle } from "lucide-react";
import { BOTON_SECUNDARIO } from "@/components/ui/estilos";

export default function TarjetaReferidos({ codigo, sumados }: { codigo: string; sumados: number }) {
  const [copiado, setCopiado] = useState(false);
  // El link se arma al hacer clic: así el servidor y el navegador dibujan lo mismo (sin error de hidratación).
  const link = () => `${window.location.origin}/login?ref=${codigo}`;

  function mandarPorWhatsApp() {
    const mensaje = `Te recomiendo MERCHLY AI para encontrar qué vender y atender a tus clientes: ${link()}`;
    window.open(`https://wa.me/?text=${encodeURIComponent(mensaje)}`, "_blank", "noopener,noreferrer");
  }

  async function copiar() {
    try {
      await navigator.clipboard.writeText(link());
      setCopiado(true);
      setTimeout(() => setCopiado(false), 2000);
    } catch {
      setCopiado(false);
    }
  }

  return (
    <div className="rounded-2xl border border-borde bg-superficie p-5">
      <p className="flex items-center gap-2 font-semibold text-texto"><Gift className="h-4 w-4 text-ambar" aria-hidden="true" /> Invitá a otro emprendedor</p>
      <p className="mt-1 text-sm text-texto-2">
        Cuando estén los planes pagos, por cada negocio que se sume con tu link ganás un mes gratis. Ya se sumaron: <strong className="text-texto">{sumados}</strong>.
      </p>
      <p className="mt-3 font-mono text-lg tracking-widest text-texto">{codigo}</p>
      <div className="mt-3 flex flex-wrap gap-2">
        <button type="button" onClick={copiar} className={BOTON_SECUNDARIO}>
          {copiado ? <Check className="h-4 w-4 text-verde" aria-hidden="true" /> : <Copy className="h-4 w-4" aria-hidden="true" />}
          {copiado ? "Copiado" : "Copiar link"}
        </button>
        <button type="button" onClick={mandarPorWhatsApp} className={BOTON_SECUNDARIO}>
          <MessageCircle className="h-4 w-4" aria-hidden="true" /> Mandar por WhatsApp
        </button>
      </div>
    </div>
  );
}
