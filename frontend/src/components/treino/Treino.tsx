"use client";

import Link from "next/link";
import { useState } from "react";
import { paraErroApi, type ErroApi } from "@/lib/api/cliente";
import {
  apiEducacao,
  EXPIRACOES_TREINO,
  TEMPOS_TREINO,
  type Anotacao,
  type DecisaoTreino,
  type EstatisticasTreino,
  type ExpiracaoTreino,
  type Figura,
  type RevelacaoTreino,
  type RodadaTreino,
  type TempoTreino,
} from "@/lib/api/educacao";
import { formatarDataHora, formatarPercentual, formatarPreco } from "@/lib/formato";
import { useDados } from "@/lib/useDados";
import { GraficoDidatico, velasDaApi } from "@/components/educacao/GraficoDidatico";
import { ErroEducacao } from "@/components/educacao/comum";
import { botao, campoBase, rotulo } from "@/components/ui/estilos";
import { Carregando } from "@/components/ui/Estado";

const DURACAO: Record<TempoTreino, number> = { "1m": 60_000, "5m": 300_000, "15m": 900_000 };
const ATIVOS = [
  { simbolo: "BTCUSDT", nome: "Bitcoin" },
  { simbolo: "ETHUSDT", nome: "Ethereum" },
];

const RESULTADO: Record<RevelacaoTreino["resultado"], { texto: string; cor: string }> = {
  WIN: { texto: "WIN", cor: "border-alta/50 bg-alta/10 text-alta" },
  LOSS: { texto: "LOSS", cor: "border-baixa/50 bg-baixa/10 text-baixa" },
  EMPATE: { texto: "EMPATE (valor devolvido)", cor: "border-borda-forte bg-painel-2 text-neutro" },
  SEM_DADO: { texto: "SEM DADO", cor: "border-borda-forte bg-painel-2 text-neutro" },
  NAO_OPEROU: { texto: "NÃO OPEROU", cor: "border-info/40 bg-info/10 text-info" },
};

const VEREDITO: Record<EstatisticasTreino["veredito"], string> = {
  sem_dados: "Ainda sem operações decididas.",
  amostra_pequena: "Amostra pequena (menos de 30 decididas): qualquer taxa ainda pode ser sorte.",
  acima: "Acima do equilíbrio com 95% de confiança.",
  abaixo: "Abaixo do equilíbrio com 95% de confiança.",
  inconclusivo: "Inconclusivo: o equilíbrio está dentro do intervalo.",
};

function minutos(ms: number): string {
  const m = Math.round(ms / 60_000);
  return `${m} min`;
}

function figuraDaRodada(rodada: RodadaTreino, revelacao: RevelacaoTreino | null): Figura {
  const contexto = revelacao ? revelacao.candles : rodada.candles;
  const futuro = revelacao?.futuro ?? [];
  const todas = [...contexto, ...futuro];
  const anotacoes: Anotacao[] = [{ tipo: "linha", preco: Number(revelacao?.preco_entrada ?? rodada.preco_entrada), rotulo: "Preço de entrada", tracejada: true }];
  if (revelacao) {
    const dur = DURACAO[rodada.tg];
    const i = todas.findIndex((c) => c.t <= revelacao.vencimento_t - 1 && revelacao.vencimento_t - 1 < c.t + dur);
    if (i >= 0) anotacoes.push({ tipo: "vertical", i, rotulo: `Vencimento ${revelacao.expiracao}`, cor: "ouro" });
  }
  return {
    id: `treino-${rodada.id}`,
    titulo: `Rodada de treino · ${rodada.simbolo} ${rodada.tg}`,
    legenda: "Gráfico histórico real da Binance.",
    origem: { fonte: "Binance", simbolo: rodada.simbolo, tg: rodada.tg, inicio_utc: revelacao ? formatarDataHora(revelacao.corte_t) : "data oculta até a resposta" },
    candles: velasDaApi(todas),
    anotacoes,
    indicadores: [{ tipo: "ema", periodo: 9 }, { tipo: "ema", periodo: 21 }],
  };
}

function Estatisticas({ e }: { e: EstatisticasTreino }) {
  const intervalo = e.wilson_inf !== null && e.wilson_sup !== null ? `${formatarPercentual(e.wilson_inf)} a ${formatarPercentual(e.wilson_sup)}` : "—";
  return (
    <section aria-labelledby="titulo-estatisticas" className="rounded-lg border border-borda bg-painel p-4" data-testid="estatisticas-treino">
      <h2 id="titulo-estatisticas" className="text-[11px] font-semibold tracking-[0.12em] text-apagado uppercase">
        Seu desempenho no treino
      </h2>
      <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
        <dt className="text-apagado">Rodadas</dt>
        <dd className="num text-right text-texto">{e.rodadas}</dd>
        <dt className="text-apagado">Vitórias / derrotas</dt>
        <dd className="num text-right text-texto">
          {e.vitorias} / {e.derrotas}
          {e.empates ? ` · ${e.empates} emp.` : ""}
        </dd>
        <dt className="text-apagado">Não operou</dt>
        <dd className="num text-right text-texto">{e.nao_operar}</dd>
        <dt className="text-apagado">Taxa de acerto</dt>
        <dd className="num text-right text-texto" data-testid="taxa-treino">
          {e.taxa === null ? "—" : formatarPercentual(e.taxa)}
        </dd>
        <dt className="text-apagado">IC 95% (Wilson)</dt>
        <dd className="num text-right text-texto">{intervalo}</dd>
        <dt className="text-apagado">Equilíbrio (payout {Math.round(e.payout * 100)}%)</dt>
        <dd className="num text-right text-texto">{formatarPercentual(e.equilibrio, 2)}</dd>
        <dt className="text-apagado">Sequência atual / melhor</dt>
        <dd className="num text-right text-texto">
          {e.sequencia_atual} / {e.melhor_sequencia}
        </dd>
      </dl>
      <p className="mt-3 text-xs leading-relaxed text-suave" data-testid="veredito-treino">
        {VEREDITO[e.veredito]}{" "}
        <Link href="/aprender/validacao-e-sinais-falsos" className="text-ouro hover:underline">
          Entenda o intervalo
        </Link>
      </p>
    </section>
  );
}

export function Treino() {
  const estat = useDados("treino:estatisticas", (s) => apiEducacao.estatisticasTreino(s));
  const [simbolo, setSimbolo] = useState("BTCUSDT");
  const [tg, setTg] = useState<TempoTreino>("1m");
  const [expiracao, setExpiracao] = useState<ExpiracaoTreino>("15m");
  const [rodada, setRodada] = useState<RodadaTreino | null>(null);
  const [revelacao, setRevelacao] = useState<RevelacaoTreino | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState<ErroApi | null>(null);
  const estatisticas = revelacao?.estatisticas ?? estat.dados;

  async function novaRodada() {
    setOcupado(true);
    setErro(null);
    try {
      setRodada(await apiEducacao.novaRodada(simbolo, tg));
      setRevelacao(null);
    } catch (e) {
      setErro(paraErroApi(e));
    } finally {
      setOcupado(false);
    }
  }

  async function responder(decisao: DecisaoTreino) {
    if (!rodada) return;
    setOcupado(true);
    setErro(null);
    try {
      setRevelacao(await apiEducacao.responderRodada(rodada.id, decisao, expiracao));
    } catch (e) {
      setErro(paraErroApi(e));
    } finally {
      setOcupado(false);
    }
  }

  if (estat.erro?.codigo === "recurso_nao_incluido") {
    return (
      <main className="mx-auto w-full max-w-5xl px-4 py-6">
        <ErroEducacao erro={estat.erro} />
      </main>
    );
  }

  return (
    <main className="mx-auto grid w-full max-w-6xl gap-5 px-4 py-6 sm:px-6 lg:grid-cols-[1fr_300px]">
      <div className="min-w-0 space-y-4">
        <header>
          <h1 className="text-xl font-semibold text-texto">Modo treino</h1>
          <p className="mt-1 max-w-2xl text-sm text-suave">
            Um trecho real do histórico da Binance, cortado num instante sorteado. Decida COMPRA, VENDA ou NÃO OPERAR e a
            expiração; o servidor só mostra o que aconteceu depois da sua resposta, liquidando pela regra de vencimento da
            Exnova. Sem dinheiro envolvido.
          </p>
        </header>

        <div className="flex flex-wrap items-end gap-3 rounded-lg border border-borda bg-painel p-3">
          <label>
            <span className={rotulo}>Ativo</span>
            <select value={simbolo} onChange={(e) => setSimbolo(e.target.value)} className={`${campoBase} py-1.5`}>
              {ATIVOS.map((a) => (
                <option key={a.simbolo} value={a.simbolo}>
                  {a.nome} ({a.simbolo})
                </option>
              ))}
            </select>
          </label>
          <label>
            <span className={rotulo}>Tempo gráfico</span>
            <select value={tg} onChange={(e) => setTg(e.target.value as TempoTreino)} className={`${campoBase} py-1.5`}>
              {TEMPOS_TREINO.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
          </label>
          <button type="button" onClick={() => void novaRodada()} disabled={ocupado} className={botao.primario}>
            {rodada ? "Nova rodada" : "Começar"}
          </button>
        </div>

        {erro && <ErroEducacao erro={erro} />}
        {ocupado && !rodada && <Carregando rotulo="Sorteando um trecho do histórico…" linhas={5} />}

        {rodada && (
          <section aria-label="Rodada atual" className="space-y-3">
            <GraficoDidatico
              figura={figuraDaRodada(rodada, revelacao)}
              realce={revelacao ? { de: rodada.candles.length, rotulo: "Depois da sua decisão" } : undefined}
              rotuloAcessivel={revelacao ? "Gráfico com o que aconteceu depois da decisão" : "Gráfico até o instante da decisão"}
            />
            <p className="text-xs text-apagado">
              {revelacao ? (
                <>Trecho de {formatarDataHora(revelacao.corte_t)} (horário de Brasília). </>
              ) : (
                <>Data oculta até a resposta. Preços e volume normalizados (entrada = 100). </>
              )}
              Preço de entrada: <span className="num text-texto">{formatarPreco(revelacao?.preco_entrada ?? rodada.preco_entrada)}</span> (fechamento do último
              candle visível).
            </p>

            {!revelacao ? (
              <div className="space-y-3 rounded-lg border border-borda bg-painel p-4">
                <fieldset>
                  <legend className={rotulo}>Expiração (vencimento alinhado ao relógio, como na Exnova)</legend>
                  <div className="mt-1 flex flex-wrap gap-2">
                    {EXPIRACOES_TREINO.map((e) => (
                      <label
                        key={e}
                        className={`cursor-pointer rounded-md border px-3 py-1.5 text-sm ${expiracao === e ? "border-ouro bg-ouro/10 text-texto" : "border-borda text-suave"}`}
                      >
                        <input type="radio" name="expiracao" value={e} checked={expiracao === e} onChange={() => setExpiracao(e)} className="sr-only" />
                        {e} · vence em {minutos(rodada.vencimentos[e])}
                      </label>
                    ))}
                  </div>
                </fieldset>
                <div className="flex flex-wrap gap-2">
                  <button type="button" disabled={ocupado} onClick={() => void responder("COMPRA")} className="rounded-md bg-alta px-4 py-2 text-sm font-semibold text-fundo disabled:opacity-50">
                    COMPRA
                  </button>
                  <button type="button" disabled={ocupado} onClick={() => void responder("VENDA")} className="rounded-md bg-baixa px-4 py-2 text-sm font-semibold text-fundo disabled:opacity-50">
                    VENDA
                  </button>
                  <button type="button" disabled={ocupado} onClick={() => void responder("NAO_OPERAR")} className={botao.secundario}>
                    NÃO OPERAR
                  </button>
                </div>
                <p className="text-[11px] text-apagado">
                  Por que o tempo até o vencimento varia?{" "}
                  <Link href="/aprender/expiracao-e-janela-de-compra" className="text-ouro hover:underline">
                    Veja a aula sobre a janela de compra
                  </Link>
                  .
                </p>
              </div>
            ) : (
              <Revelacao r={revelacao} />
            )}
          </section>
        )}
      </div>

      <aside className="space-y-4">
        {estatisticas ? <Estatisticas e={estatisticas} /> : estat.erro ? <ErroEducacao erro={estat.erro} aoTentarDeNovo={estat.recarregar} /> : <Carregando linhas={4} />}
        <p className="text-[11px] leading-relaxed text-apagado">
          Treino não é sinal: o objetivo é medir a sua leitura com honestidade. Resolução de 1 minuto (histórico
          candles_1m); a corretora pode diferir em resultados apertados.
        </p>
      </aside>
    </main>
  );
}

function Revelacao({ r }: { r: RevelacaoTreino }) {
  const res = RESULTADO[r.resultado];
  const entrada = Number(r.preco_entrada);
  return (
    <div className="space-y-4">
      <div className={`rounded-lg border p-4 ${res.cor}`} role="status" data-testid="resultado-treino">
        <p className="text-lg font-semibold">{res.texto}</p>
        <p className="mt-1 text-sm text-suave">
          {r.decisao === "NAO_OPERAR" ? "Você não operou" : `Você escolheu ${r.decisao}`} com expiração {r.expiracao}. Entrada{" "}
          <span className="num text-texto">{formatarPreco(r.preco_entrada)}</span>, vencimento às{" "}
          <span className="num text-texto">{formatarDataHora(r.vencimento_t)}</span> com preço{" "}
          <span className="num text-texto">{r.preco_vencimento ? formatarPreco(r.preco_vencimento) : "—"}</span>.
        </p>
      </div>

      <div className="rounded-lg border border-borda bg-painel p-4">
        <h3 className="text-[11px] font-semibold tracking-[0.12em] text-apagado uppercase">O que teria acontecido em cada expiração</h3>
        <ul className="mt-2 space-y-1 text-sm">
          {EXPIRACOES_TREINO.map((e) => {
            const f = r.finais[e];
            const v = f === null ? null : Number(f);
            const lado = v === null ? "sem dado" : v > entrada ? "subiu (COMPRA ganharia)" : v < entrada ? "caiu (VENDA ganharia)" : "empate";
            return (
              <li key={e} className="flex justify-between gap-3">
                <span className="text-suave">
                  {e} · {minutos(r.vencimentos[e] - r.corte_t)}
                </span>
                <span className="num text-texto">
                  {f ? formatarPreco(f) : "—"} · {lado}
                </span>
              </li>
            );
          })}
        </ul>
      </div>

      <div className="rounded-lg border border-borda bg-painel p-4" data-testid="analise-naquele-momento">
        <h3 className="text-[11px] font-semibold tracking-[0.12em] text-apagado uppercase">O que a análise da plataforma dizia naquele momento</h3>
        {r.analise ? (
          <>
            <p className="mt-1 text-[11px] text-apagado">Mesmo cálculo do painel ao vivo, só com dados até o instante do corte.</p>
            <ul className="mt-2 space-y-1.5">
              {r.analise.resumo.map((frase) => (
                <li key={frase} className="flex gap-2 text-sm text-texto">
                  <span className="mt-[7px] size-1 shrink-0 rounded-full bg-ouro" aria-hidden="true" />
                  {frase}
                </li>
              ))}
            </ul>
          </>
        ) : (
          <p className="mt-2 text-sm text-apagado">Sem histórico suficiente para a análise neste trecho.</p>
        )}
        <p className="mt-3 text-[11px] text-apagado">A análise descreve; não é sinal. Nenhum sinal foi validado até hoje.</p>
      </div>
    </div>
  );
}
