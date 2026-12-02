"use client";

import { useMemo, useState } from "react";
import type { Ativo } from "@/lib/api/tipos";
import { PrecoAoVivo } from "./PrecoAoVivo";
import { Variacao24h } from "./Estatisticas24h";

/** Filtra por símbolo ou nome, sem acento e sem caixa; favoritos primeiro, depois a ordem original. */
export function filtrarAtivos(ativos: Ativo[], busca: string, favoritos: readonly string[] = []): Ativo[] {
  const norm = (s: string) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
  const termo = norm(busca.trim());
  const lista = termo ? ativos.filter((a) => norm(a.simbolo).includes(termo) || norm(a.nome).includes(termo)) : ativos;
  const fav = new Set(favoritos);
  return [...lista.filter((a) => fav.has(a.simbolo)), ...lista.filter((a) => !fav.has(a.simbolo))];
}

/**
 * Lista de ativos com busca, favoritos, preço ao vivo e variação de 24 h (como a lista de mercados da
 * Binance). Ativo fechado aparece, mas não pode ser escolhido.
 */
export function ListaObservacao({
  ativos,
  selecionado,
  aoSelecionar,
  favoritos = [],
  aoAlternarFavorito,
}: {
  ativos: Ativo[];
  selecionado: string | null;
  aoSelecionar: (simbolo: string) => void;
  favoritos?: readonly string[];
  aoAlternarFavorito?: (simbolo: string) => void;
}) {
  const [busca, setBusca] = useState("");
  const lista = useMemo(() => filtrarAtivos(ativos, busca, favoritos), [ativos, busca, favoritos]);
  return (
    <div className="flex flex-col gap-2">
      <input
        type="search"
        value={busca}
        onChange={(e) => setBusca(e.target.value)}
        placeholder="Buscar ativo"
        aria-label="Buscar ativo"
        className="w-full rounded-md border border-borda bg-painel-2 px-2 py-1.5 text-[12px] text-texto placeholder:text-apagado focus:border-ouro/50 focus:outline-none"
      />
      {lista.length === 0 ? (
        <p className="px-2 py-3 text-[12px] text-apagado">Nenhum ativo encontrado.</p>
      ) : (
        <ul className="flex gap-1 lg:flex-col" aria-label="Ativos">
          {lista.map((a) => {
            const ativo = a.simbolo === selecionado;
            const fav = favoritos.includes(a.simbolo);
            return (
              <li key={a.simbolo} className="flex min-w-40 items-center gap-1 lg:min-w-0">
                {aoAlternarFavorito && (
                  <button
                    type="button"
                    onClick={() => aoAlternarFavorito(a.simbolo)}
                    aria-pressed={fav}
                    aria-label={fav ? `Tirar ${a.simbolo} dos favoritos` : `Favoritar ${a.simbolo}`}
                    className={`text-[13px] ${fav ? "text-ouro" : "text-apagado hover:text-suave"}`}
                  >
                    {fav ? "★" : "☆"}
                  </button>
                )}
                <button
                  type="button"
                  disabled={!a.aberto}
                  aria-current={ativo ? "true" : undefined}
                  onClick={() => aoSelecionar(a.simbolo)}
                  className={`flex flex-1 items-center justify-between gap-2 rounded-md border px-2 py-1.5 text-left transition-colors ${
                    ativo ? "border-ouro/40 bg-ouro/[0.06]" : "border-transparent hover:border-borda hover:bg-painel-2"
                  } disabled:cursor-not-allowed disabled:opacity-50`}
                >
                  <span className="min-w-0">
                    <span className="num block text-[13px] font-semibold text-texto">{a.simbolo}</span>
                    <span className="block truncate text-[11px] text-apagado">{a.aberto ? a.nome : `${a.nome} · fechado`}</span>
                  </span>
                  {a.aberto && (
                    <span className="flex flex-col items-end">
                      <PrecoAoVivo simbolo={a.simbolo} className="text-[12px]" />
                      <Variacao24h simbolo={a.simbolo} className="text-[11px]" />
                    </span>
                  )}
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
