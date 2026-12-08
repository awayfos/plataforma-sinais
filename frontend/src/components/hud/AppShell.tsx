"use client";

import { useState, type ReactNode } from "react";

type AbaMovel = "grafico" | "painel" | "doca";

/**
 * Esqueleto do HUD: barra superior, ferramentas de desenho à esquerda, coluna do gráfico (barra do gráfico,
 * gráfico, períodos, doca) e painel direito. Abaixo de `lg` o gráfico ocupa a largura toda e o painel direito e a
 * doca viram abas (barra de abas no rodapé).
 */
export function AppShell({
  topo,
  desenho,
  barraGrafico,
  grafico,
  periodos,
  doca,
  painel,
  painelVisivel,
  avisos,
}: {
  topo: ReactNode;
  desenho: ReactNode;
  barraGrafico: ReactNode;
  grafico: ReactNode;
  periodos: ReactNode;
  doca: ReactNode;
  painel: ReactNode;
  painelVisivel: boolean;
  avisos?: ReactNode;
}) {
  const [aba, setAba] = useState<AbaMovel>("grafico");
  const abas: [AbaMovel, string][] = [
    ["grafico", "Gráfico"],
    ["painel", "Análise"],
    ["doca", "Painéis"],
  ];
  return (
    <div className="flex min-h-0 flex-1 flex-col bg-fundo text-texto lg:h-[calc(100dvh-2.75rem)] lg:flex-none" data-testid="hud">
      {topo}
      {avisos}
      <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
        {desenho}
        <main className={`min-h-0 min-w-0 flex-1 flex-col ${aba === "painel" ? "hidden lg:flex" : "flex"}`} aria-label="Gráfico">
          {barraGrafico}
          <div className="relative flex min-h-[420px] min-w-0 flex-1 flex-col lg:min-h-0">{grafico}</div>
          {periodos}
          <div className={aba === "doca" ? "block" : "hidden lg:block"}>{doca}</div>
        </main>
        <aside
          aria-label="Análise e sinais"
          className={`min-w-0 flex-col overflow-y-auto border-l border-borda bg-painel lg:w-[340px] lg:shrink-0 ${aba === "painel" ? "flex" : "hidden"} ${painelVisivel ? "lg:flex" : "lg:hidden"}`}
        >
          {painel}
        </aside>
      </div>
      <nav aria-label="Seções" className="sticky bottom-0 z-20 flex border-t border-borda bg-painel lg:hidden">
        {abas.map(([id, rotulo]) => (
          <button key={id} type="button" aria-pressed={aba === id} onClick={() => setAba(id)} className={`h-11 flex-1 text-xs font-semibold ${aba === id ? "border-t-2 border-acento text-texto" : "text-apagado"}`}>
            {rotulo}
          </button>
        ))}
      </nav>
    </div>
  );
}
