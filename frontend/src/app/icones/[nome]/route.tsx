import { ImageResponse } from "next/og";
import { IconeMarca } from "@/components/pwa/IconeMarca";

// Ícones do PWA gerados no build a partir do logotipo (nada de arquivo binário no repositório).
const ICONES: Record<string, { tamanho: number; margem: number }> = {
  "192.png": { tamanho: 192, margem: 0 },
  "512.png": { tamanho: 512, margem: 0 },
  // "maskable": o sistema recorta em círculo/quadrado; o desenho fica na zona segura (80%).
  "maskable-512.png": { tamanho: 512, margem: 56 },
};

export const dynamic = "force-static";

export function generateStaticParams() {
  return Object.keys(ICONES).map((nome) => ({ nome }));
}

export async function GET(_: Request, { params }: { params: Promise<{ nome: string }> }) {
  const { nome } = await params;
  const icone = ICONES[nome];
  if (!icone) return new Response("não encontrado", { status: 404 });
  return new ImageResponse(<IconeMarca tamanho={icone.tamanho} margem={icone.margem} />, {
    width: icone.tamanho,
    height: icone.tamanho,
  });
}
