"use client";

import type { ReactNode } from "react";
import type { SinalAoVivo } from "@/lib/api/tipos";
import { formatarDuracao, formatarHora, formatarPreco } from "@/lib/formato";
import { ROTULO_EXPIRACAO } from "@/lib/sinais";
import { SeloResultado } from "./SeloResultado";

/** Cartão de um sinal ao vivo: "VENDA · BTCUSDT · 15 min", entrada, janela, vencimento e resultado. */
export function CartaoSinalAoVivo({ sinal, agora, children }: { sinal: SinalAoVivo; agora: number; children?: ReactNode }) {
  const compra = sinal.direcao === "COMPRA";
  const dentro = sinal.resultado === null && agora <= sinal.janela_ate;
  const vencido = agora >= sinal.vencimento_t;
  return (
    <article
      aria-label={`${sinal.direcao} · ${sinal.simbolo} · ${ROTULO_EXPIRACAO[sinal.expiracao]}`}
      className={`relative overflow-hidden rounded-lg border bg-painel ${dentro ? (compra ? "border-alta/50" : "border-baixa/50") : "border-borda"}`}
    >
      <span aria-hidden="true" className={`absolute inset-y-0 left-0 w-1 ${compra ? "bg-alta" : "bg-baixa"}`} />
      <div className="space-y-2 py-3 pr-4 pl-5">
        <header className="flex items-center justify-between gap-2">
          <h3 className="text-sm font-semibold">
            <span className={compra ? "text-alta" : "text-baixa"}>{sinal.direcao}</span>
            <span className="text-suave"> · {sinal.simbolo} · {ROTULO_EXPIRACAO[sinal.expiracao]}</span>
          </h3>
          <div className="flex items-center gap-1.5">
            {sinal.modo === "sombra" && (
              <span className="rounded bg-painel-2 px-1.5 py-0.5 text-[10px] font-semibold text-apagado uppercase" title="Visível só para o admin">
                Sombra
              </span>
            )}
            <SeloResultado resultado={sinal.resultado} />
          </div>
        </header>
        {sinal.resultado === null && (
          <p className={`rounded-md border px-3 py-1.5 text-xs ${dentro ? "border-borda-forte bg-fundo" : "border-baixa/40 bg-baixa/10 font-semibold text-baixa"}`}>
            {dentro ? (
              <>
                Entre até {formatarHora(sinal.janela_ate)} · restam{" "}
                <span data-testid="contagem-entrada" className="num font-semibold text-texto">
                  {formatarDuracao(sinal.janela_ate - agora)}
                </span>
              </>
            ) : vencido ? (
              "Vencido: aguardando a liquidação"
            ) : (
              "Fora da janela, não entre"
            )}
          </p>
        )}
        <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-xs">
          <dt className="text-apagado">Preço de entrada (IA)</dt>
          <dd className="num text-right text-texto">{formatarPreco(sinal.preco_referencia)}</dd>
          {sinal.tolerancia !== null && (
            <>
              <dt className="text-apagado">Tolerância</dt>
              <dd className="num text-right">± {formatarPreco(sinal.tolerancia)}</dd>
            </>
          )}
          <dt className="text-apagado">Horário da entrada</dt>
          <dd className="num text-right">{formatarHora(sinal.decisao_t)}</dd>
          <dt className="text-apagado">Vencimento</dt>
          <dd className="num text-right">{formatarHora(sinal.vencimento_t)}</dd>
          <dt className="text-apagado">Preço final</dt>
          <dd className="num text-right text-texto" data-testid="preco-final">
            {formatarPreco(sinal.preco_final)}
          </dd>
        </dl>
        {sinal.resultado !== null && (
          <p className="text-[11px] text-apagado">Liquidado automaticamente pela regra da Exnova (preço de 1 s da Binance no vencimento).</p>
        )}
        {children}
      </div>
    </article>
  );
}
