"use client";

/** "Agregar a mi inventario" desde un producto aprobado (docs/004-Backend/06, sección 1.2). */
import { useState } from "react";
import Link from "next/link";
import { Boxes, Check, Loader2 } from "lucide-react";
import { BOTON_PRIMARIO } from "@/components/ui/estilos";
import { fetchJson } from "@/lib/api/cliente";

export default function AgregarAInventario({ productoId }: { productoId: string }) {
  const [estado, setEstado] = useState<"listo" | "ocupado" | "hecho">("listo");
  const [error, setError] = useState<string | null>(null);

  async function agregar() {
    setEstado("ocupado");
    setError(null);
    try {
      await fetchJson(`/inventario/desde-candidato/${productoId}`, { method: "POST" });
      setEstado("hecho");
    } catch (e) {
      setError(e instanceof Error ? e.message : "No se pudo agregar.");
      setEstado("listo");
    }
  }

  if (estado === "hecho") {
    return (
      <p className="flex flex-wrap items-center gap-2 text-sm text-verde">
        <Check className="h-4 w-4" aria-hidden="true" /> Agregado a tu inventario (oculto y sin stock).
        <Link href="/inventario" className="text-acento-claro underline">Completalo y publicalo</Link>
      </p>
    );
  }
  return (
    <div>
      <button type="button" onClick={agregar} disabled={estado === "ocupado"} className={BOTON_PRIMARIO}>
        {estado === "ocupado" ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <Boxes className="h-4 w-4" aria-hidden="true" />}
        Agregar a mi inventario
      </button>
      {error && <p role="alert" className="mt-2 text-sm text-rojo">{error}</p>}
    </div>
  );
}
