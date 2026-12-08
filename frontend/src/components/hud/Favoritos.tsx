"use client";

import { useMemo, useState } from "react";
import { api } from "@/lib/api/endpoints";
import type { Ativo } from "@/lib/api/tipos";
import { numero } from "@/lib/candles";
import { useDados } from "@/lib/useDados";
import { PrecoAoVivo } from "@/components/terminal/PrecoAoVivo";
import { Variacao24h } from "@/components/terminal/Estatisticas24h";
import { Icone } from "./Icone";
import { Sparkline } from "./Sparkline";

function LinhaFavorito({ ativo, selecionado, aoSelecionar, aoRemover }: { ativo: Ativo; selecionado: boolean; aoSelecionar: () => void; aoRemover: () => void }) {
  // Mini-gráfico: últimas 24 barras de 1h (REST, uma vez por ativo).
  const q = useDados(`spark:${ativo.simbolo}`, (s) => api.candles({ simbolo: ativo.simbolo, tg: "1h", limite: 24 }, s));
  const valores = useMemo(() => (q.dados ?? []).map((c) => numero(c.c)), [q.dados]);
  return (
    <li className="group flex items-center gap-1">
      <button
        type="button"
        disabled={!ativo.aberto}
        aria-current={selecionado ? "true" : undefined}
        onClick={aoSelecionar}
        className={`flex min-w-0 flex-1 items-center gap-2 rounded-md px-2 py-1.5 text-left transition-colors disabled:opacity-50 ${selecionado ? "bg-acento-fundo" : "hover:bg-painel-2"}`}
      >
        <span className="min-w-0 flex-1">
          <span className="num block truncate text-[13px] font-semibold text-texto">{ativo.simbolo}</span>
          <span className="block truncate text-[10px] text-apagado">{ativo.aberto ? ativo.nome : `${ativo.nome} · fechado`}</span>
        </span>
        <Sparkline valores={valores} />
        {ativo.aberto && (
          <span className="flex w-[78px] flex-col items-end">
            <PrecoAoVivo simbolo={ativo.simbolo} className="text-[12px]" />
            <Variacao24h simbolo={ativo.simbolo} className="text-[11px]" />
          </span>
        )}
      </button>
      <button type="button" onClick={aoRemover} aria-label={`Tirar ${ativo.simbolo} dos favoritos`} className="rounded p-1 text-ouro opacity-0 group-focus-within:opacity-100 group-hover:opacity-100 focus-visible:opacity-100">
        <Icone nome="estrela" tamanho={14} />
      </button>
    </li>
  );
}

/** Favoritos agrupados por classe de ativo (grupos recolhíveis), com mini-gráfico, preço e variação. */
export function Favoritos({
  ativos,
  favoritos,
  selecionado,
  aoSelecionar,
  aoAlternarFavorito,
  aoBuscar,
}: {
  ativos: Ativo[];
  favoritos: readonly string[];
  selecionado: string | null;
  aoSelecionar: (s: string) => void;
  aoAlternarFavorito: (s: string) => void;
  aoBuscar: () => void;
}) {
  const [fechados, setFechados] = useState<Record<string, boolean>>({});
  const grupos = useMemo(() => {
    const mapa = new Map<string, Ativo[]>();
    for (const s of favoritos) {
      const a = ativos.find((x) => x.simbolo === s);
      if (!a) continue;
      mapa.set(a.classe, [...(mapa.get(a.classe) ?? []), a]);
    }
    return [...mapa.entries()];
  }, [ativos, favoritos]);

  if (grupos.length === 0) {
    return (
      <p className="text-[12px] leading-relaxed text-apagado">
        Nenhum favorito ainda.{" "}
        <button type="button" onClick={aoBuscar} className="font-medium text-acento underline underline-offset-2">
          Buscar um ativo
        </button>{" "}
        e marcar a estrela.
      </p>
    );
  }
  return (
    <div className="space-y-2">
      {grupos.map(([classe, lista]) => {
        const aberto = !fechados[classe];
        return (
          <div key={classe}>
            <button
              type="button"
              aria-expanded={aberto}
              onClick={() => setFechados((f) => ({ ...f, [classe]: aberto }))}
              className="flex w-full items-center gap-1 px-1 py-1 text-[11px] font-semibold tracking-wide text-apagado hover:text-suave"
            >
              <span className={`transition-transform ${aberto ? "" : "-rotate-90"}`}>
                <Icone nome="seta" tamanho={12} />
              </span>
              {classe} <span className="num font-normal">({lista.length})</span>
            </button>
            {aberto && (
              <ul aria-label={`Favoritos: ${classe}`}>
                {lista.map((a) => (
                  <LinhaFavorito key={a.simbolo} ativo={a} selecionado={a.simbolo === selecionado} aoSelecionar={() => aoSelecionar(a.simbolo)} aoRemover={() => aoAlternarFavorito(a.simbolo)} />
                ))}
              </ul>
            )}
          </div>
        );
      })}
    </div>
  );
}
