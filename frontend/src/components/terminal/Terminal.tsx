"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "@/lib/api/endpoints";
import type { Analise, Candle, Desenho, IndicadoresGrafico, Sinal, TempoGrafico } from "@/lib/api/tipos";
import { CacheLRU, useDadosEmCache } from "@/lib/grafico/cacheSeries";
import { normalizarConfig } from "@/lib/grafico/configIndicadores";
import { HistoricoDesenhos, LIMITE_LAYOUT_BYTES, arredondarDesenho, tamanhoLayout, validarDesenhos, type Ferramenta } from "@/lib/grafico/desenhos";
import { casasDoTick } from "@/lib/grafico/formatoPreco";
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
import { ConfigIndicadoresDialogo } from "./ConfigIndicadores";
import { CanalTicker, Estatisticas24h } from "./Estatisticas24h";
import { Grafico } from "./Grafico";
import { ListaObservacao } from "./ListaObservacao";
import { PainelAlertas } from "./PainelAlertas";
import { PainelAnalise } from "./PainelAnalise";
import { SituacaoAgora } from "./SituacaoAgora";
import { CanalPreco, PrecoAoVivo } from "./PrecoAoVivo";
import { TabelaSinais } from "./TabelaSinais";

const INDICADORES_PADRAO: IndicadoresGrafico = { ema: true, bollinger: false, vwap: false, rsi: true, macd: false };
const LIMITE_CANDLES = 500;
/** Páginas do histórico infinito (o backend aceita até 1500). */
const LIMITE_PAGINA = 1000;
const SEM_CANDLES: never[] = [];
const SEM_DESENHOS: Desenho[] = [];
const TECLAS_FERRAMENTA: Record<string, Ferramenta> = { t: "tendencia", r: "raio", h: "linha", j: "raioH", z: "zona" };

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
  const [avisoDesenhos, setAvisoDesenhos] = useState(false);

  const simbolo = useMemo(() => {
    const valido = (s: string | null | undefined) => !!s && ativos.some((a) => a.simbolo === s);
    if (valido(simboloEscolhido)) return simboloEscolhido;
    if (valido(layout.simbolo)) return layout.simbolo!;
    return ativos.find((a) => a.aberto)?.simbolo ?? ativos[0]?.simbolo ?? null;
  }, [ativos, layout.simbolo, simboloEscolhido]);
  const tempo: TempoGrafico = tempoEscolhido ?? layout.tempo ?? "1m";
  const ativo = ativos.find((a) => a.simbolo === simbolo);
  const casasAtivo = ativo?.precisao_preco ?? casasDoTick(ativo?.tick) ?? 2;
  const aberto = ativo?.aberto ?? false;
  const indicadores = useMemo(() => ({ ...INDICADORES_PADRAO, ...layout.indicadores }), [layout.indicadores]);
  const config = useMemo(() => normalizarConfig(layout.configIndicadores), [layout.configIndicadores]);
  const desenhos = useMemo(() => (simbolo ? validarDesenhos(layout.desenhos?.[simbolo]) : []), [layout.desenhos, simbolo]);
  const favoritos = useMemo(() => layout.favoritos ?? [], [layout.favoritos]);
  const ima = layout.ima ?? false;
  const [configAberta, setConfigAberta] = useState(false);

  function salvar(parcial: Parameters<typeof salvarLayout>[0]) {
    setErroSalvar(false);
    salvarLayout(parcial).catch(() => setErroSalvar(true));
  }

  // Candles: histórico por REST + candle em formação pelo WebSocket. Com cache por ativo:tempo: trocar de
  // tempo gráfico mantém a série anterior na tela até a nova chegar (B12).
  const [cacheCandles] = useState(() => new CacheLRU<Candle[]>(12));
  const chaveSerie = simbolo ? `${simbolo}:${tempo}` : null;
  const candlesQ = useDadosEmCache(
    chaveSerie,
    (s) => api.candles({ simbolo: simbolo!, tg: tempo, limite: LIMITE_CANDLES }, s),
    cacheCandles,
    reconexoes,
  );
  // A série na tela pode ainda ser a anterior: o gráfico recebe o ativo/tempo dela, não o pedido.
  const [simboloExibido, tempoExibido] = (candlesQ.chaveDados ?? chaveSerie ?? ":").split(":") as [string, TempoGrafico];
  const tempoGrafico: TempoGrafico = candlesQ.chaveDados ? tempoExibido : tempo;
  // Os ticks do candle em formação vão direto para o gráfico (imperativo, um quadro por vez);
  // aqui o canal só é observado para mostrar erros do servidor.
  const canalCandles = simbolo ? (`candles:${simbolo}:${tempo}` as const) : null;
  const canalGrafico = candlesQ.chaveDados ? (`candles:${simboloExibido}:${tempoExibido}` as const) : canalCandles;
  const buscarHistorico = useCallback(
    (ate: number, sinal: AbortSignal) => api.candles({ simbolo: simboloExibido, tg: tempoExibido, ate, limite: LIMITE_PAGINA }, sinal),
    [simboloExibido, tempoExibido],
  );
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
  const marcacoes = useMemo(() => marcacoesDeSinais(area, tempoGrafico), [area, tempoGrafico]);

  // Desenhos com desfazer/refazer por ativo (o histórico recomeça se a lista mudar por fora).
  // Mapa mutável estável (não é estado de tela): a versão abaixo força a re-renderização dos botões.
  const [historicos] = useState(() => new Map<string, HistoricoDesenhos>());
  const [, setVersaoDesenhos] = useState(0);
  function historicoDe(s: string): HistoricoDesenhos {
    let h = historicos.get(s);
    if (!h) historicos.set(s, (h = new HistoricoDesenhos(desenhos)));
    if (h.lista !== desenhos && JSON.stringify(h.lista) !== JSON.stringify(desenhos)) h.reiniciar(desenhos);
    return h;
  }
  function gravarDesenhos(lista: Desenho[]) {
    if (!simbolo) return;
    salvar({ desenhos: { ...layout.desenhos, [simbolo]: lista } });
    setVersaoDesenhos((v) => v + 1);
  }
  function mudarDesenhos(lista: Desenho[]) {
    if (!simbolo) return;
    const arredondada = lista.map((d) => arredondarDesenho(d, casasAtivo));
    // O servidor recusa layouts acima de 64 KB: crescer além da folga é recusado; apagar/mover sempre vale.
    const cresceu = arredondada.length > desenhos.length;
    if (cresceu && tamanhoLayout({ ...layout, desenhos: { ...layout.desenhos, [simbolo]: arredondada } }) > LIMITE_LAYOUT_BYTES) {
      setAvisoDesenhos(true);
      return;
    }
    setAvisoDesenhos(false);
    gravarDesenhos(historicoDe(simbolo).aplicar(arredondada));
  }
  function adicionarDesenho(d: Desenho) {
    mudarDesenhos([...desenhos, d]);
  }
  function removerDesenho(id: string) {
    mudarDesenhos(desenhos.filter((d) => d.id !== id));
  }
  function desfazer() {
    const lista = simbolo ? historicoDe(simbolo).desfazer() : null;
    if (lista) gravarDesenhos(lista);
  }
  function refazer() {
    const lista = simbolo ? historicoDe(simbolo).refazer() : null;
    if (lista) gravarDesenhos(lista);
  }
  const historicoAtual = simbolo ? historicos.get(simbolo) : undefined;

  // Atalhos: Ctrl+Z / Ctrl+Y (ou Ctrl+Shift+Z), Esc volta ao cursor, Alt+T/R/H/J/Z escolhem a ferramenta.
  const atalhos = useRef({ desfazer, refazer });
  useEffect(() => {
    atalhos.current = { desfazer, refazer };
  });
  useEffect(() => {
    const tecla = (e: KeyboardEvent) => {
      const alvo = e.target as HTMLElement | null;
      if (alvo && (alvo.tagName === "INPUT" || alvo.tagName === "TEXTAREA" || alvo.tagName === "SELECT" || alvo.isContentEditable)) return;
      const k = e.key.toLowerCase();
      const letra = e.code.startsWith("Key") ? e.code.slice(3).toLowerCase() : k;
      if ((e.ctrlKey || e.metaKey) && k === "z") {
        e.preventDefault();
        if (e.shiftKey) atalhos.current.refazer();
        else atalhos.current.desfazer();
      } else if ((e.ctrlKey || e.metaKey) && k === "y") {
        e.preventDefault();
        atalhos.current.refazer();
      } else if (e.key === "Escape") {
        setFerramenta("cursor");
      } else if (e.altKey && letra in TECLAS_FERRAMENTA) {
        e.preventDefault();
        setFerramenta(TECLAS_FERRAMENTA[letra]!);
      }
    };
    window.addEventListener("keydown", tecla);
    return () => window.removeEventListener("keydown", tecla);
  }, []);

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
              <span key={a.simbolo}>
                <CanalPreco simbolo={a.simbolo} />
                <CanalTicker simbolo={a.simbolo} />
              </span>
            ))}
            <ListaObservacao
              ativos={ativos}
              selecionado={simbolo}
              favoritos={favoritos}
              aoAlternarFavorito={(s) =>
                salvar({ favoritos: favoritos.includes(s) ? favoritos.filter((x) => x !== s) : [...favoritos, s] })
              }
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
        <div className="flex flex-wrap items-center gap-x-5 gap-y-1 border-b border-borda px-3 py-2">
          <div className="flex items-center gap-3">
            <h1 className="num text-sm font-semibold">{simbolo ?? "—"}</h1>
            {simbolo && <PrecoAoVivo simbolo={simbolo} className="text-sm font-semibold" />}
            {ativo && <span className="text-xs text-apagado">{ativo.nome}</span>}
            {ativo && !ativo.aberto && <span className="rounded bg-painel-2 px-1.5 py-0.5 text-[10px] font-semibold text-apagado uppercase">Fechado</span>}
          </div>
          {simbolo && ativo?.aberto && <Estatisticas24h simbolo={simbolo} base={simbolo.replace(/USDT$|BRL$|USD$/, "") || undefined} />}
          {avisoDesenhos && (
            <span role="alert" className="ml-auto text-[11px] text-alerta">
              Limite de desenhos atingido — apague alguns.
            </span>
          )}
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
          aoLimparDesenhos={() => mudarDesenhos([])}
          som={som}
          aoMudarSom={setSom}
          config={config}
          aoConfigurarIndicadores={() => setConfigAberta(true)}
          ima={ima}
          aoMudarIma={(v) => salvar({ ima: v })}
          podeDesfazer={historicoAtual?.podeDesfazer ?? false}
          podeRefazer={historicoAtual?.podeRefazer ?? false}
          aoDesfazer={desfazer}
          aoRefazer={refazer}
        />
        {configAberta && (
          <ConfigIndicadoresDialogo
            config={config}
            aoSalvar={(c) => salvar({ configIndicadores: c })}
            aoFechar={() => setConfigAberta(false)}
          />
        )}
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
            {candlesQ.carregando && candlesQ.dados && candlesQ.chaveDados !== chaveSerie && (
              <span role="status" className="absolute top-2 right-16 z-20 rounded bg-painel-2 px-2 py-0.5 text-[11px] text-apagado">
                Carregando {tempo}…
              </span>
            )}
            <Grafico
              candles={candlesQ.dados ?? SEM_CANDLES}
              canal={canalGrafico}
              tempo={tempoGrafico}
              casas={casasAtivo}
              indicadores={indicadores}
              config={config}
              paineis={avancado}
              desenhos={simboloExibido === simbolo ? desenhos : SEM_DESENHOS}
              ferramenta={ferramenta}
              ima={ima}
              aoCriarDesenho={adicionarDesenho}
              aoMudarDesenhos={mudarDesenhos}
              aoTerminarDesenho={() => setFerramenta("cursor")}
              buscarHistorico={buscarHistorico}
              rotulo={`Gráfico de candles de ${simbolo ?? ""} em ${tempo}`}
              marcacoes={simboloExibido === simbolo ? marcacoes : undefined}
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
        {simbolo && <SituacaoAgora simbolo={simbolo} aberto={aberto} />}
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
          {simbolo && <PainelAlertas simbolo={simbolo} />}
        </section>
      </aside>
    </main>
  );
}
