"use client";

import { useState } from "react";
import type { ErroCanal, LivroAoVivo } from "@/lib/api/tipos";
import { calcularLivro, type NivelLivro } from "@/lib/livro";
import { useCanal } from "@/lib/ws/ProvedorTempoReal";

function Linha({ n, lado }: { n: NivelLivro; lado: "compra" | "venda" }) {
  const cor = lado === "compra" ? "bg-emerald-500/20" : "bg-red-500/20";
  const texto = lado === "compra" ? "text-emerald-400" : "text-red-400";
  return (
    <li className="relative grid grid-cols-3 gap-2 px-1 font-mono text-[11px] tabular-nums">
      <span aria-hidden className={`absolute inset-y-0 right-0 ${cor}`} style={{ width: `${Math.round(n.fracao * 100)}%` }} />
      <span className={`relative ${texto}`}>{n.preco}</span>
      <span className="relative text-right">{n.qtd}</span>
      <span className="relative text-right text-apagado">{n.acumulada.toFixed(3)}</span>
    </li>
  );
}

/** Aba "Livro de ofertas": 20 níveis por lado, barras de profundidade e spread (canal `livro:SIMB`). */
export function LivroDoca({ simbolo }: { simbolo: string }) {
  const [livro, setLivro] = useState<LivroAoVivo | null>(null);
  const [erro, setErro] = useState<ErroCanal | null>(null);
  useCanal(`livro:${simbolo}` as const, setLivro, setErro);
  if (erro) return <p className="text-apagado">{erro.mensagem}</p>;
  if (!livro) return <p className="text-apagado">Aguardando o livro de ofertas…</p>;
  const c = calcularLivro(livro);
  return (
    <div className="grid grid-cols-2 gap-4" aria-label={`Livro de ofertas de ${simbolo}`}>
      <section aria-label="Compras">
        <div className="grid grid-cols-3 gap-2 px-1 text-[10px] text-apagado">
          <span>Preço</span>
          <span className="text-right">Qtd</span>
          <span className="text-right">Acum.</span>
        </div>
        <ul>{c.bids.map((n) => <Linha key={n.preco} n={n} lado="compra" />)}</ul>
      </section>
      <section aria-label="Vendas">
        <div className="grid grid-cols-3 gap-2 px-1 text-[10px] text-apagado">
          <span>Preço</span>
          <span className="text-right">Qtd</span>
          <span className="text-right">Acum.</span>
        </div>
        <ul>{c.asks.map((n) => <Linha key={n.preco} n={n} lado="venda" />)}</ul>
      </section>
      <p className="col-span-2 text-center text-[11px] text-apagado" data-testid="spread">
        Spread {c.spread !== null ? c.spread.toFixed(2) : "—"}
        {c.spreadPct !== null ? ` (${c.spreadPct.toFixed(4)}%)` : ""}
      </p>
    </div>
  );
}
