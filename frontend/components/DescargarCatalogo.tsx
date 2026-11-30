"use client";

/** Catálogo diseñado en PDF e imagen (docs/007-Agentes/08, sección 3.2). Se descarga; nunca se publica solo. */
import { useState } from "react";
import { Download, FileText, Image as ImagenIcono, Loader2 } from "lucide-react";
import { BOTON_SECUNDARIO } from "@/components/ui/estilos";
import { MENSAJE_SIN_CONEXION, mensajeDeError } from "@/lib/api/errores";

const FORMATOS = [
  { valor: "pdf", etiqueta: "PDF para imprimir o mandar", icono: FileText, extension: "pdf" },
  { valor: "historia", etiqueta: "Imagen para estado/historia", icono: ImagenIcono, extension: "png" },
  { valor: "post", etiqueta: "Imagen cuadrada para post", icono: ImagenIcono, extension: "png" },
] as const;

export default function DescargarCatalogo() {
  const [cargando, setCargando] = useState<string | null>(null);
  const [agotados, setAgotados] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function descargar(formato: (typeof FORMATOS)[number]) {
    setCargando(formato.valor);
    setError(null);
    try {
      const r = await fetch(`/api/backend/inventario/catalogo-diseno?formato=${formato.valor}&incluir_agotados=${agotados}`);
      if (!r.ok) {
        const cuerpo = await r.json().catch(() => null);
        throw new Error(mensajeDeError(r.status, cuerpo?.detail, r.headers.get("retry-after")));
      }
      const url = URL.createObjectURL(await r.blob());
      const enlace = document.createElement("a");
      enlace.href = url;
      enlace.download = `catalogo-${formato.valor}.${formato.extension}`;
      enlace.click();
      setTimeout(() => URL.revokeObjectURL(url), 10_000);
    } catch (e) {
      setError(e instanceof TypeError ? MENSAJE_SIN_CONEXION : (e as Error).message);
    } finally {
      setCargando(null);
    }
  }

  return (
    <section className="mb-6 rounded-2xl border border-borde bg-superficie p-5">
      <h2 className="font-semibold text-texto">Catálogo con diseño</h2>
      <p className="mt-1 text-sm text-texto-2">
        Con tus productos publicados, sus fotos y precios. El diseño es propio de tu negocio. Lo descargás y lo mandás vos.
      </p>
      <div className="mt-4 flex flex-wrap gap-2">
        {FORMATOS.map((f) => {
          const Icono = cargando === f.valor ? Loader2 : f.icono;
          return (
            <button key={f.valor} type="button" disabled={cargando !== null} onClick={() => descargar(f)} className={BOTON_SECUNDARIO}>
              <Icono className={`h-4 w-4 ${cargando === f.valor ? "animate-spin" : ""}`} aria-hidden="true" />
              {f.etiqueta}
              <Download className="h-3.5 w-3.5 text-texto-3" aria-hidden="true" />
            </button>
          );
        })}
      </div>
      <label className="mt-3 flex items-center gap-2 text-sm text-texto-2">
        <input type="checkbox" checked={agotados} onChange={(e) => setAgotados(e.target.checked)} className="h-4 w-4" />
        Incluir productos agotados
      </label>
      {error && <p role="alert" className="mt-3 text-sm text-rojo">{error}</p>}
    </section>
  );
}
