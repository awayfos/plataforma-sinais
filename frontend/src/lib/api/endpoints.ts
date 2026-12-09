import { requisicao } from "./cliente";
import type { CamadasAnalise } from "@/lib/hud/camadas";
import type {
  AgregadoDiario,
  AlertaAdmin,
  Corretora,
  DirecaoOperacao,
  EdicaoOperacao,
  EstadoRisco,
  Expiracao,
  LinhaResumoSombra,
  MapeamentoColunas,
  NovaOperacao,
  Operacao,
  PreferenciasDiario,
  PreviaImportacao,
  PrintDiario,
  RelatorioSemanal,
  ResumoDiario,
  SinalAoVivo,
  Analise,
  AlertaUsuario,
  EstatisticasIA,
  OperacaoIA,
  PensamentoIA,
  PesosIA,
  SituacoesAgora,
  DerivativosFuturos,
  Ativo,
  Candle,
  Desenho,
  EdicaoUsuario,
  EventoAcesso,
  EventoAuditoria,
  EventoQualidade,
  Id,
  LayoutUsuario,
  Modo,
  NovaAssinatura,
  NovoUsuario,
  PayoutExnova,
  Plano,
  Sinal,
  SinalHistorico,
  TempoGrafico,
  Ticker24h,
  Usuario,
  UsuarioAdmin,
} from "./tipos";

type Parametro = string | number | null | undefined;

export function consulta(params: Record<string, Parametro>): string {
  const s = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== "") s.set(k, String(v));
  }
  const texto = s.toString();
  return texto ? `?${texto}` : "";
}

export const api = {
  login: (dados: { email: string; senha: string; totp?: string }) =>
    requisicao<{ usuario: Usuario }>("/api/auth/login", { metodo: "POST", corpo: dados, semRedirecionar: true }),
  logout: () => requisicao<void>("/api/auth/logout", { metodo: "POST", semRedirecionar: true }),
  eu: (opcoes: { semRedirecionar?: boolean; sinal?: AbortSignal } = {}) => requisicao<Usuario>("/api/eu", opcoes),
  trocarSenha: (dados: { senha_atual: string; senha_nova: string }) =>
    requisicao<void>("/api/eu/senha", { metodo: "POST", corpo: dados }),
  salvarPreferencias: (dados: { modo?: Modo; layout?: LayoutUsuario }) =>
    requisicao<Usuario>("/api/eu/preferencias", { metodo: "PATCH", corpo: dados }),

  ativos: (sinal?: AbortSignal) => requisicao<Ativo[]>("/api/ativos", { sinal }),
  ticker24h: (simbolo: string, sinal?: AbortSignal) =>
    requisicao<Ticker24h>(`/api/ticker24h${consulta({ simbolo })}`, { sinal }),
  candles: (p: { simbolo: string; tg: TempoGrafico; ate?: number; limite?: number }, sinal?: AbortSignal) =>
    requisicao<Candle[]>(`/api/candles${consulta(p)}`, { sinal }),
  analise: (simbolo: string, sinal?: AbortSignal) =>
    requisicao<Analise>(`/api/analise${consulta({ simbolo })}`, { sinal }),
  /** Camadas do gráfico calculadas no tempo gráfico `tg` (causal, só períodos encerrados). */
  camadas: (simbolo: string, tg: TempoGrafico, sinal?: AbortSignal) =>
    requisicao<CamadasAnalise>(`/api/camadas${consulta({ simbolo, tg })}`, { sinal }),
  situacoes: (simbolo: string, sinal?: AbortSignal) =>
    requisicao<SituacoesAgora>(`/api/situacoes${consulta({ simbolo })}`, { sinal }),
  /** Funding, liquidações, open interest e long/short da Binance Futures (modo avançado). */
  derivativos: (simbolo: string, sinal?: AbortSignal) =>
    requisicao<DerivativosFuturos>(`/api/derivativos${consulta({ simbolo })}`, { sinal }),
  alertas: {
    listar: (sinal?: AbortSignal) => requisicao<AlertaUsuario[]>("/api/alertas", { sinal }),
    criar: (dados: { simbolo: string; tipo: AlertaUsuario["tipo"]; parametros: Record<string, unknown> }) =>
      requisicao<AlertaUsuario>("/api/alertas", { metodo: "POST", corpo: dados }),
    disparado: (id: string) => requisicao<AlertaUsuario>(`/api/alertas/${id}/disparado`, { metodo: "POST" }),
    remover: (id: string) => requisicao<void>(`/api/alertas/${id}`, { metodo: "DELETE" }),
  },
  sinais: (simbolo: string, sinal?: AbortSignal) => requisicao<Sinal[]>(`/api/sinais${consulta({ simbolo })}`, { sinal }),
  historico: (p: { simbolo?: string; inicio?: number; fim?: number }, sinal?: AbortSignal) =>
    requisicao<SinalHistorico[]>(`/api/sinais/historico${consulta(p)}`, { sinal }),

  areaSinais: (p: { simbolo?: string; limite?: number }, sinal?: AbortSignal) =>
    requisicao<SinalAoVivo[]>(`/api/sinais/area${consulta(p)}`, { sinal }),

  diario: {
    operacoes: (p: { inicio?: number; fim?: number } = {}, sinal?: AbortSignal) =>
      requisicao<Operacao[]>(`/api/diario/operacoes${consulta(p)}`, { sinal }),
    entrei: (dados: { simbolo: string; direcao: DirecaoOperacao; expiracao: Expiracao; sinal_id?: string | null }) =>
      requisicao<Operacao>("/api/diario/entrei", { metodo: "POST", corpo: dados }),
    criar: (dados: NovaOperacao) => requisicao<Operacao>("/api/diario/operacoes", { metodo: "POST", corpo: dados }),
    editar: (id: number, dados: EdicaoOperacao) =>
      requisicao<Operacao>(`/api/diario/operacoes/${id}`, { metodo: "PATCH", corpo: dados }),
    apagar: (id: number) => requisicao<void>(`/api/diario/operacoes/${id}`, { metodo: "DELETE" }),
    apagarTudo: () => requisicao<{ apagadas: number }>("/api/diario", { metodo: "DELETE" }),
    estatisticas: (p: { inicio?: number; fim?: number } = {}, sinal?: AbortSignal) =>
      requisicao<ResumoDiario>(`/api/diario/estatisticas${consulta(p)}`, { sinal }),
    relatorioSemanal: (sinal?: AbortSignal) => requisicao<RelatorioSemanal>("/api/diario/relatorio-semanal", { sinal }),
    risco: (sinal?: AbortSignal) => requisicao<EstadoRisco>("/api/diario/risco", { sinal }),
    preferencias: (sinal?: AbortSignal) => requisicao<PreferenciasDiario>("/api/diario/preferencias", { sinal }),
    salvarPreferencias: (p: Omit<PreferenciasDiario, "consentimento_em" | "mapeamentos">) =>
      requisicao<PreferenciasDiario>("/api/diario/preferencias", { metodo: "PUT", corpo: p }),
    previa: (dados: { corretora: Corretora; texto: string; mapeamento: MapeamentoColunas }) =>
      requisicao<PreviaImportacao>("/api/diario/importar/previa", { metodo: "POST", corpo: dados }),
    importar: (dados: { corretora: Corretora; texto: string; mapeamento: MapeamentoColunas; print_id?: number | null; confirmar?: number[] }) =>
      requisicao<{ importadas: number; ignoradas: number }>("/api/diario/importar", { metodo: "POST", corpo: dados }),
    enviarPrint: (arquivo: Blob, tipo: string) =>
      requisicao<PrintDiario>("/api/diario/prints", { metodo: "POST", binario: { dados: arquivo, tipo } }),
    prints: (sinal?: AbortSignal) => requisicao<PrintDiario[]>("/api/diario/prints", { sinal }),
    apagarPrint: (id: number) => requisicao<void>(`/api/diario/prints/${id}`, { metodo: "DELETE" }),
    urlPrint: (id: number) => `/api/diario/prints/${id}`,
    urlCsv: "/api/diario/exportar.csv",
  },

  admin: {
    ia: {
      feed: (p: { simbolo?: string; limite?: number } = {}, sinal?: AbortSignal) =>
        requisicao<PensamentoIA[]>(`/api/admin/ia/feed${consulta(p)}`, { sinal }),
      operacoes: (p: { limite?: number } = {}, sinal?: AbortSignal) =>
        requisicao<OperacaoIA[]>(`/api/admin/ia/operacoes${consulta(p)}`, { sinal }),
      estatisticas: (sinal?: AbortSignal) => requisicao<EstatisticasIA>("/api/admin/ia/estatisticas", { sinal }),
      pesos: (p: { limite?: number } = {}, sinal?: AbortSignal) =>
        requisicao<PesosIA[]>(`/api/admin/ia/pesos${consulta(p)}`, { sinal }),
    },
    sombraSinais: (p: { simbolo?: string; modo?: "sombra" | "publico"; limite?: number }, sinal?: AbortSignal) =>
      requisicao<SinalAoVivo[]>(`/api/admin/sombra/sinais${consulta(p)}`, { sinal }),
    sombraResumo: (sinal?: AbortSignal) => requisicao<LinhaResumoSombra[]>("/api/admin/sombra/resumo", { sinal }),
    alertas: (sinal?: AbortSignal) => requisicao<AlertaAdmin[]>("/api/admin/alertas", { sinal }),
    rearmar: (dados: { estrategia: string; simbolo: string; expiracao: Expiracao }) =>
      requisicao<void>("/api/admin/sombra/rearmar", { metodo: "POST", corpo: dados }),
    agregadoDiario: (sinal?: AbortSignal) => requisicao<AgregadoDiario>("/api/admin/diario/agregado", { sinal }),
    payoutCorretora: (corretora: Corretora, sinal?: AbortSignal) =>
      requisicao<PayoutExnova[]>(`/api/admin/corretoras/${corretora}/payout`, { sinal }),
    salvarPayoutCorretora: (corretora: Corretora, lista: PayoutExnova[]) =>
      requisicao<PayoutExnova[]>(`/api/admin/corretoras/${corretora}/payout`, { metodo: "PUT", corpo: lista }),
    usuarios: (p: { busca?: string; status?: string }, sinal?: AbortSignal) =>
      requisicao<UsuarioAdmin[]>(`/api/admin/usuarios${consulta(p)}`, { sinal }),
    criarUsuario: (dados: NovoUsuario) =>
      requisicao<UsuarioAdmin>("/api/admin/usuarios", { metodo: "POST", corpo: dados }),
    editarUsuario: (id: Id, dados: EdicaoUsuario) =>
      requisicao<UsuarioAdmin>(`/api/admin/usuarios/${encodeURIComponent(String(id))}`, { metodo: "PATCH", corpo: dados }),
    planos: (sinal?: AbortSignal) => requisicao<Plano[]>("/api/admin/planos", { sinal }),
    criarPlano: (dados: Omit<Plano, "id">) => requisicao<Plano>("/api/admin/planos", { metodo: "POST", corpo: dados }),
    editarPlano: (dados: Plano) => requisicao<Plano>("/api/admin/planos", { metodo: "PATCH", corpo: dados }),
    salvarAssinatura: (dados: NovaAssinatura) =>
      requisicao<unknown>("/api/admin/assinaturas", { metodo: "POST", corpo: dados }),
    /** Antecipa o fim da assinatura para agora (o cliente perde o acesso na hora). */
    encerrarAssinatura: (id: Id) =>
      requisicao<unknown>(`/api/admin/assinaturas/${encodeURIComponent(String(id))}/encerrar`, { metodo: "POST" }),
    acessos: (p: { usuario_id?: Id }, sinal?: AbortSignal) =>
      requisicao<EventoAcesso[]>(`/api/admin/acessos${consulta({ usuario_id: p.usuario_id })}`, { sinal }),
    auditoria: (sinal?: AbortSignal) => requisicao<EventoAuditoria[]>("/api/admin/auditoria", { sinal }),
    payout: (sinal?: AbortSignal) => requisicao<PayoutExnova[]>("/api/admin/corretoras/exnova/payout", { sinal }),
    salvarPayout: (lista: PayoutExnova[]) =>
      requisicao<PayoutExnova[]>("/api/admin/corretoras/exnova/payout", { metodo: "PUT", corpo: lista }),
    qualidade: (sinal?: AbortSignal) => requisicao<EventoQualidade[]>("/api/admin/qualidade", { sinal }),
  },
};

export type { Desenho };
