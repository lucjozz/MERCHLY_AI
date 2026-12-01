import { headers } from "next/headers";
import EncabezadoAtencion from "@/components/atencion/EncabezadoAtencion";
import PanelCanales, { type CanalConectado } from "@/components/atencion/PanelCanales";
import Alerta from "@/components/ui/Alerta";
import { fetchAutenticadoServidor } from "@/lib/api/servidor";
import { errorDeRespuesta } from "@/lib/api/errores";
import { obtenerUsuarioActual } from "@/lib/api/usuario";
import { mensajeDeErrorDePagina } from "@/lib/api/errores-pagina";

export const dynamic = "force-dynamic";

export default async function AtencionCanales() {
  let conectados: CanalConectado[] = [];
  let puedeEditar = false;
  let error: string | null = null;
  try {
    const [usuario, r] = await Promise.all([obtenerUsuarioActual(), fetchAutenticadoServidor("/canales")]);
    if (!r.ok) throw await errorDeRespuesta(r);
    conectados = await r.json();
    puedeEditar = ["admin_principal", "responsable_negocio"].includes(usuario.rol);
  } catch (e) {
    error = mensajeDeErrorDePagina(e);
  }
  // El dominio sale de la configuración (APP_URL), no del encabezado Host, que el visitante puede falsificar.
  const h = await headers();
  const base = process.env.APP_URL ?? `http://${h.get("host") ?? "localhost:3000"}`;
  const webhookUrl = `${base.replace(/\/$/, "")}/api/webhooks/meta`;
  return (
    <>
      <EncabezadoAtencion actual="/atencion/canales" />
      {error && <Alerta>{error}</Alerta>}
      {!error && <PanelCanales conectados={conectados} puedeEditar={puedeEditar} webhookUrl={webhookUrl} />}
    </>
  );
}
