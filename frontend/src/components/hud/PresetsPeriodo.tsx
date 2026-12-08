"use client";

import { PERIODOS, type Periodo } from "@/lib/hud/periodos";

/** Linha de períodos (1D … Tudo) abaixo do gráfico, com relógio em Brasília. */
export function PresetsPeriodo({ aoEscolher, relogio }: { aoEscolher: (p: Periodo) => void; relogio?: string }) {
  return (
    <div role="group" aria-label="Período" className="flex items-center gap-0.5 border-t border-borda bg-painel px-2 py-0.5">
      {PERIODOS.map((p) => (
        <button key={p} type="button" onClick={() => aoEscolher(p)} className="h-6 rounded px-2 text-[11px] font-semibold text-apagado hover:bg-painel-2 hover:text-texto">
          {p}
        </button>
      ))}
      {relogio && <span className="num ml-auto text-[11px] text-apagado">{relogio}</span>}
    </div>
  );
}
