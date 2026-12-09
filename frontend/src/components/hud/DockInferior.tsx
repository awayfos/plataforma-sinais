"use client";

import type { ReactNode } from "react";
import { ABAS_DOCA, type AbaDoca } from "@/lib/hud/layout";

const ROTULOS: Record<AbaDoca, string> = {
  mente: "Mente da IA",
  livro: "Livro de ofertas",
  negocios: "Negócios",
  funding: "Funding",
  liquidacoes: "Liquidações",
  oi: "Open interest",
  longshort: "Long/Short",
  diario: "Diário",
  alertas: "Alertas",
};

/** Dock inferior com abas (tablist real, setas navegam). O conteúdo de cada aba entra por `conteudo`. */
export function DockInferior({
  aba,
  aoMudarAba,
  aberta,
  aoAlternar,
  conteudo,
  resumo,
  abas = ABAS_DOCA,
  sempreMontadas = [],
}: {
  aba: AbaDoca;
  aoMudarAba: (a: AbaDoca) => void;
  aberta: boolean;
  aoAlternar: () => void;
  conteudo: Record<AbaDoca, ReactNode>;
  resumo?: ReactNode;
  /** Abas disponíveis para este usuário (a Mente da IA é só do admin). */
  abas?: readonly AbaDoca[];
  /** Abas cujo conteúdo continua montado (e funcionando, ex.: avaliador de alertas) quando inativas. */
  sempreMontadas?: readonly AbaDoca[];
}) {
  function teclas(e: React.KeyboardEvent) {
    const i = abas.indexOf(aba);
    const n = e.key === "ArrowRight" ? i + 1 : e.key === "ArrowLeft" ? i - 1 : null;
    if (n === null) return;
    e.preventDefault();
    const prox = abas[(n + abas.length) % abas.length]!;
    aoMudarAba(prox);
    document.getElementById(`doca-aba-${prox}`)?.focus();
  }
  return (
    <section aria-label="Painéis inferiores" className="flex shrink-0 flex-col border-t border-borda bg-painel" data-testid="doca">
      <div className="flex h-9 items-center gap-1 overflow-x-auto border-b border-borda px-2">
        <div role="tablist" aria-label="Painéis" className="flex" onKeyDown={teclas}>
          {abas.map((a) => (
            <button
              key={a}
              id={`doca-aba-${a}`}
              role="tab"
              type="button"
              aria-selected={aba === a}
              aria-controls="doca-painel"
              tabIndex={aba === a ? 0 : -1}
              onClick={() => {
                aoMudarAba(a);
                if (!aberta) aoAlternar();
              }}
              className={`h-9 border-b-2 px-3 text-xs font-semibold whitespace-nowrap ${aba === a ? "border-acento text-texto" : "border-transparent text-apagado hover:text-suave"}`}
            >
              {ROTULOS[a]}
            </button>
          ))}
        </div>
        <div className="ml-auto flex items-center gap-3 pl-3 text-[11px] text-apagado">
          <span className="hidden lg:inline">{resumo}</span>
          <button type="button" onClick={aoAlternar} aria-expanded={aberta} aria-label={aberta ? "Recolher painéis inferiores" : "Abrir painéis inferiores"} className="rounded px-2 py-1 font-semibold hover:bg-painel-2 hover:text-texto">
            {aberta ? "Recolher" : "Abrir"}
          </button>
        </div>
      </div>
      <div id="doca-painel" role="tabpanel" aria-labelledby={`doca-aba-${aba}`} hidden={!aberta} className="max-h-[168px] min-h-[120px] overflow-y-auto px-3.5 py-2.5 text-xs">
        {abas.map((a) =>
          a === aba || sempreMontadas.includes(a) ? (
            <div key={a} hidden={a !== aba}>
              {conteudo[a]}
            </div>
          ) : null,
        )}
      </div>
    </section>
  );
}
