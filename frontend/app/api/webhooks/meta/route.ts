/**
 * Webhook de Meta (WhatsApp, Instagram, Messenger): lo reenvía TAL CUAL al backend,
 * que verifica la firma X-Hub-Signature-256 sobre el cuerpo crudo.
 * Público a propósito: Meta no tiene sesión. Sin firma válida el backend responde 401.
 */
import { NextResponse, type NextRequest } from "next/server";
import { BACKEND_URL } from "@/lib/sesion/config";

const MAX_BYTES = 1_000_000;

export async function GET(request: NextRequest) {
  try {
    const r = await fetch(`${BACKEND_URL}/webhooks/meta${request.nextUrl.search}`, { cache: "no-store", signal: AbortSignal.timeout(10_000) });
    return new NextResponse(await r.text(), { status: r.status, headers: { "Content-Type": "text/plain" } });
  } catch {
    return NextResponse.json({ detail: "No disponible." }, { status: 503 });
  }
}

export async function POST(request: NextRequest) {
  // Se corta antes de leer si el tamaño declarado ya se pasa (no se carga 1 GB en memoria).
  if (Number(request.headers.get("content-length") ?? 0) > MAX_BYTES) return NextResponse.json({ detail: "Demasiado grande." }, { status: 413 });
  const cuerpo = await request.arrayBuffer();
  if (cuerpo.byteLength > MAX_BYTES) return NextResponse.json({ detail: "Demasiado grande." }, { status: 413 });
  try {
    const r = await fetch(`${BACKEND_URL}/webhooks/meta`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Hub-Signature-256": request.headers.get("x-hub-signature-256") ?? "",
      },
      body: cuerpo,
      cache: "no-store",
      signal: AbortSignal.timeout(10_000),
    });
    return NextResponse.json(await r.json().catch(() => ({})), { status: r.status });
  } catch {
    // 503: Meta reintenta solo más tarde, así no se pierde el mensaje.
    return NextResponse.json({ detail: "No disponible." }, { status: 503 });
  }
}
