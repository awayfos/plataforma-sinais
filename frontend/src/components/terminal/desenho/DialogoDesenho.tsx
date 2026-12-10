"use client";

import { useEffect, useRef, useState } from "react";
import type { Desenho, EstiloLinha } from "@/lib/api/tipos";
import { MAX_TEXTO, estiloEfetivo, limitarTexto, nomeFerramenta, textoFinal } from "@/lib/grafico/desenhos";
import { ESPESSURAS, PALETA, aceitaExtensao, aceitaLinha } from "./paleta";

const COR_HEX = /^#[0-9a-f]{6}$/i;

/** Configurações de um desenho (duplo clique): cor, espessura, estilo, extensão e texto. Um único passo de desfazer. */
export function DialogoDesenho({ d, aoSalvar, aoFechar }: { d: Desenho; aoSalvar: (novo: Desenho) => void; aoFechar: () => void }) {
  const e0 = estiloEfetivo(d);
  const [cor, setCor] = useState(e0.cor);
  const [espessura, setEspessura] = useState(e0.espessura);
  const [linha, setLinha] = useState<EstiloLinha>(e0.linha);
  const [esq, setEsq] = useState(e0.estenderEsq);
  const [dir, setDir] = useState(e0.estenderDir);
  const [texto, setTexto] = useState(d.tipo === "texto" ? d.texto : "");
  const primeiro = useRef<HTMLInputElement>(null);
  useEffect(() => primeiro.current?.focus(), []);

  const salvar = () => {
    const estilo = { ...d.estilo, cor: COR_HEX.test(cor) ? cor.toLowerCase() : e0.cor, espessura, linha, estenderEsq: esq, estenderDir: dir };
    const base = { ...d, estilo } as Desenho;
    aoSalvar(base.tipo === "texto" ? { ...base, texto: textoFinal(texto, d.tipo === "texto" ? d.texto : "") } : base);
    aoFechar();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4" onKeyDown={(ev) => ev.key === "Escape" && aoFechar()}>
      <div role="dialog" aria-modal="true" aria-labelledby="t-cfg-desenho" className="w-[min(92vw,380px)] rounded-lg border border-borda bg-painel text-texto shadow-xl">
        <form
          className="flex flex-col gap-3 p-4"
          onSubmit={(ev) => {
            ev.preventDefault();
            salvar();
          }}
        >
          <h2 id="t-cfg-desenho" className="text-sm font-semibold">
            {nomeFerramenta(d.tipo)}: configurações
          </h2>
          {d.tipo === "texto" && (
            <label className="flex flex-col text-[11px] text-suave">
              Texto
              <input ref={primeiro} aria-label="Texto" value={texto} onChange={(ev) => setTexto(limitarTexto(ev.target.value))} className="rounded border border-borda bg-painel-2 px-2 py-1 text-[12px] text-texto" />
              <span data-testid="contador-texto" className="mt-0.5 self-end text-apagado">
                {Array.from(texto).length}/{MAX_TEXTO}
                {Array.from(texto).length >= MAX_TEXTO ? " (limite)" : ""}
              </span>
            </label>
          )}
          <fieldset className="flex flex-col gap-1">
            <legend className="mb-1 text-[11px] text-suave">Cor</legend>
            <div className="flex flex-wrap items-center gap-1.5">
              {PALETA.map((c) => (
                <button key={c} type="button" aria-label={`Cor ${c}`} aria-pressed={c === cor} onClick={() => setCor(c)} className={`size-6 rounded-full border-2 ${c === cor ? "border-texto" : "border-borda"}`} style={{ background: c }} />
              ))}
              <input aria-label="Cor (hex)" value={cor} onChange={(ev) => setCor(ev.target.value)} maxLength={7} className="num w-20 rounded border border-borda bg-painel-2 px-2 py-1 text-[12px] text-texto" />
            </div>
          </fieldset>
          {aceitaLinha(d) && (
            <div className="flex gap-4">
              <label className="flex flex-col text-[11px] text-suave">
                Espessura
                <select aria-label="Espessura" value={Math.round(espessura)} onChange={(ev) => setEspessura(Number(ev.target.value))} className="rounded border border-borda bg-painel-2 px-2 py-1 text-[12px] text-texto">
                  {ESPESSURAS.map((n) => (
                    <option key={n} value={n}>
                      {n}px
                    </option>
                  ))}
                </select>
              </label>
              <label className="flex flex-col text-[11px] text-suave">
                Estilo da linha
                <select aria-label="Estilo da linha" value={linha} onChange={(ev) => setLinha(ev.target.value as EstiloLinha)} className="rounded border border-borda bg-painel-2 px-2 py-1 text-[12px] text-texto">
                  <option value="solida">Sólida</option>
                  <option value="tracejada">Tracejada</option>
                  <option value="pontilhada">Pontilhada</option>
                </select>
              </label>
            </div>
          )}
          {aceitaExtensao(d) && (
            <div className="flex gap-4 text-[12px] text-suave">
              <label className="flex items-center gap-1.5">
                <input type="checkbox" checked={esq} onChange={(ev) => setEsq(ev.target.checked)} /> Estender à esquerda
              </label>
              <label className="flex items-center gap-1.5">
                <input type="checkbox" checked={dir} onChange={(ev) => setDir(ev.target.checked)} /> Estender à direita
              </label>
            </div>
          )}
          <div className="flex justify-end gap-2 pt-1">
            <button type="button" onClick={aoFechar} className="rounded border border-borda px-3 py-1 text-[12px] text-suave hover:text-texto">
              Cancelar
            </button>
            <button type="submit" className="rounded bg-ouro px-3 py-1 text-[12px] font-semibold text-fundo hover:bg-ouro/90">
              Salvar
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
