"use client";

import Link from "next/link";
import { api } from "@/lib/api/endpoints";
import { useDados } from "@/lib/useDados";

/** Faixa de alerta da gestão de risco (stop do dia, sequência de perdas). Some quando não há nada. */
export function AlertaRisco({ revalidar = 0 }: { revalidar?: number }) {
  const { dados } = useDados("risco", (s) => api.diario.risco(s), revalidar);
  if (!dados || dados.mensagens.length === 0) return null;
  return (
    <div role="alert" data-testid="alerta-risco" className="border-y border-baixa/40 bg-baixa/10 px-4 py-2 text-[12px] font-medium text-baixa">
      {dados.mensagens.map((m) => (
        <p key={m}>{m}</p>
      ))}
      <Link href="/risco" className="text-[11px] underline underline-offset-2">
        Ver gestão de risco
      </Link>
    </div>
  );
}
