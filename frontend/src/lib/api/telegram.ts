// Telegram (Fase 19): ligação da conta, preferências, contato (LGPD) e canal (admin).
import { requisicao } from "./cliente";
import type { Ms } from "./tipos";

export const TIPOS_AVISO = ["alertas", "sinais", "resultados", "relatorio", "conta"] as const;
export type TipoAviso = (typeof TIPOS_AVISO)[number];
export const ROTULOS_AVISO: Record<TipoAviso, string> = {
  alertas: "Meus alertas",
  sinais: "Sinais públicos aprovados",
  resultados: "Resultados dos sinais",
  relatorio: "Relatório semanal",
  conta: "Avisos da conta",
};

export interface EstadoTelegram {
  disponivel: boolean;
  aviso: string | null;
  vinculado: boolean;
  vinculado_em: Ms | null;
  pausado: boolean;
  tipos: Record<string, boolean>;
  silencio_inicio: number | null;
  silencio_fim: number | null;
}

export interface Contato {
  telefone: string | null;
  consentimento: boolean;
  consentimento_em: Ms | null;
  revogado_em: Ms | null;
}

export interface StatusTelegramAdmin {
  ativo: boolean;
  aviso: string | null;
  modo: string | null;
  bot: string | null;
  canal_configurado: boolean;
  admin_configurado: boolean;
}

export interface PostCanal {
  id: number;
  texto: string;
  agendado_para: Ms;
  status: "agendado" | "enviado" | "cancelado" | "falhou";
  criado_em: Ms;
  enviado_em: Ms | null;
}

export const telegram = {
  estado: (sinal?: AbortSignal) => requisicao<EstadoTelegram>("/api/telegram", { sinal }),
  ligar: () => requisicao<{ url: string; expira_em: Ms }>("/api/telegram/ligacao", { metodo: "POST" }),
  desvincular: () => requisicao<void>("/api/telegram", { metodo: "DELETE" }),
  preferencias: (corpo: {
    tipos?: Record<string, boolean>;
    pausado?: boolean;
    altera_silencio?: boolean;
    silencio_inicio?: number | null;
    silencio_fim?: number | null;
  }) => requisicao<EstadoTelegram>("/api/telegram/preferencias", { metodo: "PATCH", corpo }),
  contato: (sinal?: AbortSignal) => requisicao<Contato>("/api/eu/contato", { sinal }),
  salvarContato: (corpo: { telefone: string | null; consentimento: boolean }) =>
    requisicao<Contato>("/api/eu/contato", { metodo: "PUT", corpo }),
  admin: {
    status: (sinal?: AbortSignal) => requisicao<StatusTelegramAdmin>("/api/admin/telegram", { sinal }),
    previa: (texto: string) =>
      requisicao<{ html: string; caracteres: number }>("/api/admin/telegram/previa", { metodo: "POST", corpo: { texto } }),
    posts: (sinal?: AbortSignal) => requisicao<PostCanal[]>("/api/admin/telegram/posts", { sinal }),
    agendar: (texto: string, agendado_para: Ms | null) =>
      requisicao<PostCanal>("/api/admin/telegram/posts", { metodo: "POST", corpo: { texto, agendado_para } }),
    cancelar: (id: number) => requisicao<void>(`/api/admin/telegram/posts/${id}`, { metodo: "DELETE" }),
  },
};
