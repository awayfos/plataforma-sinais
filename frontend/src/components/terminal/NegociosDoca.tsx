"use client";

import { useState } from "react";
import type { ErroCanal, NegocioAoVivo } from "@/lib/api/tipos";
import { juntarNegocios } from "@/lib/livro";
import { useCanal } from "@/lib/ws/ProvedorTempoReal";

function hora(t: number): string {
  return new Date(t).toISOString().slice(11, 19);
}

/** Aba "Negócios": últimos negócios (hora UTC, preço, quantidade); verde = agressor comprou, vermelho = vendeu. */
export function NegociosDoca({ simbolo }: { simbolo: string }) {
  const [negocios, setNegocios] = useState<NegocioAoVivo[]>([]);
  const [erro, setErro] = useState<ErroCanal | null>(null);
  useCanal(`negocios:${simbolo}` as const, (lote) => setNegocios((atuais) => juntarNegocios(atuais, lote)), setErro);
  if (erro) return <p className="text-apagado">{erro.mensagem}</p>;
  if (negocios.length === 0) return <p className="text-apagado">Aguardando negócios…</p>;
  return (
    <table className="w-full font-mono text-[11px] tabular-nums" aria-label={`Negócios de ${simbolo}`}>
      <thead className="text-[10px] text-apagado">
        <tr>
          <th className="text-left font-normal">Hora (UTC)</th>
          <th className="text-right font-normal">Preço</th>
          <th className="text-right font-normal">Qtd</th>
        </tr>
      </thead>
      <tbody>
        {negocios.map((n) => (
          <tr key={n.id} className={n.lado === "compra" ? "text-emerald-400" : "text-red-400"} data-lado={n.lado}>
            <td>{hora(n.t)}</td>
            <td className="text-right">{n.p}</td>
            <td className="text-right">{n.q}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
