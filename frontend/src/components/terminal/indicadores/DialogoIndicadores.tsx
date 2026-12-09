"use client";

import { useEffect, useRef, useState } from "react";
import { CATALOGO, CATEGORIAS, type Categoria, type TipoIndicador } from "@/lib/grafico/indicadores/catalogo";

/** Janela "Indicadores": busca e categorias; cada clique adiciona uma nova instância (pode repetir o mesmo tipo). */
export function DialogoIndicadores({
  contagem,
  diario,
  aoAdicionar,
  aoRestaurarPadrao,
  aoFechar,
}: {
  /** Quantas instâncias de cada tipo já estão no gráfico. */
  contagem: Partial<Record<TipoIndicador, number>>;
  diario: boolean;
  aoAdicionar: (tipo: TipoIndicador) => void;
  /** Troca os indicadores pelo perfil padrão 15m (EMA 9/21, VWAP, RSI 14 e Bollinger oculto). */
  aoRestaurarPadrao?: () => void;
  aoFechar: () => void;
}) {
  const [busca, setBusca] = useState("");
  const [categoria, setCategoria] = useState<Categoria | "Todos">("Todos");
  const campo = useRef<HTMLInputElement>(null);
  useEffect(() => campo.current?.focus(), []);
  const termo = busca.trim().toLowerCase();
  const lista = CATALOGO.filter(
    (d) => (categoria === "Todos" || d.categoria === categoria) && (termo === "" || `${d.nome} ${d.tipo} ${d.descricao}`.toLowerCase().includes(termo)),
  );
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4" onKeyDown={(e) => e.key === "Escape" && aoFechar()}>
      <div role="dialog" aria-modal="true" aria-labelledby="t-indicadores" className="flex max-h-[80vh] w-[min(94vw,520px)] flex-col rounded-lg border border-borda bg-painel text-texto shadow-xl">
        <header className="flex items-center justify-between border-b border-borda px-4 py-3">
          <h2 id="t-indicadores" className="text-sm font-semibold">
            Indicadores
          </h2>
          <div className="flex items-center gap-2">
            {aoRestaurarPadrao && (
              <button
                type="button"
                onClick={() => {
                  if (window.confirm("Substituir os indicadores atuais pelo padrão 15m? Os indicadores que você configurou serão removidos do gráfico.")) {
                    aoRestaurarPadrao();
                    aoFechar();
                  }
                }}
                className="rounded border border-borda px-2 py-1 text-[12px] text-suave hover:text-texto"
              >
                Restaurar padrão 15m
              </button>
            )}
          <button type="button" onClick={aoFechar} aria-label="Fechar" className="rounded px-2 text-apagado hover:text-texto">
            ×
          </button>
          </div>
        </header>
        <div className="flex flex-col gap-2 border-b border-borda p-3">
          <input
            ref={campo}
            type="search"
            aria-label="Buscar indicador"
            placeholder="Buscar indicador"
            value={busca}
            onChange={(e) => setBusca(e.target.value)}
            className="rounded border border-borda bg-painel-2 px-3 py-1.5 text-[13px] text-texto"
          />
          <div role="group" aria-label="Categorias" className="flex flex-wrap gap-1">
            {(["Todos", ...CATEGORIAS] as const).map((c) => (
              <button
                key={c}
                type="button"
                aria-pressed={categoria === c}
                onClick={() => setCategoria(c)}
                className={`rounded px-2 py-1 text-[12px] ${categoria === c ? "bg-painel-2 text-texto" : "text-apagado hover:text-suave"}`}
              >
                {c}
              </button>
            ))}
          </div>
        </div>
        <ul className="min-h-0 flex-1 overflow-y-auto p-1">
          {lista.length === 0 && <li className="p-3 text-[12px] text-apagado">Nenhum indicador encontrado.</li>}
          {lista.map((d) => {
            const bloqueado = !!d.soIntradiario && diario;
            const n = contagem[d.tipo] ?? 0;
            return (
              <li key={d.tipo}>
                <button
                  type="button"
                  disabled={bloqueado}
                  onClick={() => aoAdicionar(d.tipo)}
                  className="flex w-full items-start justify-between gap-3 rounded px-3 py-2 text-left hover:bg-painel-2 disabled:opacity-40"
                >
                  <span>
                    <span className="block text-[13px] font-medium">{d.nome}</span>
                    <span className="block text-[11px] text-apagado">{bloqueado ? "Só em tempos intradiários" : d.descricao}</span>
                  </span>
                  <span className="shrink-0 text-[11px] text-apagado">
                    {d.categoria}
                    {n > 0 && ` · ${n} no gráfico`}
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
      </div>
    </div>
  );
}
