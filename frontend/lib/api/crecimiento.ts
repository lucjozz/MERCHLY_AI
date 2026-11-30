/** Confianza, principiantes y comunidad (docs/004-Backend/06), desde Server Components. Fallan en silencio: son extras. */
import { fetchAutenticadoServidor } from "@/lib/api/servidor";

export interface Aciertos {
  aprobados: number;
  en_inventario: number;
  vendidos: number;
  con_margen: number;
}

export interface Paso {
  clave: string;
  titulo: string;
  enlace: string;
  hecho: boolean;
}

export interface Tendencia {
  categoria: string;
  puesto: number;
}

export interface Referidos {
  codigo: string;
  negocios_sumados: number;
}

async function leer<T>(ruta: string, porDefecto: T): Promise<T> {
  try {
    const r = await fetchAutenticadoServidor(ruta);
    return r.ok ? ((await r.json()) as T) : porDefecto;
  } catch {
    return porDefecto;
  }
}

export const obtenerAciertos = () => leer<Aciertos | null>("/analitica/aciertos", null);
export const obtenerPrimerosPasos = () => leer<Paso[]>("/organizacion/primeros-pasos", []);
export const obtenerTendencias = () => leer<Tendencia[]>("/tendencias", []);
export const obtenerReferidos = () => leer<Referidos | null>("/organizacion/referidos", null);
