"use client";

import { useEffect, useSyncExternalStore, type ReactNode } from "react";
import { api } from "@/lib/api/endpoints";
import { formatarPreco } from "@/lib/formato";
import { formatarVariacaoPct, formatarVolume } from "@/lib/grafico/formatoPreco";
import { assinarTickers, lerTicker, publicarTicker } from "@/lib/grafico/tickers";
import { useCanal } from "@/lib/ws/ProvedorTempoReal";

const nenhum = () => undefined;

/** Carrega o ticker pelo REST e assina `ticker:SIMB` (estatísticas de 24 h ao vivo). */
export function CanalTicker({ simbolo }: { simbolo: string }) {
  useEffect(() => {
    const controle = new AbortController();
    api.ticker24h(simbolo, controle.signal).then(publicarTicker, () => {});
    return () => controle.abort();
  }, [simbolo]);
  useCanal(`ticker:${simbolo}` as const, (t) => publicarTicker(t));
  return null;
}

export function useTicker(simbolo: string | null) {
  return useSyncExternalStore(assinarTickers, () => (simbolo ? lerTicker(simbolo) : undefined), nenhum);
}

/** Variação de 24 h com cor e sinal ("+1,25%"). */
export function Variacao24h({ simbolo, className = "" }: { simbolo: string; className?: string }) {
  const t = useTicker(simbolo);
  if (!t) return <span className={`num text-apagado ${className}`}>—</span>;
  const pct = Number(t.variacao_pct);
  return (
    <span className={`num ${pct >= 0 ? "text-alta" : "text-baixa"} ${className}`} data-testid={`variacao-${simbolo}`}>
      {formatarVariacaoPct(pct)}
    </span>
  );
}

/** Barra de estatísticas de 24 h ao lado do preço (variação, máxima, mínima, volume), como na Binance. */
export function Estatisticas24h({ simbolo, base, compacto = false }: { simbolo: string; base?: string; compacto?: boolean }) {
  const t = useTicker(simbolo);
  const item = (rotulo: string, valor: ReactNode, teste: string) => (
    <div className={`flex flex-col leading-tight ${compacto && teste === "ticker-variacao" ? "sr-only" : ""}`}>
      <span className="text-[10px] text-apagado">{rotulo}</span>
      <span className="num text-[12px] text-texto" data-testid={teste}>
        {valor}
      </span>
    </div>
  );
  const pct = t ? Number(t.variacao_pct) : 0;
  return (
    <div className={`flex items-center gap-x-5 gap-y-1 ${compacto ? "whitespace-nowrap" : "flex-wrap"}`} aria-label="Estatísticas de 24 horas" data-testid="estatisticas-24h">
      {item(
        "Variação 24h",
        t ? (
          <span className={pct >= 0 ? "text-alta" : "text-baixa"}>
            {pct >= 0 ? "+" : "−"}
            {formatarPreco(t.variacao.replace(/^-/, ""))} {formatarVariacaoPct(pct)}
          </span>
        ) : (
          "—"
        ),
        "ticker-variacao",
      )}
      {item("Máxima 24h", t ? formatarPreco(t.maxima) : "—", "ticker-maxima")}
      {item("Mínima 24h", t ? formatarPreco(t.minima) : "—", "ticker-minima")}
      {item(`Volume 24h${base ? ` (${base})` : ""}`, t ? formatarVolume(Number(t.volume)) : "—", "ticker-volume")}
    </div>
  );
}
