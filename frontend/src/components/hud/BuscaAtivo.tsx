"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import type { Ativo } from "@/lib/api/tipos";
import { filtrarAtivos } from "@/components/terminal/ListaObservacao";
import { Icone } from "./Icone";

/** Diálogo de busca de ativo (botão da barra superior, "/" ou Ctrl+K). */
export function BuscaAtivo({
  aberta,
  aoFechar,
  ativos,
  favoritos,
  aoSelecionar,
  aoAlternarFavorito,
}: {
  aberta: boolean;
  aoFechar: () => void;
  ativos: Ativo[];
  favoritos: readonly string[];
  aoSelecionar: (s: string) => void;
  aoAlternarFavorito: (s: string) => void;
}) {
  const [busca, setBusca] = useState("");
  const campo = useRef<HTMLInputElement>(null);
  const lista = useMemo(() => filtrarAtivos(ativos, busca, favoritos), [ativos, busca, favoritos]);
  useEffect(() => {
    if (aberta) campo.current?.focus();
  }, [aberta]);
  if (!aberta) return null;
  const fechar = () => {
    setBusca("");
    aoFechar();
  };
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center bg-black/50 p-4 pt-[12vh]" onMouseDown={(e) => e.target === e.currentTarget && fechar()}>
      <div role="dialog" aria-modal="true" aria-label="Buscar ativo" className="w-full max-w-md rounded-lg border border-borda-forte bg-painel shadow-2xl" onKeyDown={(e) => e.key === "Escape" && fechar()}>
        <div className="flex items-center gap-2 border-b border-borda px-3">
          <span className="text-apagado">
            <Icone nome="busca" />
          </span>
          <input
            ref={campo}
            type="search"
            value={busca}
            onChange={(e) => setBusca(e.target.value)}
            placeholder="Buscar ativo (símbolo ou nome)"
            aria-label="Buscar ativo"
            className="h-11 w-full bg-transparent text-sm text-texto placeholder:text-apagado focus:outline-none"
          />
        </div>
        <ul className="max-h-80 overflow-y-auto p-1" aria-label="Resultados">
          {lista.length === 0 && <li className="px-3 py-4 text-[12px] text-apagado">Nenhum ativo encontrado.</li>}
          {lista.map((a) => {
            const fav = favoritos.includes(a.simbolo);
            return (
              <li key={a.simbolo} className="flex items-center gap-1">
                <button
                  type="button"
                  disabled={!a.aberto}
                  onClick={() => {
                    aoSelecionar(a.simbolo);
                    fechar();
                  }}
                  className="flex min-w-0 flex-1 items-baseline gap-2 rounded px-3 py-2 text-left hover:bg-painel-2 disabled:opacity-50"
                >
                  <span className="num text-[13px] font-semibold text-texto">{a.simbolo}</span>
                  <span className="truncate text-[11px] text-apagado">{a.aberto ? a.nome : `${a.nome} · fechado`}</span>
                </button>
                <button
                  type="button"
                  aria-pressed={fav}
                  aria-label={fav ? `Tirar ${a.simbolo} dos favoritos` : `Favoritar ${a.simbolo}`}
                  onClick={() => aoAlternarFavorito(a.simbolo)}
                  className={`rounded p-2 ${fav ? "text-ouro" : "text-apagado hover:text-suave"}`}
                >
                  <Icone nome="estrela" tamanho={15} />
                </button>
              </li>
            );
          })}
        </ul>
      </div>
    </div>
  );
}
