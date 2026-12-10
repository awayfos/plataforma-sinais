"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "@/lib/api/endpoints";
import type { Analise, Candle, Desenho, Sinal, TempoGrafico } from "@/lib/api/tipos";
import { CacheLRU, useDadosEmCache } from "@/lib/grafico/cacheSeries";
import { HistoricoDesenhos, MAX_DESENHOS_POR_ATIVO, arredondarDesenho, excedeLimite, validarDesenhos, type Ferramenta } from "@/lib/grafico/desenhos";
import { casasDoTick } from "@/lib/grafico/formatoPreco";
import { useDados } from "@/lib/useDados";
import { useCanal, useReconexoes, useStatusTempoReal } from "@/lib/ws/ProvedorTempoReal";
import { useSessao } from "@/components/sessao/ProvedorSessao";
import { ErroEstado } from "@/components/ui/Estado";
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
import { CanalTicker, Estatisticas24h, Variacao24h } from "./Estatisticas24h";
import { Grafico, type AcoesGrafico } from "./Grafico";
import { PainelAlertas } from "./PainelAlertas";
import { PainelAnalise } from "./PainelAnalise";
import { CartaoCondicao, DetalhesLeitura, LeituraIA, SinalValidadoBloco } from "./LeituraSemaforo";
import { SituacaoAgora } from "./SituacaoAgora";
import { CanalPreco, PrecoAoVivo } from "./PrecoAoVivo";
import { TabelaSinais } from "./TabelaSinais";
import { acaoDoAtalho } from "@/lib/hud/atalhos";
import { alternarCamada, alternarSecao, lerLayoutHud, type AbaDoca, type LayoutHud, type TemaHud } from "@/lib/hud/layout";
import type { Periodo } from "@/lib/hud/periodos";
import { tempoParaPeriodo } from "@/lib/hud/periodos";
import { aplicarTema } from "@/lib/hud/tema";
import { AjudaAtalhos } from "@/components/hud/AjudaAtalhos";
import { AppShell } from "@/components/hud/AppShell";
import { BarraDesenho } from "@/components/hud/BarraDesenho";
import { TEMPOS_DIARIOS } from "@/lib/candles";
import { PainelObjetos } from "./desenho/PainelObjetos";
import { DialogoIndicadores } from "./indicadores/DialogoIndicadores";
import type { TipoIndicador } from "@/lib/grafico/indicadores/catalogo";
import { MAX_INSTANCIAS, novaInstancia, type InstanciaIndicador } from "@/lib/grafico/indicadores/instancias";
import { perfilPadrao15m, resolverIndicadores } from "@/lib/grafico/indicadores/migracao";
import { BarraSuperior } from "@/components/hud/BarraSuperior";
import { BuscaAtivo } from "@/components/hud/BuscaAtivo";
import { CartaoAtivo } from "@/components/hud/CartaoAtivo";
import { DockInferior } from "@/components/hud/DockInferior";
import { EsqueletoPainel } from "@/components/hud/Esqueleto";
import { Favoritos } from "@/components/hud/Favoritos";
import { PresetsPeriodo } from "@/components/hud/PresetsPeriodo";
import { MenteDaIADoca } from "@/components/hud/MenteDaIADoca";
import { LivroDoca } from "@/components/terminal/LivroDoca";
import { NegociosDoca } from "@/components/terminal/NegociosDoca";
import { FundingDoca, LiquidacoesDoca, LongShortDoca, OpenInterestDoca } from "@/components/terminal/DerivativosDoca";
import { Secao } from "@/components/hud/Secao";
import { publicarTicker } from "@/lib/grafico/tickers";
import { ABAS_DOCA } from "@/lib/hud/layout";
import type { ReactNode } from "react";

const LIMITE_CANDLES = 500;
/** Páginas do histórico infinito (o backend aceita até 1500). */
const LIMITE_PAGINA = 1000;
const SEM_CANDLES: never[] = [];
const SEM_DESENHOS: Desenho[] = [];
const TECLAS_FERRAMENTA: Record<string, Ferramenta> = {
  t: "tendencia",
  r: "raio",
  e: "reta",
  h: "linha",
  j: "raioH",
  v: "vertical",
  c: "canal",
  z: "zona",
  x: "retangulo",
  f: "fib",
  n: "texto",
  m: "regua",
  l: "long",
  s: "short",
};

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
  const [avisoLimite, setAvisoLimite] = useState<string | null>(null);
  const [selecionado, setSelecionado] = useState<string | null>(null);
  const [objetosAberto, setObjetosAberto] = useState(false);
  const [indicadoresAberto, setIndicadoresAberto] = useState(false);
  const [avisoPeriodo, setAvisoPeriodo] = useState<string | null>(null);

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
  // Salvas (ou migradas do legado); sem nada salvo, o perfil padrão 15m. Só grava quando o usuário muda algo.
  const { instanciasIndicadores, indicadores: legadoInd, configIndicadores: legadoCfg, indicadoresMigrados: migrados } = layout;
  const resolvidos = useMemo(
    () => resolverIndicadores({ instanciasIndicadores, indicadores: legadoInd, configIndicadores: legadoCfg, indicadoresMigrados: migrados }),
    [instanciasIndicadores, legadoInd, legadoCfg, migrados],
  );
  const instancias = resolvidos.instancias;
  const pendentesLegado = resolvidos.pendentes;
  const contagemInstancias = useMemo(() => {
    const c: Partial<Record<TipoIndicador, number>> = {};
    for (const i of instancias) c[i.tipo] = (c[i.tipo] ?? 0) + 1;
    return c;
  }, [instancias]);
  const desenhos = useMemo(() => (simbolo ? validarDesenhos(layout.desenhos?.[simbolo]) : []), [layout.desenhos, simbolo]);
  const favoritos = useMemo(() => layout.favoritos ?? [], [layout.favoritos]);
  const ima = layout.ima ?? true;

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
  // A aprovação das estratégias só vem do REST (o canal ao vivo não a traz): vale a última resposta do ativo.
  const sinalValidado = analiseQ.dados?.simbolo === simbolo ? (analiseQ.dados.sinal_validado ?? null) : null;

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
  // Camadas no tempo do gráfico: a análise traz as de 1m; de 3m em diante o backend recalcula no próprio
  // tempo (períodos encerrados), senão as de 1m ficariam espremidas numa barra de 1h ou 1d.
  const camadasQ = useDados(
    candlesQ.chaveDados && tempoGrafico !== "1m" ? `camadas:${simboloExibido}:${tempoGrafico}` : null,
    (s) => api.camadas(simboloExibido, tempoGrafico, s),
    reconexoes + Math.floor(agora / 60_000),
  );
  const camadasGrafico =
    tempoGrafico === "1m" ? (analise?.simbolo === simboloExibido ? (analise.camadas ?? null) : null) : (camadasQ.dados ?? null);

  const [verSombra, setVerSombra] = useState(false);
  const admin = usuario?.papel === "admin";
  const areaQ = useDados(simbolo ? `area:${simbolo}` : null, (s) => api.areaSinais({ simbolo: simbolo!, limite: 50 }, s), reconexoes + ciclo);
  const sombraQ = useDados(
    admin && simbolo ? `sombra:${simbolo}` : null,
    (s) => api.admin.sombraSinais({ simbolo: simbolo!, modo: "sombra", limite: 50 }, s),
    reconexoes + ciclo,
  );
  const area = useMemo(
    () => [...(areaQ.dados ?? []), ...(verSombra ? (sombraQ.dados ?? []) : [])].filter((x) => x.simbolo === simbolo),
    [areaQ.dados, sombraQ.dados, verSombra, simbolo],
  );
  // Só admin: operações de papel da IA (estratégia ia_trader, modo sombra) marcadas no gráfico.
  const operacoesIA = useMemo(
    () => (admin ? (sombraQ.dados ?? []).filter((x) => x.simbolo === simbolo && x.estrategia.startsWith("ia_trader") && !area.some((a) => a.id === x.id)) : []),
    [admin, sombraQ.dados, simbolo, area],
  );
  const marcacoes = useMemo(() => marcacoesDeSinais([...area, ...operacoesIA], tempoGrafico), [area, operacoesIA, tempoGrafico]);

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
  /** Salva só se couber no limite do layout; senão recusa esta mudança, avisa e deixa o resto salvável. */
  function salvarSeCouber(parcial: Parameters<typeof salvarLayout>[0], mensagem: string): boolean {
    if (excedeLimite(layout, { ...layout, ...parcial })) {
      setAvisoLimite(mensagem);
      return false;
    }
    setAvisoLimite(null);
    salvar(parcial);
    return true;
  }
  const MSG_DESENHOS = "Limite de desenhos atingido — apague alguns.";
  const MSG_INDICADORES = "Limite do layout atingido — remova alguns indicadores ou desenhos.";
  function mudarDesenhos(lista: Desenho[]) {
    if (!simbolo) return;
    const arredondada = lista.map((d) => arredondarDesenho(d, casasAtivo));
    // Máximo por ativo: o 201º é recusado (nada de passo de desfazer vazio nem corte silencioso).
    if (arredondada.length > MAX_DESENHOS_POR_ATIVO) {
      setAvisoLimite(MSG_DESENHOS);
      return;
    }
    // Qualquer mudança (criar, texto, estilo, ocultar/bloquear todos) passa pela mesma checagem de tamanho.
    if (excedeLimite(layout, { ...layout, desenhos: { ...layout.desenhos, [simbolo]: arredondada } })) {
      setAvisoLimite(MSG_DESENHOS);
      return;
    }
    setAvisoLimite(null);
    gravarDesenhos(historicoDe(simbolo).aplicar(arredondada));
  }
  function mudarInstancias(lista: InstanciaIndicador[]) {
    // Ao gravar as instâncias, o estado legado (interruptores e períodos) já foi absorvido: sai do layout.
    // Se algum indicador legado não coube no limite, as chaves ficam (nada é descartado) até haver espaço.
    const absorvido = pendentesLegado === 0 ? { indicadores: undefined, configIndicadores: undefined, indicadoresMigrados: true } : {};
    salvarSeCouber({ instanciasIndicadores: lista, ...absorvido }, MSG_INDICADORES);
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

  // ---- HUD: layout salvo (camadas, seções, doca, tema), atalhos, tela cheia, captura, latência ----
  const hud = useMemo(() => lerLayoutHud(layout.hud), [layout.hud]);
  const mudarHud = (novo: LayoutHud) => salvar({ hud: novo });
  const acoesGrafico = useRef<AcoesGrafico>(null);
  const [buscaAberta, setBuscaAberta] = useState(false);
  const [ajudaAberta, setAjudaAberta] = useState(false);
  const [latenciaMs, setLatenciaMs] = useState<number | null>(null);
  const [relogio, setRelogio] = useState("");

  useEffect(() => {
    aplicarTema(hud.tema);
  }, [hud.tema]);

  // Latência da API: ida e volta do ticker de 24 h (que também mantém o ticker fresco), a cada 30 s.
  useEffect(() => {
    if (!simbolo || status !== "conectado") return;
    let vivo = true;
    const controle = new AbortController();
    const medir = () => {
      const t0 = performance.now();
      api.ticker24h(simbolo, controle.signal).then(
        (t) => {
          if (!vivo) return;
          setLatenciaMs(performance.now() - t0);
          publicarTicker(t);
        },
        () => {},
      );
    };
    medir();
    const id = setInterval(medir, 30_000);
    return () => {
      vivo = false;
      controle.abort();
      clearInterval(id);
    };
  }, [simbolo, status]);

  // Relógio do rodapé do gráfico (Brasília).
  useEffect(() => {
    const f = new Intl.DateTimeFormat("pt-BR", { timeZone: "America/Sao_Paulo", hour: "2-digit", minute: "2-digit", second: "2-digit", hourCycle: "h23" });
    const atualizar = () => setRelogio(`${f.format(new Date())} UTC−3`);
    atualizar();
    const id = setInterval(atualizar, 1000);
    return () => clearInterval(id);
  }, []);

  function escolherSimbolo(s: string) {
    if (s !== simbolo) {
      setSinaisVivo(null);
      setAnaliseVivo(null);
    }
    setSimboloEscolhido(s);
    salvar({ simbolo: s });
  }
  function alternarFavorito(s: string) {
    salvar({ favoritos: favoritos.includes(s) ? favoritos.filter((x) => x !== s) : [...favoritos, s] });
  }
  function mudarTema(t: TemaHud) {
    mudarHud({ ...hud, tema: t });
  }
  function telaCheia() {
    const el = document.querySelector<HTMLElement>('[data-testid="hud"]');
    if (document.fullscreenElement) void document.exitFullscreen();
    else void el?.requestFullscreen?.();
  }
  function capturar() {
    const canvas = acoesGrafico.current?.capturar();
    if (!canvas) return;
    canvas.toBlob((blob) => {
      if (!blob) return;
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${simbolo ?? "grafico"}-${tempo}.png`;
      a.click();
      URL.revokeObjectURL(url);
    });
  }
  function escolherPeriodo(p: Periodo) {
    const fim = Date.now();
    const alvo = tempoParaPeriodo(p, tempoGrafico, fim);
    if (alvo !== tempo) {
      setTempoEscolhido(alvo);
      salvar({ tempo: alvo });
    }
    setAvisoPeriodo(null);
    // Espera a série do tempo certo, pagina o histórico e enquadra; histórico curto mostra tudo com aviso.
    void acoesGrafico.current?.periodo(p, alvo).then(({ curto, cancelado }) => {
      if (!cancelado && curto) setAvisoPeriodo(`O histórico disponível é menor que ${p}: mostrando tudo.`);
    });
  }

  const salvarRef = useRef(salvar);
  useEffect(() => {
    salvarRef.current = salvar;
  });
  const hudRef = useRef({ hud, mudarHud, telaCheia });
  useEffect(() => {
    hudRef.current = { hud, mudarHud, telaCheia };
  });
  useEffect(() => {
    const tecla = (e: KeyboardEvent) => {
      const alvo = e.target as HTMLElement | null;
      const acao = acaoDoAtalho({
        key: e.key,
        alvoEditavel: !!alvo && (["INPUT", "TEXTAREA", "SELECT"].includes(alvo.tagName) || alvo.isContentEditable),
        ctrl: e.ctrlKey,
        meta: e.metaKey,
        alt: e.altKey,
        shift: e.shiftKey,
      });
      if (!acao) return;
      const { hud: h, mudarHud: mudar, telaCheia: tela } = hudRef.current;
      e.preventDefault();
      switch (acao.tipo) {
        case "tempo":
          setTempoEscolhido(acao.tempo);
          salvarRef.current({ tempo: acao.tempo });
          break;
        case "camada":
          mudar(alternarCamada(h, acao.id));
          break;
        case "tema":
          mudar({ ...h, tema: h.tema === "escuro" ? "claro" : "escuro" });
          break;
        case "painel":
          mudar({ ...h, painelDireito: !h.painelDireito });
          break;
        case "doca":
          mudar({ ...h, docaAberta: !h.docaAberta });
          break;
        case "busca":
          setBuscaAberta(true);
          break;
        case "tela-cheia":
          tela();
          break;
        case "ajuda":
          setAjudaAberta(true);
          break;
      }
    };
    window.addEventListener("keydown", tecla);
    return () => window.removeEventListener("keydown", tecla);
  }, []);
  const alertasQ = useDados("alertas:sino", (sinal) => api.alertas.listar(sinal), reconexoes + Math.floor(agora / 60_000));
  const alertasAtivos = (alertasQ.dados ?? []).filter((a) => a.ativo).length;

  if (ativosQ.erro) {
    return (
      <main className="p-6">
        <ErroEstado mensagem={ativosQ.erro.message} aoTentarDeNovo={ativosQ.recarregar} />
      </main>
    );
  }

  // "Mente da IA" é só do admin (paper trading não validado).
  const abasDoca = admin ? ABAS_DOCA : ABAS_DOCA.filter((a) => a !== "mente");
  const abaDoca = abasDoca.includes(hud.doca) ? hud.doca : abasDoca[0]!;
  const simbolosAoVivo = [...new Set([...(simbolo ? [simbolo] : []), ...favoritos])].filter((s) => ativos.find((a) => a.simbolo === s)?.aberto);
  const sec = (id: keyof LayoutHud["secoes"]) => ({ aberta: hud.secoes[id], aoAlternar: () => mudarHud(alternarSecao(hud, id)) });

  const aviso = (
    <>
      {pendentesLegado > 0 && (
        <p role="status" className="bg-alerta/10 px-4 py-1 text-[11px] text-alerta">
          {pendentesLegado} {pendentesLegado === 1 ? "indicador antigo não coube" : "indicadores antigos não couberam"} no limite de 20; remova algum para trazê-{pendentesLegado === 1 ? "lo" : "los"} ao gráfico.
        </p>
      )}
      {avisoLimite && (
        <p role="alert" className="bg-alerta/10 px-4 py-1 text-[11px] text-alerta">
          {avisoLimite}
        </p>
      )}
      {erroSalvar && (
        <p role="status" className="bg-alerta/10 px-4 py-1 text-[11px] text-alerta">
          Não foi possível salvar no servidor; mantido neste navegador.
        </p>
      )}
    </>
  );

  const barra = (
    <BarraFerramentas
      tempo={tempo}
      aoMudarTempo={(t) => {
        setTempoEscolhido(t);
        salvar({ tempo: t });
      }}
      ferramenta={ferramenta}
      aoMudarFerramenta={setFerramenta}
      desenhos={desenhos}
      aoRemoverDesenho={removerDesenho}
      aoLimparDesenhos={() => mudarDesenhos([])}
      som={som}
      aoMudarSom={setSom}
      aoAbrirIndicadores={() => setIndicadoresAberto(true)}
      ima={ima}
      aoMudarIma={(v) => salvar({ ima: v })}
      podeDesfazer={historicoAtual?.podeDesfazer ?? false}
      podeRefazer={historicoAtual?.podeRefazer ?? false}
      aoDesfazer={desfazer}
      aoRefazer={refazer}
      semDesenho
      camadas={hud.camadas}
      aoAlternarCamada={(id) => mudarHud(alternarCamada(hud, id))}
      temCamadas={!!analise?.camadas}
      tipo={hud.tipo}
      aoMudarTipo={(t) => mudarHud({ ...hud, tipo: t })}
      log={hud.log}
      porcentagem={hud.porcentagem}
      aoMudarEscala={(e) => mudarHud({ ...hud, ...e })}
      aoCapturar={capturar}
      aoTelaCheia={telaCheia}
      painelDireito={hud.painelDireito}
      aoAlternarPainel={() => mudarHud({ ...hud, painelDireito: !hud.painelDireito })}
      docaAberta={hud.docaAberta}
      aoAlternarDoca={() => mudarHud({ ...hud, docaAberta: !hud.docaAberta })}
    />
  );

  const grafico = candlesQ.erro ? (
    <div className="p-4">
      <ErroEstado mensagem={candlesQ.erro.message} aoTentarDeNovo={candlesQ.recarregar} />
    </div>
  ) : (
    <div className="relative flex min-h-0 flex-1 flex-col">
      {avisoPeriodo && (
        <button type="button" role="status" onClick={() => setAvisoPeriodo(null)} className="absolute top-2 left-1/2 z-30 -translate-x-1/2 rounded bg-painel-2 px-3 py-1 text-[12px] text-suave shadow">
          {avisoPeriodo}
        </button>
      )}
      {indicadoresAberto && (
        <DialogoIndicadores
          contagem={contagemInstancias}
          diario={TEMPOS_DIARIOS.includes(tempoGrafico)}
          aoRestaurarPadrao={() => mudarInstancias(perfilPadrao15m())}
          aoAdicionar={(t) => mudarInstancias([...instancias, novaInstancia(t, `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`)].slice(0, MAX_INSTANCIAS))}
          aoFechar={() => setIndicadoresAberto(false)}
        />
      )}
      {objetosAberto && (
        <PainelObjetos desenhos={simboloExibido === simbolo ? desenhos : SEM_DESENHOS} selecionado={selecionado} aoSelecionar={setSelecionado} aoMudar={mudarDesenhos} aoFechar={() => setObjetosAberto(false)} />
      )}
      {candlesQ.carregando && !candlesQ.dados && (
        <div className="absolute inset-0 z-20 flex flex-col gap-3 bg-painel/80 p-6" role="status">
          <span className="sr-only">Carregando candles…</span>
          <div className="h-5 w-1/3 animate-pulse rounded bg-painel-2" />
          <div className="flex-1 animate-pulse rounded bg-painel-2" />
          <div className="h-16 animate-pulse rounded bg-painel-2" />
        </div>
      )}
      {candlesQ.carregando && candlesQ.dados && candlesQ.chaveDados !== chaveSerie && (
        <span role="status" className="absolute top-2 right-16 z-20 rounded bg-painel-2 px-2 py-0.5 text-[11px] text-apagado">
          Carregando {tempo}…
        </span>
      )}
      <Grafico
        ref={acoesGrafico}
        candles={candlesQ.dados ?? SEM_CANDLES}
        canal={canalGrafico}
        tempo={tempoGrafico}
        casas={casasAtivo}
        paineis={avancado}
        desenhos={simboloExibido === simbolo ? desenhos : SEM_DESENHOS}
        ferramenta={ferramenta}
        ima={ima}
        aoCriarDesenho={adicionarDesenho}
        aoMudarDesenhos={mudarDesenhos}
        aoTerminarDesenho={() => setFerramenta("cursor")}
        instancias={instancias}
        aoMudarInstancias={mudarInstancias}
        selecionado={selecionado}
        aoSelecionar={setSelecionado}
        buscarHistorico={buscarHistorico}
        rotulo={`Gráfico de candles de ${simbolo ?? ""} em ${tempo}`}
        marcacoes={simboloExibido === simbolo ? marcacoes : undefined}
        camadas={camadasGrafico}
        visibilidadeCamadas={hud.camadas}
        tema={hud.tema}
        tipo={hud.tipo}
        log={hud.log}
        porcentagem={hud.porcentagem}
      />
    </div>
  );

  const sinaisConteudo = (
    <>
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
                  <BotaoEntrei simbolo={simbolo} expiracao={s.expiracao} direcao={s.direcao === "COMPRA" ? "COMPRA" : "VENDA"} ate={s.janela_ate} agora={agora} />
                </div>
              ))}
            </div>
          )}
          <TabelaSinais sinais={sinais} />
        </>
      )}
    </>
  );

  const areaSecao =
    (area.length > 0 || admin) && simbolo ? (
      <section className="border-b border-borda px-4 py-3" aria-labelledby="t-area">
        <h2 id="t-area" className={`${tituloPainel} mb-2`}>
          Área de sinais
        </h2>
        {admin && (
          <label className="mb-2 flex items-center gap-1.5 text-[11px] text-apagado">
            <input type="checkbox" checked={verSombra} onChange={(e) => setVerSombra(e.target.checked)} />
            Ver modo sombra (só admin)
          </label>
        )}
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
    ) : null;

  const nota = (texto: string) => <p className="text-apagado">{texto}</p>;

  const painel = (
    <>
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
      {analise && (aberto || !ativo) ? (
        <CartaoCondicao analise={analise} />
      ) : (
        <PainelAnalise
          analise={analise}
          modo={usuario?.modo ?? "essencial"}
          aberto={aberto || !ativo}
          erro={analiseQ.erro && !analise ? analiseQ.erro.message : null}
          aoTentarDeNovo={analiseQ.recarregar}
        />
      )}
      {analise?.leitura && <LeituraIA leitura={analise.leitura} />}
      {simbolo && <SituacaoAgora simbolo={simbolo} aberto={aberto} />}
      <SinalValidadoBloco sinal={sinalValidado} />
      <Secao id="detalhes" titulo="Detalhes" nota="regiões · estrutura · volume · pullback" {...sec("detalhes")}>
        <DetalhesLeitura condicao={analise?.leitura?.condicao} />
      </Secao>
      <Secao id="sinais" titulo="Sinais por expiração" {...sec("sinais")}>
        {sinaisConteudo}
      </Secao>
      {areaSecao}
      <Secao id="analise" titulo="Análise completa" {...sec("analise")}>
        <section aria-labelledby="t-analise" className={`-mx-4 -mb-3 transition-opacity ${desatualizado ? "opacity-50" : ""}`}>
          <h2 id="t-analise" className="sr-only">
            Análise detalhada
          </h2>
          <PainelAnalise
            analise={analise}
            modo={usuario?.modo ?? "essencial"}
            aberto={aberto || !ativo}
            erro={analiseQ.erro && !analise ? analiseQ.erro.message : null}
            aoTentarDeNovo={analiseQ.recarregar}
          />
        </section>
      </Secao>
      <Secao id="favoritos" titulo="Favoritos" {...sec("favoritos")}>
        {ativosQ.carregando && ativos.length === 0 ? (
          <EsqueletoPainel />
        ) : (
          <Favoritos ativos={ativos} favoritos={favoritos} selecionado={simbolo} aoSelecionar={escolherSimbolo} aoAlternarFavorito={alternarFavorito} aoBuscar={() => setBuscaAberta(true)} />
        )}
      </Secao>
      <Secao id="ativo" titulo="Ativo" {...sec("ativo")}>
        <CartaoAtivo ativo={ativo} />
      </Secao>
      {simbolo && aberto && (
        <section className="px-4 py-3" aria-labelledby="t-entrei">
          <h2 id="t-entrei" className={`${tituloPainel} mb-2`}>
            Registrar minha operação
          </h2>
          <BotaoEntrei simbolo={simbolo} />
          <p className="mt-1.5 text-[11px] text-apagado">Um toque registra no seu diário o horário e o preço de agora; o resultado sai sozinho no vencimento.</p>
        </section>
      )}
    </>
  );

  const conteudoDoca: Record<AbaDoca, ReactNode> = {
    mente: admin ? <MenteDaIADoca /> : null,
    livro: simbolo ? <LivroDoca simbolo={simbolo} /> : nota("Escolha um ativo para ver o livro de ofertas."),
    negocios: simbolo ? <NegociosDoca simbolo={simbolo} /> : nota("Escolha um ativo para ver os negócios."),
    funding: simbolo ? <FundingDoca simbolo={simbolo} ativa={hud.docaAberta} /> : nota("Escolha um ativo para ver o funding."),
    liquidacoes: simbolo ? <LiquidacoesDoca simbolo={simbolo} ativa={hud.docaAberta} /> : nota("Escolha um ativo para ver as liquidações."),
    oi: simbolo ? <OpenInterestDoca simbolo={simbolo} ativa={hud.docaAberta} /> : nota("Escolha um ativo para ver o open interest."),
    longshort: simbolo ? <LongShortDoca simbolo={simbolo} ativa={hud.docaAberta} /> : nota("Escolha um ativo para ver o long/short."),
    diario: simbolo && aberto ? (
      <div className="space-y-2">
        <BotaoEntrei simbolo={simbolo} />
        <p className="text-apagado">O resultado sai sozinho no vencimento. Veja tudo em Diário, no menu superior.</p>
      </div>
    ) : (
      nota("Mercado fechado: sem registro de operação agora.")
    ),
    alertas: (
      <div className="space-y-2">
        {simbolo && <PainelAlertas simbolo={simbolo} />}
        <label className="flex items-center gap-2 text-suave">
          <input type="checkbox" checked={som} onChange={(e) => setSom(e.target.checked)} />
          Alerta sonoro quando surgir um sinal
        </label>
      </div>
    ),
  };

  return (
    <>
      {simbolosAoVivo.map((s) => (
        <span key={s}>
          <CanalPreco simbolo={s} />
          <CanalTicker simbolo={s} />
        </span>
      ))}
      <AppShell
        topo={
          <BarraSuperior
            simbolo={simbolo}
            aoBuscar={() => setBuscaAberta(true)}
            preco={
              simbolo ? (
                <>
                  <PrecoAoVivo simbolo={simbolo} className="text-lg font-semibold" />
                  <Variacao24h simbolo={simbolo} className="text-xs font-medium" />
                </>
              ) : null
            }
            estatisticas={simbolo && ativo?.aberto ? <Estatisticas24h simbolo={simbolo} base={simbolo.replace(/USDT$|BRL$|USD$/, "") || undefined} compacto /> : null}
            latenciaMs={latenciaMs}
            alertas={alertasAtivos}
            aoAbrirAlertas={() => mudarHud({ ...hud, doca: "alertas", docaAberta: true })}
            tema={hud.tema}
            aoMudarTema={mudarTema}
          />
        }
        avisos={aviso}
        desenho={
          <BarraDesenho
            ferramenta={ferramenta}
            aoMudarFerramenta={setFerramenta}
            ima={ima}
            aoMudarIma={(v) => salvar({ ima: v })}
            podeDesfazer={historicoAtual?.podeDesfazer ?? false}
            podeRefazer={historicoAtual?.podeRefazer ?? false}
            aoDesfazer={desfazer}
            aoRefazer={refazer}
            quantidade={desenhos.length}
            aoLimpar={() => mudarDesenhos([])}
            objetosAberto={objetosAberto}
            aoAlternarObjetos={() => setObjetosAberto((v) => !v)}
          />
        }
        barraGrafico={barra}
        grafico={grafico}
        periodos={<PresetsPeriodo aoEscolher={escolherPeriodo} relogio={relogio} />}
        doca={
          <DockInferior
            abas={abasDoca}
            sempreMontadas={["alertas"]}
            aba={abaDoca}
            aoMudarAba={(a) => mudarHud({ ...hud, doca: a })}
            aberta={hud.docaAberta}
            aoAlternar={() => mudarHud({ ...hud, docaAberta: !hud.docaAberta })}
            conteudo={conteudoDoca}
          />
        }
        painel={painel}
        painelVisivel={hud.painelDireito}
      />
      <BuscaAtivo aberta={buscaAberta} aoFechar={() => setBuscaAberta(false)} ativos={ativos} favoritos={favoritos} aoSelecionar={escolherSimbolo} aoAlternarFavorito={alternarFavorito} />
      <AjudaAtalhos aberta={ajudaAberta} aoFechar={() => setAjudaAberta(false)} />
    </>
  );
}
