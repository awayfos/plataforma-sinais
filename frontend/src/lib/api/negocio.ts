// Rotas do negócio (Fase 13): site público, cadastro, pagamentos Pix e admin de negócio.
import { requisicao } from "./cliente";
import type { Id, Ms, RecursosPlano } from "./tipos";

export interface PlanoPublico {
  id: number;
  nome: string;
  duracao_dias: number;
  preco_centavos: number;
  recursos: RecursosPlano;
}

export interface ConfigPublica {
  cadastro: boolean;
  pagamentos: boolean;
  pagamentos_teste: boolean;
}

export type StatusPagamento =
  | "pendente"
  | "aprovado"
  | "recusado"
  | "cancelado"
  | "expirado"
  | "estornado"
  | "contestado"
  | "em_disputa";

export interface Pagamento {
  id: number;
  plano_id: number;
  plano: string | null;
  valor_centavos: number;
  status: StatusPagamento;
  criado_em: Ms;
  expira_em: Ms | null;
  aprovado_em: Ms | null;
  qr_code: string | null;
  qr_code_base64: string | null;
  ticket_url: string | null;
}

export interface PagamentoAdmin extends Pagamento {
  usuario_id: number;
  email: string | null;
  provedor_id: string | null;
}

export interface MetricasNegocio {
  dias: number;
  assinantes_ativos: number;
  mrr_centavos: number;
  novos_clientes: number;
  novos_cadastros: number;
  ativos_inicio: number;
  cancelados: number;
  churn: number | null;
  receita_centavos: number;
  conversao: number | null;
  pagamentos_por_status: Record<string, { n: number; valor_centavos: number }>;
  avisos: string[];
  ultimos_pagamentos: PagamentoAdmin[];
}

export interface ComponenteSaude {
  ok: boolean;
  erro?: string;
  alerta?: string;
  [chave: string]: unknown;
}

export interface SaudeAdmin {
  status: "ok" | "alerta" | "falha";
  versao: string;
  t: Ms;
  componentes: Record<string, ComponenteSaude>;
}

export interface EstatisticaPublica {
  simbolo: string;
  expiracao: string;
  n: number;
  taxa: number | null;
  inicio: Ms | null;
  fim: Ms | null;
}

export const ROTULO_STATUS_PAGAMENTO: Record<StatusPagamento, string> = {
  pendente: "Aguardando pagamento",
  aprovado: "Aprovado",
  recusado: "Recusado",
  cancelado: "Cancelado",
  expirado: "Expirado",
  estornado: "Estornado",
  contestado: "Contestado",
  em_disputa: "Em disputa",
};

const publico = { semRedirecionar: true } as const;

export const negocio = {
  planos: (sinal?: AbortSignal) => requisicao<PlanoPublico[]>("/api/publico/planos", { ...publico, sinal }),
  config: (sinal?: AbortSignal) => requisicao<ConfigPublica>("/api/publico/config", { ...publico, sinal }),
  estatisticas: (sinal?: AbortSignal) =>
    requisicao<EstatisticaPublica[]>("/api/publico/estatisticas", { ...publico, sinal }),

  cadastrar: (dados: { email: string; nome: string; senha: string; aceite_termos: boolean }) =>
    requisicao<{ mensagem: string }>("/api/cadastro", { metodo: "POST", corpo: dados, ...publico }),
  verificarEmail: (token: string) =>
    requisicao<void>("/api/cadastro/verificar", { metodo: "POST", corpo: { token }, ...publico }),
  situacao: (sinal?: AbortSignal) =>
    requisicao<{ email_verificado: boolean }>("/api/cadastro/situacao", { ...publico, sinal }),
  reenviarVerificacao: () => requisicao<void>("/api/cadastro/reenviar", { metodo: "POST", ...publico }),
  esqueciSenha: (email: string) =>
    requisicao<{ mensagem: string }>("/api/cadastro/senha/esqueci", { metodo: "POST", corpo: { email }, ...publico }),
  redefinirSenha: (token: string, senha: string) =>
    requisicao<void>("/api/cadastro/senha/redefinir", { metodo: "POST", corpo: { token, senha }, ...publico }),

  criarPix: (plano_id: number) =>
    requisicao<Pagamento>("/api/pagamentos/pix", { metodo: "POST", corpo: { plano_id }, ...publico }),
  pagamento: (id: Id, sinal?: AbortSignal) =>
    requisicao<Pagamento>(`/api/pagamentos/${encodeURIComponent(String(id))}`, { ...publico, sinal }),
  pagamentos: (sinal?: AbortSignal) => requisicao<Pagamento[]>("/api/pagamentos", { ...publico, sinal }),

  admin: {
    metricas: (dias: number, sinal?: AbortSignal) =>
      requisicao<MetricasNegocio>(`/api/admin/negocio?dias=${dias}`, { sinal }),
    saude: (sinal?: AbortSignal) => requisicao<SaudeAdmin>("/api/admin/saude", { sinal }),
    exportar: (usuarioId: Id) =>
      requisicao<Record<string, unknown>>(`/api/admin/lgpd/usuarios/${encodeURIComponent(String(usuarioId))}/exportar`),
    anonimizar: (usuarioId: Id, confirmacao: string) =>
      requisicao<void>(`/api/admin/lgpd/usuarios/${encodeURIComponent(String(usuarioId))}/anonimizar`, {
        metodo: "POST",
        corpo: { confirmacao },
      }),
  },
};

/** Lê o token do fragmento do link (#token=…): ele nunca vai ao servidor nem aos logs. */
export function tokenDoFragmento(hash: string): string | null {
  const params = new URLSearchParams(hash.replace(/^#/, ""));
  const token = params.get("token");
  return token && /^[A-Za-z0-9_-]{10,256}$/.test(token) ? token : null;
}

/** Preço mensal equivalente (para comparar planos de durações diferentes). */
export function precoMensalCentavos(p: Pick<PlanoPublico, "preco_centavos" | "duracao_dias">): number {
  return Math.round((p.preco_centavos * 30) / p.duracao_dias);
}

export function descreverDuracao(dias: number): string {
  if (dias === 30 || dias === 31) return "mensal";
  if (dias === 90) return "trimestral";
  if (dias === 180) return "semestral";
  if (dias === 365 || dias === 360) return "anual";
  return `${dias} dias`;
}
