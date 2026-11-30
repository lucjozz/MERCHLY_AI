"use client";

/**
 * Conectar WhatsApp, Instagram, Messenger y Yango (docs/007-Agentes/09, secciones 3.1 y 3.6).
 * El token se guarda cifrado y nunca vuelve a mostrarse (solo los últimos 4 caracteres).
 */
import { useState } from "react";
import { useRouter } from "next/navigation";
import { CheckCircle2, Loader2, Plug, Trash2, Truck } from "lucide-react";
import { BOTON_PRIMARIO, BOTON_SECUNDARIO, CAMPO } from "@/components/ui/estilos";
import { fetchJson } from "@/lib/api/cliente";

export interface CanalConectado {
  id: string;
  canal: "whatsapp" | "messenger" | "instagram" | "yango";
  identificador: string;
  nombre: string | null;
  activo: boolean;
  token_final: string;
}

const CANALES = {
  whatsapp: {
    titulo: "WhatsApp Business",
    identificador: "ID del número (Phone number ID)",
    ayuda: "En Meta for Developers → WhatsApp → Configuración de la API. Podés usar el mismo número que ya tenés en la app de WhatsApp Business.",
  },
  instagram: {
    titulo: "Instagram",
    identificador: "ID de la cuenta de Instagram",
    ayuda: "Cuenta profesional de Instagram vinculada a tu página de Facebook.",
  },
  messenger: {
    titulo: "Facebook Messenger",
    identificador: "ID de la página de Facebook",
    ayuda: "Lo encontrás en tu página → Información → ID de la página.",
  },
  yango: {
    titulo: "Yango Delivery (envíos)",
    identificador: "ID de cliente corporativo de Yango",
    ayuda: "Te lo da Yango al abrir tu cuenta de empresa. El asistente solo COTIZA: el envío lo pedís vos.",
  },
} as const;

type Canal = keyof typeof CANALES;

export default function PanelCanales({ conectados, puedeEditar, webhookUrl }: { conectados: CanalConectado[]; puedeEditar: boolean; webhookUrl: string }) {
  const router = useRouter();
  const [abierto, setAbierto] = useState<Canal | null>(null);
  const [form, setForm] = useState({ identificador: "", token: "", nombre: "", lat: "", lon: "" });
  const [trabajando, setTrabajando] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function conectar(canal: Canal) {
    setTrabajando(true);
    setError(null);
    try {
      await fetchJson("/canales", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          canal,
          identificador: form.identificador.trim(),
          token: form.token.trim(),
          nombre: form.nombre.trim() || null,
          ...(canal === "yango" ? { origen_lat: Number(form.lat), origen_lon: Number(form.lon) } : {}),
        }),
      });
      setAbierto(null);
      setForm({ identificador: "", token: "", nombre: "", lat: "", lon: "" });
      router.refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "No se pudo conectar.");
    } finally {
      setTrabajando(false);
    }
  }

  async function desconectar(id: string) {
    if (!confirm("¿Desconectar esta cuenta? El asistente deja de responder por ahí.")) return;
    setTrabajando(true);
    try {
      await fetchJson(`/canales/${id}`, { method: "DELETE" });
      router.refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "No se pudo desconectar.");
    } finally {
      setTrabajando(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="rounded-2xl border border-borde bg-superficie p-4 text-sm text-texto-2">
        Para que lleguen los mensajes, en tu app de Meta configurá el webhook con esta dirección:{" "}
        <code className="break-all rounded bg-fondo px-1.5 py-0.5 text-texto">{webhookUrl}</code>. El token de verificación te lo pasa el equipo de MERCHLY.
      </div>
      {error && <p role="alert" className="text-sm text-rojo">{error}</p>}
      <ul className="grid gap-4 md:grid-cols-2">
        {(Object.keys(CANALES) as Canal[]).map((canal) => {
          const info = CANALES[canal];
          const actual = conectados.find((c) => c.canal === canal);
          const Icono = canal === "yango" ? Truck : Plug;
          return (
            <li key={canal} className="rounded-2xl border border-borde bg-superficie p-5">
              <div className="flex items-start justify-between gap-3">
                <p className="flex items-center gap-2 font-semibold text-texto"><Icono className="h-4 w-4 text-acento-claro" aria-hidden="true" /> {info.titulo}</p>
                {actual && <span className="inline-flex items-center gap-1 text-xs text-verde"><CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" /> Conectado</span>}
              </div>
              {actual ? (
                <div className="mt-3 text-sm text-texto-2">
                  <p className="break-all">{actual.nombre ?? actual.identificador} · token {actual.token_final}</p>
                  {puedeEditar && (
                    <button type="button" onClick={() => desconectar(actual.id)} disabled={trabajando} className={`mt-3 ${BOTON_SECUNDARIO}`}>
                      <Trash2 className="h-4 w-4" aria-hidden="true" /> Desconectar
                    </button>
                  )}
                </div>
              ) : abierto === canal ? (
                <form className="mt-3 space-y-2" onSubmit={(e) => { e.preventDefault(); conectar(canal); }}>
                  <p className="text-xs text-texto-3">{info.ayuda}</p>
                  <label className="block text-sm text-texto-2">
                    {info.identificador}
                    <input required minLength={3} maxLength={64} pattern="[A-Za-z0-9_\-]+" value={form.identificador} onChange={(e) => setForm({ ...form, identificador: e.target.value })} className={`mt-1 ${CAMPO}`} />
                  </label>
                  <label className="block text-sm text-texto-2">
                    Token de acceso
                    <input required type="password" minLength={10} maxLength={1000} autoComplete="off" value={form.token} onChange={(e) => setForm({ ...form, token: e.target.value })} className={`mt-1 ${CAMPO}`} />
                  </label>
                  {canal === "yango" ? (
                    <div className="grid grid-cols-2 gap-2">
                      <label className="block text-sm text-texto-2">
                        Latitud del local
                        <input required inputMode="decimal" placeholder="-17.7833" value={form.lat} onChange={(e) => setForm({ ...form, lat: e.target.value })} className={`mt-1 ${CAMPO}`} />
                      </label>
                      <label className="block text-sm text-texto-2">
                        Longitud del local
                        <input required inputMode="decimal" placeholder="-63.1821" value={form.lon} onChange={(e) => setForm({ ...form, lon: e.target.value })} className={`mt-1 ${CAMPO}`} />
                      </label>
                      <p className="col-span-2 text-xs text-texto-3">En Google Maps, mantené apretado tu local y copiá los dos números.</p>
                    </div>
                  ) : (
                    <label className="block text-sm text-texto-2">
                      Nombre para reconocerla (opcional)
                      <input maxLength={120} value={form.nombre} onChange={(e) => setForm({ ...form, nombre: e.target.value })} className={`mt-1 ${CAMPO}`} />
                    </label>
                  )}
                  <div className="flex flex-wrap gap-2 pt-1">
                    <button type="submit" disabled={trabajando} className={BOTON_PRIMARIO}>
                      {trabajando && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />} Conectar
                    </button>
                    <button type="button" onClick={() => setAbierto(null)} className={BOTON_SECUNDARIO}>Cancelar</button>
                  </div>
                </form>
              ) : (
                <div className="mt-3">
                  <p className="text-sm text-texto-2">{info.ayuda}</p>
                  {puedeEditar && (
                    <button type="button" onClick={() => { setAbierto(canal); setError(null); }} className={`mt-3 ${BOTON_SECUNDARIO}`}>
                      Conectar
                    </button>
                  )}
                </div>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
