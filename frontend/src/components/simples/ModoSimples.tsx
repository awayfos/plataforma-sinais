"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useSessao } from "@/components/sessao/ProvedorSessao";
import { SeloResultado } from "@/components/sinais/SeloResultado";
import { CanalTicker, Variacao24h, useTicker } from "@/components/terminal/Estatisticas24h";
import { CanalPreco, PrecoAoVivo } from "@/components/terminal/PrecoAoVivo";
import { ErroEstado, Vazio } from "@/components/ui/Estado";
import { api } from "@/lib/api/endpoints";
import type { Sinal } from "@/lib/api/tipos";
import { numero } from "@/lib/candles";
import { formatarHora, formatarPreco, periodoAteAgora } from "@/lib/formato";
import { caminhoSparkline } from "@/lib/hud/sparkline";
import { emitirAviso, pedirPermissaoNotificacao, permissaoNotificacao } from "@/lib/notificar";
import { agoraServidor } from "@/lib/relogio";
import { ATIVOS_SIMPLES, mensagemAviso, cartaoSimples, nomeCurtoAtivo, novosSinais, ultimosLiquidados } from "@/lib/simples";
import { ROTULO_EXPIRACAO } from "@/lib/sinais";
import { EXPIRACOES } from "@/lib/api/tipos";
import { useAgora } from "@/lib/useAgora";
import { useDados } from "@/lib/useDados";
import { useCanal, useReconexoes } from "@/lib/ws/ProvedorTempoReal";
import { Marca } from "@/components/ui/Marca";
import { AlternadorSimples } from "./AlternadorSimples";
import { CartaoOQueFazer } from "./CartaoOQueFazer";

const SEM_SINAIS: Sinal[] = [];

function BotaoAtivo({ simbolo, selecionado, aoEscolher }: { simbolo: string; selecionado: boolean; aoEscolher: () => void }) {
  return (
    <button
      type="button"
      aria-pressed={selecionado}
      onClick={aoEscolher}
      className={`flex h-11 flex-1 items-center justify-center gap-2 rounded-[10px] border text-sm font-bold ${
        selecionado ? "border-acento bg-acento-fundo text-texto" : "border-borda bg-painel text-apagado"
      }`}
    >
      {nomeCurtoAtivo(simbolo)}
      <span className="flex items-baseline gap-1.5 text-xs font-medium">
        <PrecoAoVivo simbolo={simbolo} />
        <Variacao24h simbolo={simbolo} />
      </span>
    </button>
  );
}

function Sparkline90({ valores, alta }: { valores: number[]; alta: boolean }) {
  const caminho = caminhoSparkline(valores, 358, 90);
  return (
    <svg viewBox="0 0 358 90" width="100%" height="90" preserveAspectRatio="none" role="img" aria-label="Preço nas últimas 24 horas" className={alta ? "text-alta" : "text-baixa"}>
      {caminho ? <path d={caminho} fill="none" stroke="currentColor" strokeWidth="2" vectorEffect="non-scaling-stroke" strokeLinejoin="round" /> : null}
    </svg>
  );
}

/**
 * Modo Simples: escolha do ativo, preço, mini-gráfico e "O que fazer agora" (um cartão por expiração). Só sinais
 * públicos; sem Leitura da IA, situações ou qualquer direção fora dos cartões COMPRAR/VENDER aprovados.
 */
export function ModoSimples() {
  const { layout, salvarLayout } = useSessao();
  const reconexoes = useReconexoes();
  const agora = agoraServidor(useAgora(1000));
  const ciclo = Math.floor(agora / 15_000);

  const ativosQ = useDados("ativos", (s) => api.ativos(s));
  const simbolos = useMemo(() => {
    const lista = (ativosQ.dados ?? []).map((a) => a.simbolo);
    const duo = ATIVOS_SIMPLES.filter((s) => lista.includes(s));
    return duo.length > 0 ? [...duo] : lista.slice(0, 2);
  }, [ativosQ.dados]);
  const simbolo = layout.simbolo && simbolos.includes(layout.simbolo) ? layout.simbolo : (simbolos[0] ?? null);
  const ativo = (ativosQ.dados ?? []).find((a) => a.simbolo === simbolo);
  const aberto = ativo?.aberto ?? true;
  const ticker = useTicker(simbolo);

  // Sinais públicos: REST no início, canal `sinais:SIMB` depois (só vale para o ativo e a conexão em que chegou).
  const sinaisQ = useDados(simbolo ? `simples-sinais:${simbolo}` : null, (s) => api.sinais(simbolo!, s), reconexoes);
  const [vivo, setVivo] = useState<{ simbolo: string; conexao: number; lista: Sinal[] } | null>(null);
  useCanal(simbolo ? (`sinais:${simbolo}` as const) : null, (lista) => {
    if (simbolo) setVivo({ simbolo, conexao: reconexoes, lista });
  });
  const sinais = vivo?.simbolo === simbolo && vivo.conexao === reconexoes ? vivo.lista : (sinaisQ.dados ?? null);
  const porExpiracao = useMemo(() => EXPIRACOES.map((e) => (sinais ?? SEM_SINAIS).find((s) => s.expiracao === e)), [sinais]);

  // Taxa histórica (30 dias, públicos já liquidados) e últimos sinais.
  const histQ = useDados(simbolo ? `simples-hist:${simbolo}` : null, (s) => api.historico({ simbolo: simbolo!, ...periodoAteAgora(30) }, s), reconexoes);
  const areaQ = useDados(simbolo ? `simples-area:${simbolo}` : null, (s) => api.areaSinais({ simbolo: simbolo!, limite: 50 }, s), reconexoes + ciclo);
  const ultimos = useMemo(() => ultimosLiquidados((areaQ.dados ?? []).filter((x) => x.simbolo === simbolo)), [areaQ.dados, simbolo]);

  // Mini-gráfico: 24 barras de 1h.
  const sparkQ = useDados(simbolo ? `simples-spark:${simbolo}` : null, (s) => api.candles({ simbolo: simbolo!, tg: "1h", limite: 24 }, s));
  const valores = useMemo(() => (sparkQ.dados ?? []).map((c) => numero(c.c)), [sparkQ.dados]);
  const alta = ticker ? Number(ticker.variacao_pct) >= 0 : valores.length > 1 ? valores.at(-1)! >= valores[0]! : true;

  // Aviso quando aparecer COMPRAR ou VENDER (tela + Notification API do navegador).
  const avisar = layout.avisarSinais === true;
  const [permissao, setPermissao] = useState(permissaoNotificacao);
  const vistos = useRef(new Set<string>());
  const semeado = useRef<string | null>(null);
  useEffect(() => {
    if (!simbolo || !sinais) return;
    const t = agoraServidor(Date.now());
    // Os que já estavam ativos ao abrir a tela não geram aviso.
    const novos = novosSinais(simbolo, sinais, t, vistos.current);
    if (semeado.current !== simbolo) {
      semeado.current = simbolo;
      return;
    }
    if (!avisar) return;
    for (const s of novos) emitirAviso(mensagemAviso(simbolo, cartaoSimples(s, t), formatarHora));
  }, [sinais, simbolo, avisar]);

  async function alternarAviso(ligar: boolean) {
    if (ligar) setPermissao(await pedirPermissaoNotificacao());
    salvarLayout({ avisarSinais: ligar }).catch(() => {});
  }

  return (
    <div className="mx-auto w-full max-w-md flex-1 px-4 py-4 lg:max-w-5xl lg:py-8">
      {simbolos.map((s) => (
        <span key={s}>
          <CanalPreco simbolo={s} />
          <CanalTicker simbolo={s} />
        </span>
      ))}
      <div className="flex flex-col gap-3.5 lg:grid lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] lg:gap-x-8 lg:gap-y-5">
        <header className="flex items-center justify-between lg:col-span-2">
          <h1 className="text-[15px] font-bold text-texto lg:text-lg">
            <Marca />
          </h1>
          <AlternadorSimples />
        </header>

        <div className="flex flex-col gap-3.5 lg:col-start-1 lg:row-start-2">
          {ativosQ.erro ? (
            <ErroEstado mensagem={ativosQ.erro.message} aoTentarDeNovo={ativosQ.recarregar} />
          ) : (
            <div className="flex gap-2" role="group" aria-label="Ativo">
              {simbolos.map((s) => (
                <BotaoAtivo key={s} simbolo={s} selecionado={s === simbolo} aoEscolher={() => void salvarLayout({ simbolo: s }).catch(() => {})} />
              ))}
            </div>
          )}
          <Sparkline90 valores={valores} alta={alta} />
          {ticker && (
            <p className="num text-xs text-apagado">
              Agora {formatarPreco(ticker.preco)} · 24 h: mín. {formatarPreco(ticker.minima)} · máx. {formatarPreco(ticker.maxima)}
            </p>
          )}
        </div>

        <section aria-labelledby="s-agora" className="flex flex-col gap-2 lg:col-start-2 lg:row-span-2 lg:row-start-2">
          <h2 id="s-agora" className="text-[13px] font-bold text-texto">
            O que fazer agora
          </h2>
          {!aberto ? (
            <p className="rounded-xl border border-borda bg-painel p-3.5 text-sm text-apagado">Mercado fechado: sem sinais fora do horário do ativo.</p>
          ) : sinaisQ.erro && !sinais ? (
            <ErroEstado mensagem={sinaisQ.erro.message} aoTentarDeNovo={sinaisQ.recarregar} />
          ) : (
            <div className="flex flex-col gap-2">
              {EXPIRACOES.map((e, i) => {
                const s = porExpiracao[i];
                if (!s) return sinais ? null : <div key={e} className="h-[68px] animate-pulse rounded-xl border border-borda bg-painel" aria-hidden="true" />;
                return (
                  <CartaoOQueFazer
                    key={e}
                    sinal={s}
                    simbolo={simbolo!}
                    historico={histQ.dados}
                    carregandoHistorico={histQ.carregando}
                    erroHistorico={!!histQ.erro}
                  />
                );
              })}
            </div>
          )}
        </section>

        <div className="flex flex-col gap-3.5 lg:col-start-1 lg:row-start-3">
          <div className="flex flex-col gap-1 rounded-[10px] border border-borda bg-painel px-3 py-2.5">
            <label className="flex cursor-pointer items-center gap-2 text-xs text-suave">
              <span className="flex-1">Avisar quando aparecer COMPRAR ou VENDER</span>
              <input type="checkbox" role="switch" checked={avisar} onChange={(e) => void alternarAviso(e.target.checked)} className="size-4 accent-acento" />
            </label>
            {avisar && permissao !== "granted" && (
              <p className="text-[11px] text-apagado">
                {permissao === "indisponivel" ? "Este navegador não tem notificações: o aviso aparece só na tela." : "Notificações bloqueadas no navegador: o aviso aparece só na tela."}
              </p>
            )}
            <p className="text-[11px] text-apagado">Vale para o ativo escolhido, com esta aba aberta.</p>
          </div>

          <section aria-labelledby="s-ultimos" className="flex flex-col gap-2">
            <h2 id="s-ultimos" className="text-[13px] font-bold text-texto">
              Últimos sinais
            </h2>
            {areaQ.erro && !areaQ.dados ? (
              <ErroEstado mensagem={areaQ.erro.message} aoTentarDeNovo={areaQ.recarregar} />
            ) : areaQ.carregando && !areaQ.dados ? (
              <p className="text-xs text-apagado">Carregando…</p>
            ) : ultimos.length === 0 ? (
              <Vazio titulo="Ainda não há sinais encerrados.">Quando a estratégia aprovada emitir um sinal e ele vencer, o resultado aparece aqui.</Vazio>
            ) : (
              <ul className="flex flex-col divide-y divide-borda rounded-xl border border-borda bg-painel">
                {ultimos.map((x) => (
                  <li key={x.id} className="flex items-center gap-2 px-3 py-2 text-xs">
                    <span className={`w-14 font-bold ${x.direcao === "COMPRA" ? "text-alta" : "text-baixa"}`}>{x.direcao === "COMPRA" ? "COMPRAR" : "VENDER"}</span>
                    <span className="num flex-1 text-apagado">
                      {nomeCurtoAtivo(x.simbolo)} · {ROTULO_EXPIRACAO[x.expiracao]} · {formatarHora(x.decisao_t)}
                    </span>
                    <SeloResultado resultado={x.resultado} />
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>

        <p className="text-[10px] leading-snug text-apagado lg:col-span-2" data-testid="rodape-risco-simples">
          Opções binárias têm alto risco e você pode perder todo o valor investido. Sinal só aparece quando a estratégia foi aprovada em meses novos. Isto não é recomendação de investimento.
        </p>
      </div>
    </div>
  );
}
