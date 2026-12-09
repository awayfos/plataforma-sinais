"use client";

import { useEffect, useState, type ReactNode } from "react";
import { ErroApi } from "@/lib/api/cliente";
import { api } from "@/lib/api/endpoints";
import type { DerivativosFuturos } from "@/lib/api/tipos";
import {
  LIMITE_METRICAS_S,
  LIMITE_RAPIDO_S,
  MSG_SEM_DADOS,
  blocoValido,
  formatarContagem,
  formatarFunding,
  formatarRazao,
  formatarUsd,
  formatarVariacao,
  idadeSegundos,
  rotuloCobertura,
  rotuloIdade,
  segundosAteFunding,
} from "@/lib/derivativos";
import { formatarNumero } from "@/lib/formato";
import { useDados } from "@/lib/useDados";

/** Atualiza a cada 5 s (REST, só leitura) e a cada 1 s o relógio local usado em "atualizado há X s" e na contagem. */
const INTERVALO_BUSCA_MS = 5000;

interface Resposta {
  d: DerivativosFuturos;
  recebidoEm: number;
}

function useDerivativos(simbolo: string, ativa: boolean) {
  const [rodada, setRodada] = useState(0);
  const [agora, setAgora] = useState(() => Date.now());
  const [visivel, setVisivel] = useState(() => typeof document === "undefined" || !document.hidden);
  useEffect(() => {
    const aoMudar = () => setVisivel(!document.hidden);
    document.addEventListener("visibilitychange", aoMudar);
    return () => document.removeEventListener("visibilitychange", aoMudar);
  }, []);
  // 403 (plano sem acesso) é permanente para este usuário: depois dele não há mais consulta.
  const [semAcesso, setSemAcesso] = useState(false);
  const q = useDados<Resposta>(
    `derivativos:${simbolo}`,
    async (sinal) => {
      try {
        const d = await api.derivativos(simbolo, sinal);
        return { d, recebidoEm: Date.now() };
      } catch (e) {
        if (e instanceof ErroApi && e.status === 403) setSemAcesso(true);
        throw e;
      }
    },
    rodada,
  );
  // Sem consulta (nem relógio) com a aba do navegador escondida, o dock recolhido ou o plano sem acesso (403).
  const rodando = ativa && visivel && !semAcesso;
  useEffect(() => {
    if (!rodando) return;
    // Ao voltar (aba visível ou dock aberto), busca logo em vez de esperar o próximo ciclo.
    const logo = setTimeout(() => {
      setRodada((r) => r + 1);
      setAgora(Date.now());
    }, 0);
    const busca = setInterval(() => setRodada((r) => r + 1), INTERVALO_BUSCA_MS);
    const relogio = setInterval(() => setAgora(Date.now()), 1000);
    return () => {
      clearTimeout(logo);
      clearInterval(busca);
      clearInterval(relogio);
    };
  }, [rodando]);
  return { resposta: q.dados, erro: q.erro, carregando: q.carregando, agora };
}

function Rodape({ haS, recebidoEm, agora }: { haS: number; recebidoEm: number; agora: number }) {
  return (
    <p className="mt-1.5 text-[10px] text-apagado" data-testid="frescor">
      {rotuloIdade(idadeSegundos(haS, recebidoEm, agora))} · Binance Futures, só leitura; não é sinal.
    </p>
  );
}

/** Casca comum: carregando, erro (ex.: plano sem modo avançado), sem dados/defasado e o conteúdo do bloco. */
function Quadro<K extends "funding" | "liquidacoes" | "open_interest" | "long_short">({
  simbolo,
  bloco,
  limiteS,
  rotulo,
  ativa,
  children,
}: {
  simbolo: string;
  ativa: boolean;
  bloco: K;
  limiteS: number;
  rotulo: string;
  children: (dados: NonNullable<DerivativosFuturos[K]>, ctx: { recebidoEm: number; agora: number }) => ReactNode;
}) {
  const { resposta, erro, carregando, agora } = useDerivativos(simbolo, ativa);
  if (!resposta) {
    if (erro) return <p className="text-apagado">{erro.status === 403 ? erro.message : MSG_SEM_DADOS}</p>;
    return <p className="text-apagado">{carregando ? "Carregando…" : MSG_SEM_DADOS}</p>;
  }
  const dados = resposta.d[bloco] as DerivativosFuturos[K];
  if (!blocoValido(dados, limiteS, resposta.recebidoEm, agora)) {
    return (
      <p className="text-apagado" role="status">
        {MSG_SEM_DADOS}
      </p>
    );
  }
  return (
    <section aria-label={`${rotulo} de ${simbolo}`}>
      {children(dados as NonNullable<DerivativosFuturos[K]>, { recebidoEm: resposta.recebidoEm, agora })}
      <Rodape haS={(dados as { atualizado_ha_s: number }).atualizado_ha_s} recebidoEm={resposta.recebidoEm} agora={agora} />
    </section>
  );
}

const rotuloCampo = "text-[10px] text-apagado";
const valor = "font-mono text-sm tabular-nums text-texto";

/** Aba "Funding": taxa estimada atual e tempo até o próximo funding. */
export function FundingDoca({ simbolo, ativa = true }: { simbolo: string; ativa?: boolean }) {
  return (
    <Quadro simbolo={simbolo} ativa={ativa} bloco="funding" limiteS={LIMITE_RAPIDO_S} rotulo="Funding">
      {(f, { recebidoEm, agora }) => (
        <div className="flex flex-wrap items-end gap-x-8 gap-y-2">
          <div>
            <div className={rotuloCampo}>Taxa de funding (estimada)</div>
            <div className={valor} data-testid="funding-taxa">
              {formatarFunding(f.taxa)}
            </div>
          </div>
          <div>
            <div className={rotuloCampo}>Próximo funding em</div>
            <div className={valor} data-testid="funding-contagem">
              {formatarContagem(segundosAteFunding(f.faltam_s, recebidoEm, agora))}
            </div>
          </div>
          <p className="max-w-md text-[11px] text-apagado">
            Taxa positiva: quem está comprado (long) paga a quem está vendido (short); negativa: o contrário. Descreve o mercado, não indica direção.
          </p>
        </div>
      )}
    </Quadro>
  );
}

function hora(t: number): string {
  return new Date(t).toISOString().slice(11, 19);
}

/** "parcial (últimos X min)" quando a coleta não cobre a janela inteira: o total não é apresentado como completo. */
function Parcial({ t }: { t: { janela_s: number; cobertura_s: number } }) {
  const r = rotuloCobertura(t.janela_s, t.cobertura_s);
  return r ? (
    <span className="block text-[9px] font-normal text-alerta" data-testid="cobertura-parcial">
      {r}
    </span>
  ) : null;
}

/** Aba "Liquidações": totais long × short em 1 h e 24 h e a lista ao vivo (mais recentes primeiro). */
export function LiquidacoesDoca({ simbolo, ativa = true }: { simbolo: string; ativa?: boolean }) {
  return (
    <Quadro simbolo={simbolo} ativa={ativa} bloco="liquidacoes" limiteS={LIMITE_RAPIDO_S} rotulo="Liquidações">
      {(l) => (
        <div className="grid gap-4 md:grid-cols-[auto_1fr]">
          <table className="font-mono text-[11px] tabular-nums" aria-label="Totais de liquidações">
            <thead className="text-[10px] text-apagado">
              <tr>
                <th className="pr-4 text-left font-normal">Posição liquidada</th>
                <th className="pr-4 text-right font-normal">
                  1 h
                  <Parcial t={l.h1} />
                </th>
                <th className="text-right font-normal">
                  24 h
                  <Parcial t={l.h24} />
                </th>
              </tr>
            </thead>
            <tbody>
              <tr className="text-emerald-400">
                <td className="pr-4">Long</td>
                <td className="pr-4 text-right">{formatarUsd(l.h1.long_usd)} ({l.h1.n_long})</td>
                <td className="text-right">{formatarUsd(l.h24.long_usd)} ({l.h24.n_long})</td>
              </tr>
              <tr className="text-red-400">
                <td className="pr-4">Short</td>
                <td className="pr-4 text-right">{formatarUsd(l.h1.short_usd)} ({l.h1.n_short})</td>
                <td className="text-right">{formatarUsd(l.h24.short_usd)} ({l.h24.n_short})</td>
              </tr>
            </tbody>
          </table>
          {l.itens.length === 0 ? (
            <p className="text-apagado">Nenhuma liquidação registrada nas últimas 24 h.</p>
          ) : (
            <table className="w-full font-mono text-[11px] tabular-nums" aria-label={`Liquidações recentes de ${simbolo}`}>
              <thead className="text-[10px] text-apagado">
                <tr>
                  <th className="text-left font-normal">Hora (UTC)</th>
                  <th className="text-left font-normal">Posição</th>
                  <th className="text-right font-normal">Preço</th>
                  <th className="text-right font-normal">Qtd</th>
                  <th className="text-right font-normal">Valor</th>
                </tr>
              </thead>
              <tbody>
                {l.itens.map((x, i) => (
                  <tr key={`${x.t}-${i}`} className={x.lado === "long" ? "text-emerald-400" : "text-red-400"} data-lado={x.lado}>
                    <td>{hora(x.t)}</td>
                    <td>{x.lado === "long" ? "Long" : "Short"}</td>
                    <td className="text-right">{formatarNumero(x.preco, 2)}</td>
                    <td className="text-right">{formatarNumero(x.qtd, 3)}</td>
                    <td className="text-right">{formatarUsd(x.valor_usd)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </Quadro>
  );
}

/** Aba "Open interest": contratos em aberto e a variação em 1 h e 24 h. */
export function OpenInterestDoca({ simbolo, ativa = true }: { simbolo: string; ativa?: boolean }) {
  const base = simbolo.replace(/USDT$/, "");
  return (
    <Quadro simbolo={simbolo} ativa={ativa} bloco="open_interest" limiteS={LIMITE_RAPIDO_S} rotulo="Open interest">
      {(o) => (
        <div className="flex flex-wrap items-end gap-x-8 gap-y-2">
          <div>
            <div className={rotuloCampo}>Open interest</div>
            <div className={valor} data-testid="oi-valor">
              {formatarNumero(o.valor, 2)} {base}
            </div>
          </div>
          <div>
            <div className={rotuloCampo}>Variação em 1 h</div>
            <div className={valor} data-testid="oi-1h">
              {formatarVariacao(o.variacao_1h_pct)}
            </div>
          </div>
          <div>
            <div className={rotuloCampo}>Variação em 24 h</div>
            <div className={valor} data-testid="oi-24h">
              {formatarVariacao(o.variacao_24h_pct)}
            </div>
          </div>
          <p className="max-w-md text-[11px] text-apagado">
            Total de contratos perpétuos em aberto. “—” quando ainda não há histórico comparável. Descreve o mercado, não indica direção.
          </p>
        </div>
      )}
    </Quadro>
  );
}

/** Aba "Long/Short": razões dos maiores traders e das contas, e a razão de compra/venda a mercado. */
export function LongShortDoca({ simbolo, ativa = true }: { simbolo: string; ativa?: boolean }) {
  return (
    <Quadro simbolo={simbolo} ativa={ativa} bloco="long_short" limiteS={LIMITE_METRICAS_S} rotulo="Long/Short">
      {(m) => (
        <div className="flex flex-wrap items-end gap-x-8 gap-y-2">
          <div>
            <div className={rotuloCampo}>Maiores traders (posições)</div>
            <div className={valor} data-testid="ls-top">
              {formatarRazao(m.top_posicoes)}
            </div>
          </div>
          <div>
            <div className={rotuloCampo}>Todas as contas</div>
            <div className={valor} data-testid="ls-contas">
              {formatarRazao(m.contas)}
            </div>
          </div>
          <div>
            <div className={rotuloCampo}>Compra ÷ venda a mercado (5 min)</div>
            <div className={valor} data-testid="ls-taker">
              {formatarRazao(m.taker_compra_venda)}
            </div>
          </div>
          <p className="max-w-md text-[11px] text-apagado">
            Razão long/short acima de 1,00: mais posições compradas do que vendidas. Dados de 5 em 5 min; descrevem o mercado, não indicam direção.
          </p>
        </div>
      )}
    </Quadro>
  );
}
