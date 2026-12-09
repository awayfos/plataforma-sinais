"use client";

import { useState } from "react";
import { TEMPOS_GRAFICOS, type TempoGrafico } from "@/lib/api/tipos";
import { DEF } from "@/lib/grafico/indicadores/catalogo";
import { normalizarEntradas, rotuloInstancia, type InstanciaIndicador } from "@/lib/grafico/indicadores/instancias";

type Aba = "entradas" | "estilo" | "visibilidade";
const ABAS: [Aba, string][] = [
  ["entradas", "Entradas"],
  ["estilo", "Estilo"],
  ["visibilidade", "Visibilidade"],
];
const campo = "num w-24 rounded border border-borda bg-painel-2 px-2 py-1 text-[12px] text-texto";

/** Configurações de uma instância: Entradas (períodos, fonte), Estilo (cores, espessura, linhas, níveis) e Visibilidade (tempos). */
export function ConfigInstancia({ inst, aoSalvar, aoFechar }: { inst: InstanciaIndicador; aoSalvar: (i: InstanciaIndicador) => void; aoFechar: () => void }) {
  const def = DEF[inst.tipo];
  const [aba, setAba] = useState<Aba>("entradas");
  const [entradas, setEntradas] = useState<Record<string, number | string>>(inst.entradas);
  const [estilo, setEstilo] = useState(inst.estilo);
  const [tempos, setTempos] = useState<TempoGrafico[]>(inst.tempos ?? [...TEMPOS_GRAFICOS]);
  const [brutos, setBrutos] = useState<Record<string, string>>(Object.fromEntries(Object.entries(inst.entradas).map(([k, v]) => [k, String(v)])));

  const salvar = () => {
    const novo: InstanciaIndicador = { ...inst, entradas: normalizarEntradas(inst.tipo, { ...entradas, ...Object.fromEntries(Object.entries(brutos).filter(([k]) => typeof inst.entradas[k] === "number")) }), estilo };
    if (tempos.length > 0 && tempos.length < TEMPOS_GRAFICOS.length) novo.tempos = tempos;
    else delete novo.tempos;
    aoSalvar(novo);
    aoFechar();
  };
  const alternarTempo = (t: TempoGrafico) => setTempos((l) => (l.includes(t) ? l.filter((x) => x !== t) : [...l, t]));

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4" onKeyDown={(e) => e.key === "Escape" && aoFechar()}>
      <div role="dialog" aria-modal="true" aria-labelledby="t-cfg-ind" className="w-[min(94vw,440px)] rounded-lg border border-borda bg-painel text-texto shadow-xl">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            salvar();
          }}
        >
          <h2 id="t-cfg-ind" className="px-4 pt-4 text-sm font-semibold">
            {def.nome}: {rotuloInstancia(inst)}
          </h2>
          <div role="tablist" aria-label="Seções" className="flex gap-1 border-b border-borda px-4 pt-2">
            {ABAS.map(([id, nome]) => (
              <button key={id} type="button" role="tab" aria-selected={aba === id} onClick={() => setAba(id)} className={`border-b-2 px-3 py-1.5 text-[12px] ${aba === id ? "border-ouro text-texto" : "border-transparent text-apagado hover:text-suave"}`}>
                {nome}
              </button>
            ))}
          </div>
          <div role="tabpanel" className="flex min-h-40 flex-col gap-3 p-4">
            {aba === "entradas" &&
              (def.entradas.length === 0 ? (
                <p className="text-[12px] text-apagado">Este indicador não tem entradas.</p>
              ) : (
                def.entradas.map((e) => (
                  <label key={e.chave} className="flex items-center justify-between gap-3 text-[12px] text-suave">
                    {e.rotulo}
                    {e.opcoes ? (
                      <select aria-label={e.rotulo} value={String(entradas[e.chave])} onChange={(ev) => setEntradas((s) => ({ ...s, [e.chave]: ev.target.value }))} className={campo}>
                        {e.opcoes.map((o) => (
                          <option key={o} value={o}>
                            {o}
                          </option>
                        ))}
                      </select>
                    ) : (
                      <input
                        aria-label={e.rotulo}
                        type="number"
                        inputMode="decimal"
                        min={e.min}
                        max={e.max}
                        step={e.passo}
                        value={brutos[e.chave] ?? ""}
                        onChange={(ev) => setBrutos((s) => ({ ...s, [e.chave]: ev.target.value }))}
                        className={campo}
                      />
                    )}
                  </label>
                ))
              ))}
            {aba === "estilo" && (
              <>
                {def.saidas.map((s) => (
                  <div key={s.chave} className="flex items-center gap-3 text-[12px] text-suave">
                    <label className="flex flex-1 items-center gap-2">
                      <input
                        type="checkbox"
                        aria-label={`Mostrar ${s.rotulo}`}
                        checked={estilo.visiveis[s.chave] ?? true}
                        onChange={(ev) => setEstilo((t) => ({ ...t, visiveis: { ...t.visiveis, [s.chave]: ev.target.checked } }))}
                      />
                      {s.rotulo}
                    </label>
                    <input
                      type="color"
                      aria-label={`Cor de ${s.rotulo}`}
                      value={estilo.cores[s.chave] ?? s.cor}
                      onChange={(ev) => setEstilo((t) => ({ ...t, cores: { ...t.cores, [s.chave]: ev.target.value } }))}
                      className="h-7 w-10 rounded border border-borda bg-painel-2"
                    />
                    {s.tipo === "linha" && (
                      <select
                        aria-label={`Espessura de ${s.rotulo}`}
                        value={estilo.espessuras[s.chave] ?? 1}
                        onChange={(ev) => setEstilo((t) => ({ ...t, espessuras: { ...t.espessuras, [s.chave]: Number(ev.target.value) } }))}
                        className="rounded border border-borda bg-painel-2 px-1 py-1 text-[12px] text-texto"
                      >
                        {[1, 2, 3, 4].map((n) => (
                          <option key={n} value={n}>
                            {n}px
                          </option>
                        ))}
                      </select>
                    )}
                  </div>
                ))}
                {estilo.niveis && (
                  <fieldset className="flex items-center gap-3 text-[12px] text-suave">
                    <legend className="mb-1 text-[11px] text-apagado">Linhas de nível</legend>
                    {estilo.niveis.map((n, i) => (
                      <label key={i} className="flex items-center gap-2">
                        Nível {i + 1}
                        <input
                          aria-label={`Nível ${i + 1}`}
                          type="number"
                          value={n}
                          onChange={(ev) => setEstilo((t) => ({ ...t, niveis: t.niveis!.map((x, j) => (j === i ? Number(ev.target.value) : x)) }))}
                          className="num w-20 rounded border border-borda bg-painel-2 px-2 py-1 text-[12px] text-texto"
                        />
                      </label>
                    ))}
                  </fieldset>
                )}
              </>
            )}
            {aba === "visibilidade" && (
              <fieldset className="flex flex-wrap gap-3 text-[12px] text-suave">
                <legend className="mb-1 w-full text-[11px] text-apagado">Mostrar nos tempos gráficos</legend>
                {TEMPOS_GRAFICOS.map((t) => (
                  <label key={t} className="flex items-center gap-1.5">
                    <input type="checkbox" aria-label={`Tempo ${t}`} checked={tempos.includes(t)} onChange={() => alternarTempo(t)} />
                    <span className="num">{t}</span>
                  </label>
                ))}
              </fieldset>
            )}
          </div>
          <div className="flex justify-end gap-2 border-t border-borda px-4 py-3">
            <button type="button" onClick={aoFechar} className="rounded border border-borda px-3 py-1 text-[12px] text-suave hover:text-texto">
              Cancelar
            </button>
            <button type="submit" className="rounded bg-ouro px-3 py-1 text-[12px] font-semibold text-fundo hover:bg-ouro/90">
              OK
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
