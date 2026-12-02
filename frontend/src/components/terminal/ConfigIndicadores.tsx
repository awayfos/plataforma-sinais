"use client";

import { useEffect, useRef, useState } from "react";
import { CONFIG_PADRAO, LIMITES, normalizarConfig, type ConfigIndicadores } from "@/lib/grafico/configIndicadores";

type CampoNumero = Exclude<keyof ConfigIndicadores, "cores">;
type CampoCor = keyof ConfigIndicadores["cores"];

const GRUPOS: { titulo: string; numeros: [CampoNumero, string][]; cores: [CampoCor, string][] }[] = [
  { titulo: "Médias móveis (EMA)", numeros: [["emaRapida", "Rápida"], ["emaLenta", "Lenta"]], cores: [["emaRapida", "Cor da rápida"], ["emaLenta", "Cor da lenta"]] },
  { titulo: "Bollinger", numeros: [["bbPeriodo", "Período"], ["bbDesvios", "Desvios"]], cores: [["bollinger", "Cor"]] },
  { titulo: "VWAP", numeros: [], cores: [["vwap", "Cor"]] },
  { titulo: "RSI", numeros: [["rsiPeriodo", "Período"]], cores: [["rsi", "Cor"]] },
  { titulo: "MACD", numeros: [["macdRapida", "Rápida"], ["macdLenta", "Lenta"], ["macdSinal", "Sinal"]], cores: [] },
];

/**
 * Diálogo de configurações dos indicadores (períodos e cores). Monte só quando aberto (`{aberto && …}`): o
 * rascunho começa do valor salvo. Salvar normaliza os valores; Esc ou "Cancelar" descartam.
 */
export function ConfigIndicadoresDialogo({
  config,
  aoSalvar,
  aoFechar,
}: {
  config: ConfigIndicadores;
  aoSalvar: (c: ConfigIndicadores) => void;
  aoFechar: () => void;
}) {
  const [rascunho, setRascunho] = useState(config);
  const primeiro = useRef<HTMLInputElement>(null);

  useEffect(() => {
    primeiro.current?.focus();
  }, []);

  const numero = (campo: CampoNumero, valor: string) => setRascunho((r) => ({ ...r, [campo]: valor === "" ? NaN : Number(valor) }));
  const cor = (campo: CampoCor, valor: string) => setRascunho((r) => ({ ...r, cores: { ...r.cores, [campo]: valor } }));

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4"
      onKeyDown={(e) => {
        if (e.key === "Escape") aoFechar();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="t-config-ind"
        className="w-[min(92vw,420px)] rounded-lg border border-borda bg-painel text-texto shadow-xl"
      >
        <form
          className="flex flex-col gap-4 p-4"
          onSubmit={(e) => {
            e.preventDefault();
            aoSalvar(normalizarConfig(rascunho));
            aoFechar();
          }}
        >
          <h2 id="t-config-ind" className="text-sm font-semibold">
            Configurar indicadores
          </h2>
          {GRUPOS.map((g) => (
            <fieldset key={g.titulo} className="flex flex-wrap items-end gap-3">
              <legend className="mb-1 w-full text-[11px] font-semibold tracking-wide text-apagado uppercase">{g.titulo}</legend>
              {g.numeros.map(([campo, rotulo], i) => (
                <label key={campo} className="flex flex-col text-[11px] text-suave">
                  {rotulo}
                  <input
                    ref={g === GRUPOS[0] && i === 0 ? primeiro : undefined}
                    aria-label={`${g.titulo}: ${rotulo}`}
                    type="number"
                    inputMode="decimal"
                    step={campo === "bbDesvios" ? 0.1 : 1}
                    min={campo === "bbDesvios" ? LIMITES.desvios.min : LIMITES.periodo.min}
                    max={campo === "bbDesvios" ? LIMITES.desvios.max : LIMITES.periodo.max}
                    value={Number.isFinite(rascunho[campo]) ? rascunho[campo] : ""}
                    onChange={(e) => numero(campo, e.target.value)}
                    className="num w-20 rounded border border-borda bg-painel-2 px-2 py-1 text-[12px] text-texto"
                  />
                </label>
              ))}
              {g.cores.map(([campo, rotulo]) => (
                <label key={campo} className="flex flex-col text-[11px] text-suave">
                  {rotulo}
                  <input
                    aria-label={`${g.titulo}: ${rotulo}`}
                    type="color"
                    value={rascunho.cores[campo]}
                    onChange={(e) => cor(campo, e.target.value)}
                    className="h-7 w-12 rounded border border-borda bg-painel-2"
                  />
                </label>
              ))}
            </fieldset>
          ))}
          <div className="flex items-center justify-between gap-2 pt-1">
            <button
              type="button"
              onClick={() => setRascunho(CONFIG_PADRAO)}
              className="rounded px-2 py-1 text-[12px] text-apagado hover:text-texto"
            >
              Restaurar padrão
            </button>
            <div className="flex gap-2">
              <button type="button" onClick={aoFechar} className="rounded border border-borda px-3 py-1 text-[12px] text-suave hover:text-texto">
                Cancelar
              </button>
              <button type="submit" className="rounded bg-ouro px-3 py-1 text-[12px] font-semibold text-fundo hover:bg-ouro/90">
                Salvar
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
}
