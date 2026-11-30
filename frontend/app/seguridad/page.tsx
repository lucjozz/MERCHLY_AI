import Link from "next/link";
import type { Metadata } from "next";
import { ArrowLeft, Bot, DatabaseBackup, Fingerprint, KeyRound, Lock, ScrollText, ShieldCheck, Sparkles } from "lucide-react";

export const metadata: Metadata = {
  title: "Seguridad · MERCHLY AI",
  description: "Cómo protege MERCHLY AI los datos de tu negocio.",
};

/** Página pública: la seguridad como argumento de venta (docs/004-Backend/06, sección 1.3). */
const PUNTOS = [
  { icono: Lock, titulo: "Tu negocio, aislado", texto: "Cada negocio vive separado también dentro de la base de datos. Aunque hubiera un error en la aplicación, la base no deja que un negocio vea los datos de otro." },
  { icono: Fingerprint, titulo: "Verificación en dos pasos", texto: "Además de tu contraseña, un código de tu celular. Si alguien roba tu contraseña, igual no puede entrar." },
  { icono: KeyRound, titulo: "Confirmás que sos vos", texto: "Para confirmar pagos, cambiar tu equipo o el QR de cobro te pedimos de nuevo tu código o tu contraseña. Nadie con tu sesión abierta puede cambiar tu QR por el suyo." },
  { icono: ScrollText, titulo: "Bitácora que nadie puede borrar", texto: "Quién entró, quién cambió un precio, quién confirmó un pago. Ni nosotros ni tu equipo podemos editar ese registro." },
  { icono: DatabaseBackup, titulo: "Backups cifrados", texto: "Copias de seguridad cifradas y probadas: restauramos todo en una base nueva y verificamos que no falte nada." },
  { icono: Bot, titulo: "La IA no decide por vos", texto: "El asistente nunca ve tus costos, nunca da descuentos por su cuenta y nunca da un pago por confirmado: eso lo hacés vos." },
];

export default function PaginaSeguridad() {
  return (
    <div className="fixed inset-0 z-50 overflow-y-auto bg-fondo">
      <div className="mx-auto max-w-4xl px-4 py-10 sm:px-6">
        <Link href="/login" className="inline-flex items-center gap-1.5 text-sm text-acento-claro hover:text-texto">
          <ArrowLeft className="h-4 w-4" aria-hidden="true" /> Volver
        </Link>
        <div className="mt-6 flex items-center gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-acento to-acento-hondo">
            <Sparkles className="h-5 w-5 text-white" aria-hidden="true" />
          </span>
          <p className="text-lg font-bold text-texto">MERCHLY AI</p>
        </div>
        <h1 className="mt-6 flex items-center gap-2 text-3xl font-bold tracking-tight text-texto">
          <ShieldCheck className="h-7 w-7 text-verde" aria-hidden="true" /> Cómo protegemos tu negocio
        </h1>
        <p className="mt-3 max-w-2xl text-texto-2">
          Tus productos, tus costos y tus ventas son tuyos. Así los cuidamos, explicado sin vueltas.
        </p>
        <ul className="mt-8 grid gap-4 sm:grid-cols-2">
          {PUNTOS.map(({ icono: Icono, titulo, texto }) => (
            <li key={titulo} className="rounded-2xl border border-borde bg-superficie p-5">
              <Icono className="h-5 w-5 text-acento-claro" aria-hidden="true" />
              <p className="mt-3 font-semibold text-texto">{titulo}</p>
              <p className="mt-1 text-sm leading-relaxed text-texto-2">{texto}</p>
            </li>
          ))}
        </ul>
        <p className="mt-8 text-xs text-texto-3">
          Ningún sistema es infalible. Si alguna vez ocurre un incidente que afecte tus datos, te vamos a avisar sin demora.
        </p>
      </div>
    </div>
  );
}
