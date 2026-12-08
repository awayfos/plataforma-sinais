"use client";

import { FERRAMENTAS } from "@/components/terminal/BarraFerramentas";
import { nomeFerramenta, type Ferramenta } from "@/lib/grafico/desenhos";
import { Icone, type NomeIcone } from "./Icone";

const ICONE: Record<Ferramenta, NomeIcone> = {
  cursor: "cursor",
  tendencia: "tendencia",
  raio: "raio",
  linha: "horizontal",
  raioH: "raioH",
  zona: "zona",
};

export const botaoIcone = (ativo: boolean) =>
  `flex size-10 items-center justify-center rounded-md transition-colors disabled:opacity-40 ${
    ativo ? "bg-painel-2 text-texto" : "text-apagado hover:bg-painel-2 hover:text-texto"
  }`;

/** Barra vertical de ferramentas de desenho (esquerda do gráfico). */
export function BarraDesenho({
  ferramenta,
  aoMudarFerramenta,
  ima,
  aoMudarIma,
  podeDesfazer,
  podeRefazer,
  aoDesfazer,
  aoRefazer,
  quantidade,
  aoLimpar,
}: {
  ferramenta: Ferramenta;
  aoMudarFerramenta: (f: Ferramenta) => void;
  ima: boolean;
  aoMudarIma: (v: boolean) => void;
  podeDesfazer: boolean;
  podeRefazer: boolean;
  aoDesfazer: () => void;
  aoRefazer: () => void;
  quantidade: number;
  aoLimpar: () => void;
}) {
  return (
    <nav aria-label="Ferramentas de desenho" className="hidden w-[52px] shrink-0 flex-col items-center gap-1 overflow-y-auto border-r border-borda bg-painel py-2 lg:flex">
      {FERRAMENTAS.map((f) => (
        <button
          key={f.valor}
          type="button"
          aria-pressed={ferramenta === f.valor}
          aria-label={nomeFerramenta(f.valor)}
          title={f.atalho ? `${nomeFerramenta(f.valor)} (${f.atalho})` : nomeFerramenta(f.valor)}
          onClick={() => aoMudarFerramenta(f.valor)}
          className={botaoIcone(ferramenta === f.valor)}
        >
          <Icone nome={ICONE[f.valor]} />
        </button>
      ))}
      <span className="my-1 h-px w-6 bg-borda" aria-hidden="true" />
      <button type="button" onClick={aoDesfazer} disabled={!podeDesfazer} aria-label="Desfazer" title="Desfazer (Ctrl+Z)" className={botaoIcone(false)}>
        <Icone nome="desfazer" />
      </button>
      <button type="button" onClick={aoRefazer} disabled={!podeRefazer} aria-label="Refazer" title="Refazer (Ctrl+Y)" className={botaoIcone(false)}>
        <Icone nome="refazer" />
      </button>
      <button type="button" aria-pressed={ima} onClick={() => aoMudarIma(!ima)} aria-label="Ímã" title="Ímã: o cursor gruda no OHLC da barra" className={botaoIcone(ima)}>
        <Icone nome="ima" />
      </button>
      <button type="button" onClick={aoLimpar} disabled={quantidade === 0} aria-label={`Remover todos os desenhos (${quantidade})`} title="Remover todos os desenhos" className={botaoIcone(false)}>
        <Icone nome="lixeira" />
      </button>
    </nav>
  );
}
