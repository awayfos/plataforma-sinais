"use client";

import { useState } from "react";
import { Icone, type NomeIcone } from "@/components/hud/Icone";
import type { Desenho, EstiloLinha } from "@/lib/api/tipos";
import { estiloEfetivo } from "@/lib/grafico/desenhos";
import { ESPESSURAS, PALETA, aceitaExtensao, aceitaLinha, type AcoesDesenho } from "./paleta";

const BOTAO = "flex size-8 items-center justify-center rounded text-suave transition-colors hover:bg-painel-2 hover:text-texto";
const LINHAS: { valor: EstiloLinha; nome: string; tracos: string }[] = [
  { valor: "solida", nome: "Sólida", tracos: "" },
  { valor: "tracejada", nome: "Tracejada", tracos: "6 4" },
  { valor: "pontilhada", nome: "Pontilhada", tracos: "1.5 3.5" },
];

function Botao({ icone, rotulo, aoClicar, ativo = false, destaque = false }: { icone: NomeIcone; rotulo: string; aoClicar: () => void; ativo?: boolean; destaque?: boolean }) {
  return (
    <button type="button" aria-label={rotulo} title={rotulo} aria-pressed={ativo} onClick={aoClicar} className={`${BOTAO} ${ativo ? "bg-painel-2 text-texto" : ""} ${destaque ? "text-[#f0616d] hover:text-[#f0616d]" : ""}`}>
      <Icone nome={icone} tamanho={16} />
    </button>
  );
}

/** Barra flutuante sobre o desenho selecionado: cor, espessura, estilo, extensão, bloqueio, duplicar, remover. */
export function MiniBarraDesenho({ d, x, y, acoes }: { d: Desenho; x: number; y: number; acoes: AcoesDesenho }) {
  const [aberto, setAberto] = useState<"cor" | "espessura" | "linha" | null>(null);
  const e = estiloEfetivo(d);
  const alternar = (k: "cor" | "espessura" | "linha") => setAberto((a) => (a === k ? null : k));
  return (
    <div
      role="toolbar"
      aria-label="Edição do desenho"
      data-testid="mini-barra-desenho"
      style={{ left: x, top: y }}
      className="absolute z-30 flex -translate-x-1/2 items-center gap-0.5 rounded-md border border-borda bg-painel p-1 shadow-lg"
      onPointerDown={(ev) => ev.stopPropagation()}
    >
      <Botao icone="lixeira" rotulo="Remover" aoClicar={() => acoes.remover(d.id)} destaque />
      <span className="mx-0.5 h-5 w-px bg-borda" aria-hidden="true" />
      {d.tipo !== "regua" && d.tipo !== "posicao" && (
        <div className="relative">
          <button type="button" aria-label="Cor" title="Cor" aria-expanded={aberto === "cor"} onClick={() => alternar("cor")} className={BOTAO}>
            <span className="size-4 rounded-full border border-borda" style={{ background: e.cor }} />
          </button>
          {aberto === "cor" && (
            <div role="group" aria-label="Cores" className="absolute top-9 left-0 grid grid-cols-[repeat(4,1.25rem)] gap-1 rounded-md border border-borda bg-painel p-2 shadow-lg">
              {PALETA.map((c) => (
                <button
                  key={c}
                  type="button"
                  aria-label={`Cor ${c}`}
                  onClick={() => {
                    acoes.estilo(d.id, { cor: c });
                    setAberto(null);
                  }}
                  className={`size-5 rounded-full border ${c === e.cor ? "border-texto" : "border-borda"}`}
                  style={{ background: c }}
                />
              ))}
            </div>
          )}
        </div>
      )}
      {aceitaLinha(d) && (
        <>
          <div className="relative">
            <button type="button" aria-label="Espessura" title="Espessura" aria-expanded={aberto === "espessura"} onClick={() => alternar("espessura")} className={`${BOTAO} num text-[11px]`}>
              {Math.round(e.espessura)}px
            </button>
            {aberto === "espessura" && (
              <div role="group" aria-label="Espessuras" className="absolute top-9 left-0 flex flex-col rounded-md border border-borda bg-painel p-1 shadow-lg">
                {ESPESSURAS.map((n) => (
                  <button
                    key={n}
                    type="button"
                    aria-label={`Espessura ${n}`}
                    onClick={() => {
                      acoes.estilo(d.id, { espessura: n });
                      setAberto(null);
                    }}
                    className="flex h-7 w-16 items-center justify-center rounded hover:bg-painel-2"
                  >
                    <span className="w-10 rounded bg-texto" style={{ height: n }} />
                  </button>
                ))}
              </div>
            )}
          </div>
          <div className="relative">
            <button type="button" aria-label="Estilo da linha" title="Estilo da linha" aria-expanded={aberto === "linha"} onClick={() => alternar("linha")} className={BOTAO}>
              <svg width="18" height="10" aria-hidden="true">
                <line x1="1" x2="17" y1="5" y2="5" stroke="currentColor" strokeWidth="2" strokeDasharray={LINHAS.find((l) => l.valor === e.linha)?.tracos} />
              </svg>
            </button>
            {aberto === "linha" && (
              <div role="group" aria-label="Estilos de linha" className="absolute top-9 left-0 flex flex-col rounded-md border border-borda bg-painel p-1 shadow-lg">
                {LINHAS.map((l) => (
                  <button
                    key={l.valor}
                    type="button"
                    aria-label={l.nome}
                    onClick={() => {
                      acoes.estilo(d.id, { linha: l.valor });
                      setAberto(null);
                    }}
                    className="flex h-7 w-16 items-center justify-center rounded hover:bg-painel-2"
                  >
                    <svg width="40" height="6" aria-hidden="true">
                      <line x1="0" x2="40" y1="3" y2="3" stroke="currentColor" strokeWidth="2" strokeDasharray={l.tracos} />
                    </svg>
                  </button>
                ))}
              </div>
            )}
          </div>
        </>
      )}
      {aceitaExtensao(d) && (
        <>
          <Botao icone="extEsq" rotulo="Estender à esquerda" ativo={e.estenderEsq} aoClicar={() => acoes.estilo(d.id, { estenderEsq: !e.estenderEsq })} />
          <Botao icone="extDir" rotulo="Estender à direita" ativo={e.estenderDir} aoClicar={() => acoes.estilo(d.id, { estenderDir: !e.estenderDir })} />
        </>
      )}
      <span className="mx-0.5 h-5 w-px bg-borda" aria-hidden="true" />
      <Botao icone={d.bloqueado ? "cadeado" : "cadeadoAberto"} rotulo={d.bloqueado ? "Desbloquear" : "Bloquear"} ativo={!!d.bloqueado} aoClicar={() => acoes.alternarBloqueio(d.id)} />
      <Botao icone="copiar" rotulo="Duplicar" aoClicar={() => acoes.clonar(d.id)} />
      <Botao icone="engrenagem" rotulo="Configurações" aoClicar={() => acoes.configurar(d.id)} />
    </div>
  );
}
