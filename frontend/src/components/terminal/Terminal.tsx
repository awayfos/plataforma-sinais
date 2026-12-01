"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "@/lib/api/endpoints";
import type { Analise, Desenho, IndicadoresGrafico, Sinal, TempoGrafico } from "@/lib/api/tipos";
import { useDados } from "@/lib/useDados";
import { useCanal, useReconexoes, useStatusTempoReal } from "@/lib/ws/ProvedorTempoReal";
import { useSessao } from "@/components/sessao/ProvedorSessao";
import { Carregando, ErroEstado, Vazio } from "@/components/ui/Estado";
import { tituloPainel } from "@/components/ui/estilos";
import { AreaSinais } from "@/components/sinais/AreaSinais";
import { BotaoEntrei } from "@/components/diario/BotaoEntrei";
import { AlertaRisco } from "@/components/risco/AlertaRisco";
import { marcacoesDeSinais } from "@/lib/marcadores";
import { agoraServidor } from "@/lib/relogio";
import { useAgora } from "@/lib/useAgora";
import { tocarAlerta } from "./alerta";
import { BarraFerramentas } from "./BarraFerramentas";
import { CartaoSinal } from "./CartaoSinal";
import { Grafico, type Ferramenta } from "./Grafico";
import { ListaAtivos } from "./ListaAtivos";
import { PainelAnalise } from "./PainelAnalise";
import { CanalPreco, PrecoAoVivo } from "./PrecoAoVivo";
import { TabelaSinais } from "./TabelaSinais";

const INDICADORES_PADRAO: IndicadoresGrafico = { ema: true, bollinger: false, vwap: false, rsi: true, macd: false };
const LIMITE_CANDLES = 500;
const SEM_CANDLES: never[] = [];

function maisRecente(a: Analise | null | undefined, b: Analise | null | undefined): Analise | null {
  if (!a) return b ?? null;
  if (!b) return a;
  return b.t > a.t ? b : a;
}

export function Terminal() {
  const { usuario, layout, salvarLayout } = useSessao();
  const avancado = usuario?.modo === "avancado";
  const status = useStatusTempoReal();
  const reconexoes = useReconexoes();
  // Sem tempo real, o que está na tela pode estar velho: avisa e esmaece até reconectar e recarregar.
  const desatualizado = status === "reconectando" || status === "encerrado" || status === "indisponivel";
  // Erros enviados pelo servidor num canal (ex.: ativo fora do plano, canais demais).
  const [erroCanal, setErroCanal] = useState<{ canal: string; mensagem: string } | null>(null);
  const registrarErro = (canal: string) => (erro: { mensagem: string }) => setErroCanal({ canal, mensagem: erro.mensagem });

  const ativosQ = useDados("ativos", (s) => api.ativos(s));
  const ativos = useMemo(() => ativosQ.dados ?? [], [ativosQ.dados]);

  const [simboloEscolhido, setSimboloEscolhido] = useState<string | null>(null);
  const [tempoEscolhido, setTempoEscolhido] = useState<TempoGrafico | null>(null);
  const [ferramenta, setFerramenta] = useState<Ferramenta>("cursor");
  const [som, setSom] = useState(false);
  const [erroSalvar, setErroSalvar] = useState(false);

  const simbolo = useMemo(() => {
    const valido = (s: string | null | undefined) => !!s && ativos.some((a) => a.simbolo === s);
    if (valido(simboloEscolhido)) return simboloEscolhido;
    if (valido(layout.simbolo)) return layout.simbolo!;
    return ativos.find((a) => a.aberto)?.simbolo ?? ativos[0]?.simbolo ?? null;
  }, [ativos, layout.simbolo, simboloEscolhido]);
  const tempo: TempoGrafico = tempoEscolhido ?? layout.tempo ?? "1m";
  const ativo = ativos.find((a) => a.simbolo === simbolo);
  const aberto = ativo?.aberto ?? false;
  const indicadores = useMemo(() => ({ ...INDICADORES_PADRAO, ...layout.indicadores }), [layout.indicadores]);
  const desenhos = useMemo(() => (simbolo ? (layout.desenhos?.[simbolo] ?? []) : []), [layout.desenhos, simbolo]);

  function salvar(parcial: Parameters<typeof salvarLayout>[0]) {
    setErroSalvar(false);
    salvarLayout(parcial).catch(() => setErroSalvar(true));
  }

  // Candles: histórico por REST + candle em formação pelo WebSocket.
  const chaveSerie = simbolo ? `${simbolo}:${tempo}` : null;
  const candlesQ = useDados(
    chaveSerie,
    (s) => api.candles({ simbolo: simbolo!, tg: tempo, limite: LIMITE_CANDLES }, s),
    reconexoes,
  );
  // Os ticks do candle em formação vão direto para o gráfico (imperativo, um quadro por vez);
  // aqui o canal só é observado para mostrar erros do servidor.
  const canalCandles = simbolo ? (`candles:${simbolo}:${tempo}` as const) : null;
  const canalAnalise = simbolo && aberto ? (`analise:${simbolo}` as const) : null;
  const canalSinais = simbolo && aberto ? (`sinais:${simbolo}` as const) : null;
  useCanal(canalCandles, () => {}, registrarErro(canalCandles ?? ""));

  // Análise e sinais: REST no início, WebSocket depois.
  const analiseQ = useDados(simbolo && aberto ? `analise:${simbolo}` : null, (s) => api.analise(simbolo!, s), reconexoes);
  const [analiseVivo, setAnaliseVivo] = useState<Analise | null>(null);
  useCanal(canalAnalise, setAnaliseVivo, registrarErro(canalAnalise ?? ""));
  const analise = maisRecente(analiseQ.dados, analiseVivo?.simbolo === simbolo ? analiseVivo : null);

  const sinaisQ = useDados(simbolo && aberto ? `sinais:${simbolo}` : null, (s) => api.sinais(simbolo!, s), reconexoes);
  // A lista do WebSocket só vale para o ativo e a conexão em que chegou; depois de trocar de ativo ou
  // reconectar, o REST recarregado volta a mandar.
  const [sinaisVivo, setSinaisVivo] = useState<{ simbolo: string; conexao: number; lista: Sinal[] } | null>(null);
  useCanal(
    canalSinais,
    (lista) => {
      if (simbolo) setSinaisVivo({ simbolo, conexao: reconexoes, lista });
    },
    registrarErro(canalSinais ?? ""),
  );
  const mensagemCanal =
    erroCanal && ([canalCandles, canalAnalise, canalSinais] as (string | null)[]).includes(erroCanal.canal) ? erroCanal.mensagem : null;
  const sinais =
    sinaisVivo?.simbolo === simbolo && sinaisVivo.conexao === reconexoes ? sinaisVivo.lista : (sinaisQ.dados ?? null);
  const ativosSinal = useMemo(() => (sinais ?? []).filter((s) => s.direcao !== "AGUARDAR"), [sinais]);

  // Alerta sonoro para cada sinal novo (efeito externo, sem estado).
  const vistos = useRef(new Set<string>());
  useEffect(() => {
    let novo = false;
    for (const s of ativosSinal) {
      const chave = `${simbolo}:${s.expiracao}:${s.direcao}:${s.janela_ate}`;
      if (!vistos.current.has(chave)) {
        vistos.current.add(chave);
        novo = true;
      }
    }
    if (novo && som) tocarAlerta();
  }, [ativosSinal, simbolo, som]);

  // Área de sinais (só sinais públicos; o admin pode ver também os do modo sombra) e marcações no gráfico.
  const agora = agoraServidor(useAgora(1000));
  const ciclo = Math.floor(agora / 15_000);
  const [verSombra, setVerSombra] = useState(false);
  const admin = usuario?.papel === "admin";
  const areaQ = useDados(simbolo ? `area:${simbolo}` : null, (s) => api.areaSinais({ simbolo: simbolo!, limite: 50 }, s), reconexoes + ciclo);
  const sombraQ = useDados(
    admin && verSombra && simbolo ? `sombra:${simbolo}` : null,
    (s) => api.admin.sombraSinais({ simbolo: simbolo!, modo: "sombra", limite: 50 }, s),
    reconexoes + ciclo,
  );
  const area = useMemo(
    () => [...(areaQ.dados ?? []), ...(verSombra ? (sombraQ.dados ?? []) : [])].filter((x) => x.simbolo === simbolo),
    [areaQ.dados, sombraQ.dados, verSombra, simbolo],
  );
  const marcacoes = useMemo(() => marcacoesDeSinais(area, tempo), [area, tempo]);

  function adicionarDesenho(d: Desenho) {
    if (!simbolo) return;
    salvar({ desenhos: { ...layout.desenhos, [simbolo]: [...desenhos, d] } });
  }
  function removerDesenho(id: string) {
    if (!simbolo) return;
    salvar({ desenhos: { ...layout.desenhos, [simbolo]: desenhos.filter((d) => d.id !== id) } });
  }

  if (ativosQ.erro) {
    return (
      <main className="p-6">
        <ErroEstado mensagem={ativosQ.erro.message} aoTentarDeNovo={ativosQ.recarregar} />
      </main>
    );
  }

  return (
    <main className="grid min-h-0 flex-1 grid-cols-1 gap-px bg-borda lg:h-[calc(100dvh-3rem-1.875rem)] lg:flex-none lg:grid-cols-[200px_minmax(0,1fr)_minmax(340px,400px)] lg:grid-rows-[minmax(0,1fr)]">
      <aside className="bg-painel p-2 lg:overflow-y-auto" aria-label="Lista de ativos">
        <h2 className={`${tituloPainel} hidden px-2 pt-1 pb-2 lg:block`}>Ativos</h2>
        {ativosQ.carregando && ativos.length === 0 ? (
          <Carregando rotulo="Carregando ativos…" />
        ) : ativos.length === 0 ? (
          <Vazio titulo="Nenhum ativo disponível" />
        ) : (
          <div className="overflow-x-auto lg:overflow-visible">
            {ativos.filter((a) => a.aberto).map((a) => (
              <CanalPreco key={a.simbolo} simbolo={a.simbolo} />
            ))}
            <ListaAtivos
              ativos={ativos}
              selecionado={simbolo}
              aoSelecionar={(s) => {
                if (s !== simbolo) {
                  setSinaisVivo(null);
                  setAnaliseVivo(null);
                }
                setSimboloEscolhido(s);
                salvar({ simbolo: s });
              }}
            />
          </div>
        )}
      </aside>

      <section className="flex min-h-[460px] min-w-0 flex-col bg-painel" aria-label="Gráfico">
        <div className="flex items-center gap-3 border-b border-borda px-3 py-2">
          <h1 className="num text-sm font-semibold">{simbolo ?? "—"}</h1>
          {simbolo && <PrecoAoVivo simbolo={simbolo} className="text-sm font-semibold" />}
          {ativo && <span className="text-xs text-apagado">{ativo.nome}</span>}
          {ativo && !ativo.aberto && <span className="rounded bg-painel-2 px-1.5 py-0.5 text-[10px] font-semibold text-apagado uppercase">Fechado</span>}
          {erroSalvar && (
            <span role="status" className="ml-auto text-[11px] text-alerta">
              Não foi possível salvar no servidor; mantido neste navegador.
            </span>
          )}
        </div>
        <BarraFerramentas
          tempo={tempo}
          aoMudarTempo={(t) => {
            setTempoEscolhido(t);
            salvar({ tempo: t });
          }}
          ferramenta={ferramenta}
          aoMudarFerramenta={setFerramenta}
          indicadores={indicadores}
          aoMudarIndicador={(k, v) => salvar({ indicadores: { ...indicadores, [k]: v } })}
          avancado={avancado}
          desenhos={desenhos}
          aoRemoverDesenho={removerDesenho}
          aoLimparDesenhos={() => simbolo && salvar({ desenhos: { ...layout.desenhos, [simbolo]: [] } })}
          som={som}
          aoMudarSom={setSom}
        />
        {candlesQ.erro ? (
          <div className="p-4">
            <ErroEstado mensagem={candlesQ.erro.message} aoTentarDeNovo={candlesQ.recarregar} />
          </div>
        ) : (
          <div className="relative flex min-h-0 flex-1 flex-col">
            {candlesQ.carregando && !candlesQ.dados && (
              <div className="absolute inset-0 z-20 flex items-center justify-center bg-painel/60">
                <span role="status" className="text-xs text-apagado">
                  Carregando candles…
                </span>
              </div>
            )}
            <Grafico
              candles={candlesQ.dados ?? SEM_CANDLES}
              canal={canalCandles}
              tempo={tempo}
              indicadores={indicadores}
              paineis={avancado}
              desenhos={desenhos}
              ferramenta={ferramenta}
              aoCriarDesenho={adicionarDesenho}
              rotulo={`Gráfico de candles de ${simbolo ?? ""} em ${tempo}`}
              marcacoes={marcacoes}
            />
          </div>
        )}
      </section>

      <aside className="flex min-w-0 flex-col gap-px bg-borda lg:overflow-y-auto" aria-label="Sinais e análise">
        <AlertaRisco revalidar={reconexoes + Math.floor(agora / 60_000)} />
        {desatualizado && (
          <p role="status" className="bg-alerta/10 px-4 py-2 text-[12px] font-medium text-alerta">
            {status === "indisponivel"
              ? "Conexão ao vivo indisponível. Tentando de novo a cada minuto; sinais e análise podem estar desatualizados."
              : "Conexão em tempo real perdida. Sinais e análise podem estar desatualizados; reconectando…"}
          </p>
        )}
        {mensagemCanal && (
          <p role="alert" className="bg-baixa/10 px-4 py-2 text-[12px] font-medium text-baixa">
            {mensagemCanal}
          </p>
        )}
        <section className="bg-painel px-4 py-3" aria-labelledby="t-sinais">
          <h2 id="t-sinais" className={`${tituloPainel} mb-2`}>
            Sinais por expiração
          </h2>
          {!aberto && ativo ? (
            <p className="py-3 text-sm text-apagado">Mercado fechado: sem sinais fora do horário do ativo.</p>
          ) : sinaisQ.erro && !sinais ? (
            <ErroEstado mensagem={sinaisQ.erro.message} aoTentarDeNovo={sinaisQ.recarregar} />
          ) : (
            <>
              {ativosSinal.length > 0 && simbolo && (
                <div className={`mb-3 space-y-2 transition-opacity ${desatualizado ? "pointer-events-none opacity-40" : ""}`} aria-disabled={desatualizado}>
                  {ativosSinal.map((s) => (
                    <div key={`${s.expiracao}:${s.janela_ate}`} className="space-y-1.5">
                      <CartaoSinal sinal={s} simbolo={simbolo} />
                      <BotaoEntrei
                        simbolo={simbolo}
                        expiracao={s.expiracao}
                        direcao={s.direcao === "COMPRA" ? "COMPRA" : "VENDA"}
                        ate={s.janela_ate}
                        agora={agora}
                      />
                    </div>
                  ))}
                </div>
              )}
              <TabelaSinais sinais={sinais} />
            </>
          )}
        </section>
        {(area.length > 0 || admin) && simbolo && (
          <section className="bg-painel px-4 py-3" aria-labelledby="t-area">
            <div className="mb-2 flex items-center justify-between gap-2">
              <h2 id="t-area" className={tituloPainel}>
                Área de sinais
              </h2>
              {admin && (
                <label className="flex items-center gap-1.5 text-[11px] text-apagado">
                  <input type="checkbox" checked={verSombra} onChange={(e) => setVerSombra(e.target.checked)} />
                  Ver modo sombra (só admin)
                </label>
              )}
            </div>
            <AreaSinais
              sinais={area}
              agora={agora}
              vazio="Nenhum sinal publicado: nenhuma estratégia aprovada ainda."
              acao={(x) =>
                x.modo === "publico" && agora <= x.janela_ate ? (
                  <BotaoEntrei simbolo={x.simbolo} expiracao={x.expiracao} direcao={x.direcao} sinalId={x.id} ate={x.janela_ate} agora={agora} />
                ) : null
              }
            />
          </section>
        )}
        {simbolo && aberto && (
          <section className="bg-painel px-4 py-3" aria-labelledby="t-entrei">
            <h2 id="t-entrei" className={`${tituloPainel} mb-2`}>
              Registrar minha operação
            </h2>
            <BotaoEntrei simbolo={simbolo} />
            <p className="mt-1.5 text-[11px] text-apagado">Um toque registra no seu diário o horário e o preço de agora; o resultado sai sozinho no vencimento.</p>
          </section>
        )}
        <section
          className={`flex-1 bg-painel transition-opacity ${desatualizado ? "opacity-50" : ""}`}
          aria-labelledby="t-analise"
        >
          <h2 id="t-analise" className={`${tituloPainel} px-4 pt-3`}>
            Análise
          </h2>
          <PainelAnalise
            analise={analise}
            modo={usuario?.modo ?? "essencial"}
            aberto={aberto || !ativo}
            erro={analiseQ.erro && !analise ? analiseQ.erro.message : null}
            aoTentarDeNovo={analiseQ.recarregar}
          />
        </section>
      </aside>
    </main>
  );
}
