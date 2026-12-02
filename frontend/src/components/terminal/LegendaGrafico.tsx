"use client";

import type { ResumoLegenda } from "@/lib/grafico/legenda";
import { formatarVariacaoPct, formatarVolume } from "@/lib/grafico/formatoPreco";

export interface ValorIndicador {
  rotulo: string;
  cor: string;
  valor: number | null;
}

/**
 * Legenda do gráfico (canto superior esquerdo), como no TradingView: A M m F da barra do cursor (ou da última),
 * variação contra o fechamento anterior, amplitude, volume e o valor de cada indicador na mesma barra.
 */
export function LegendaGrafico({
  resumo,
  formatar,
  indicadores = [],
}: {
  resumo: ResumoLegenda | null;
  formatar: (preco: number) => string;
  indicadores?: ValorIndicador[];
}) {
  const cor = !resumo || resumo.alta ? "text-alta" : "text-baixa";
  const corVar = !resumo || resumo.variacao >= 0 ? "text-alta" : "text-baixa";
  const campo = (rotulo: string, v: number | undefined, teste?: string) => (
    <span>
      <span className="text-apagado">{rotulo}</span>{" "}
      <span className={cor} data-testid={teste}>
        {v === undefined ? "—" : formatar(v)}
      </span>
    </span>
  );
  return (
    <div className="pointer-events-none flex flex-col gap-0.5 text-[11px]" data-testid="legenda-ohlc">
      <div className="num flex flex-wrap items-center gap-x-2">
        {campo("A", resumo?.o)}
        {campo("M", resumo?.h)}
        {campo("m", resumo?.l)}
        {campo("F", resumo?.c, "ultimo-fechamento")}
        {resumo && (
          <>
            <span className={corVar} data-testid="legenda-variacao">
              {resumo.variacao >= 0 ? "+" : "−"}
              {formatar(Math.abs(resumo.variacao))} ({formatarVariacaoPct(resumo.variacaoPct)})
            </span>
            <span className="text-apagado">
              Amp. <span className="text-suave">{formatarVariacaoPct(resumo.amplitudePct).replace(/^\+/, "")}</span>
            </span>
            <span className="text-apagado">
              Vol <span className="text-suave" data-testid="legenda-volume">{formatarVolume(resumo.v)}</span>
            </span>
            {resumo.parcial && (
              <span className="rounded bg-alerta/15 px-1 text-alerta" title="Faltam minutos de coleta nesta barra">
                parcial
              </span>
            )}
          </>
        )}
      </div>
      {indicadores.length > 0 && (
        <div className="num flex flex-wrap items-center gap-x-3">
          {indicadores.map((i) => (
            <span key={i.rotulo}>
              <span style={{ color: i.cor }}>{i.rotulo}</span>{" "}
              <span className="text-suave">{i.valor === null ? "—" : formatar(i.valor)}</span>
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
