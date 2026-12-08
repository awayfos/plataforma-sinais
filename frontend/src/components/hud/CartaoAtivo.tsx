"use client";

import { useMemo, useSyncExternalStore } from "react";
import { api } from "@/lib/api/endpoints";
import type { Ativo } from "@/lib/api/tipos";
import { formatarPreco } from "@/lib/formato";
import { assinarPrecos, lerPreco } from "@/lib/precos";
import { extremos, posicaoNaFaixa } from "@/lib/hud/sparkline";
import { useDados } from "@/lib/useDados";
import { useTicker } from "@/components/terminal/Estatisticas24h";
import { Esqueleto } from "./Esqueleto";

const nenhum = () => undefined;

function BarraFaixa({ rotulo, min, max, valor }: { rotulo: string; min: number | null; max: number | null; valor: number | null }) {
  if (min === null || max === null) return <Esqueleto className="h-8" />;
  const pos = valor === null ? 0.5 : posicaoNaFaixa(valor, min, max);
  return (
    <div>
      <div className="flex justify-between text-[10px] text-apagado">
        <span>{rotulo}</span>
      </div>
      <div className="relative mt-1.5 h-1.5 rounded-full bg-borda" role="img" aria-label={`${rotulo}: de ${formatarPreco(min)} a ${formatarPreco(max)}; preço em ${Math.round(pos * 100)}% da faixa`}>
        <span className="absolute top-1/2 h-3 w-1 -translate-x-1/2 -translate-y-1/2 rounded-sm bg-acento" style={{ left: `${pos * 100}%` }} data-testid={`marcador-${rotulo}`} />
      </div>
      <div className="num mt-1 flex justify-between text-[11px] text-suave">
        <span>{formatarPreco(min)}</span>
        <span>{formatarPreco(max)}</span>
      </div>
    </div>
  );
}

/** Cartão do ativo: faixa do dia (24 h do ticker) e das 52 semanas (candles diários). */
export function CartaoAtivo({ ativo }: { ativo: Ativo | undefined }) {
  const simbolo = ativo?.simbolo ?? null;
  const t = useTicker(simbolo);
  const preco = useSyncExternalStore(assinarPrecos, () => (simbolo ? lerPreco(simbolo) : undefined), nenhum);
  const anoQ = useDados(simbolo ? `ano:${simbolo}` : null, (s) => api.candles({ simbolo: simbolo!, tg: "1d", limite: 365 }, s));
  const ano = useMemo(() => extremos(anoQ.dados ?? []), [anoQ.dados]);
  if (!ativo) return <Esqueleto className="h-24" rotulo="Carregando ativo" />;
  const atual = preco ? Number(preco.preco) : t ? Number(t.preco) : null;
  return (
    <div className="space-y-3">
      <p className="text-[12px] text-suave">
        <span className="font-semibold text-texto">{ativo.nome}</span> · <span className="text-apagado">{ativo.classe}</span>
      </p>
      <BarraFaixa rotulo="Faixa do dia" min={t ? Number(t.minima) : null} max={t ? Number(t.maxima) : null} valor={atual} />
      <BarraFaixa rotulo="Faixa de 52 semanas" min={ano?.min ?? null} max={ano?.max ?? null} valor={atual} />
    </div>
  );
}
