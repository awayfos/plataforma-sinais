"use client";

import { FERRAMENTAS } from "@/components/terminal/BarraFerramentas";
import { nomeFerramenta, type Ferramenta } from "@/lib/grafico/desenhos";
import { Icone, type NomeIcone } from "./Icone";

const ICONE: Record<Ferramenta, NomeIcone> = {
  cursor: "cursor",
  tendencia: "tendencia",
  raio: "raio",
  reta: "reta",
  linha: "horizontal",
  raioH: "raioH",
  vertical: "vertical",
  canal: "canal",
  zona: "zona",
  retangulo: "retangulo",
  fib: "fib",
  texto: "texto",
  regua: "regua",
  posicao: "long",
  long: "long",
  short: "short",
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
  objetosAberto = false,
  aoAlternarObjetos,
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
  objetosAberto?: boolean;
  aoAlternarObjetos?: () => void;
}) {
  return (
    <nav aria-label="Ferramentas de desenho" className="flex shrink-0 flex-row items-center gap-1 overflow-x-auto border-b border-borda bg-painel px-2 py-1 lg:w-[52px] lg:flex-col lg:overflow-y-auto lg:overflow-x-hidden lg:border-r lg:border-b-0 lg:px-0 lg:py-2">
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
      <span className="mx-1 h-6 w-px shrink-0 bg-borda lg:mx-0 lg:my-1 lg:h-px lg:w-6" aria-hidden="true" />
      <button type="button" onClick={aoDesfazer} disabled={!podeDesfazer} aria-label="Desfazer" title="Desfazer (Ctrl+Z)" className={botaoIcone(false)}>
        <Icone nome="desfazer" />
      </button>
      <button type="button" onClick={aoRefazer} disabled={!podeRefazer} aria-label="Refazer" title="Refazer (Ctrl+Y)" className={botaoIcone(false)}>
        <Icone nome="refazer" />
      </button>
      <button type="button" aria-pressed={ima} onClick={() => aoMudarIma(!ima)} aria-label="Ímã" title="Ímã: o cursor gruda no OHLC da barra (Ctrl inverte por um momento)" className={botaoIcone(ima)}>
        <Icone nome="ima" />
      </button>
      {aoAlternarObjetos && (
        <button type="button" aria-pressed={objetosAberto} onClick={aoAlternarObjetos} aria-label="Objetos" title="Árvore de objetos" className={botaoIcone(objetosAberto)}>
          <Icone nome="objetos" />
        </button>
      )}
      <button type="button" onClick={aoLimpar} disabled={quantidade === 0} aria-label={`Remover todos os desenhos (${quantidade})`} title="Remover todos os desenhos" className={botaoIcone(false)}>
        <Icone nome="lixeira" />
      </button>
    </nav>
  );
}
