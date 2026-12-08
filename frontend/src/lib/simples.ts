// Regras do Modo Simples (funções puras). Aqui só entram sinais públicos de /api/sinais (e do canal
// `sinais:SIMB`): nada de Leitura da IA, situações ou direção solta. Sem sinal válido, o cartão é ESPERAR.
import type { Expiracao, Sinal, SinalAoVivo } from "./api/tipos";
import { MARGEM_JANELA_MS } from "./relogio";
import { ROTULO_EXPIRACAO } from "./sinais";

export const MOTIVO_ESPERAR_PADRAO = "Sem vantagem comprovada agora.";
export const MOTIVO_JANELA_ENCERRADA = "A janela deste sinal acabou. Espere o próximo.";

/** Ativos mostrados no seletor do Modo Simples. */
export const ATIVOS_SIMPLES = ["BTCUSDT", "ETHUSDT"] as const;

export const nomeCurtoAtivo = (simbolo: string): string => simbolo.replace(/USDT$/, "");

export type AcaoSimples = "COMPRAR" | "VENDER" | "ESPERAR";

export interface CartaoSimples {
  expiracao: Expiracao;
  rotulo: string;
  acao: AcaoSimples;
  /** Só em ESPERAR. */
  motivo?: string;
  /** Só em COMPRAR/VENDER. */
  faixa?: { de: number; ate: number } | null;
  /** Fim da janela de entrada, já com a margem de segurança (relógio do servidor). */
  entreAte?: number;
  /** Vencimento informado pelo servidor; null se o servidor não informou. */
  vencimento?: number | null;
}

/** Motivo em português claro: o do backend, exceto as mensagens internas de "sem modelo/motor". */
export function motivoEsperar(motivo: string | null | undefined): string {
  const m = (motivo ?? "").trim();
  if (!m || /\b(modelo|motor)\b/i.test(m)) return MOTIVO_ESPERAR_PADRAO;
  return m;
}

export function faixaDePreco(referencia: string | number | null | undefined, tolerancia: number | null | undefined): { de: number; ate: number } | null {
  const ref = Number(referencia);
  if (referencia == null || !Number.isFinite(ref)) return null;
  const tol = tolerancia != null && Number.isFinite(tolerancia) ? Math.abs(tolerancia) : 0;
  return { de: ref - tol, ate: ref + tol };
}

/** Cartão de uma expiração. `agora` = relógio estimado do servidor (ms). */
export function cartaoSimples(s: Sinal, agora: number): CartaoSimples {
  const base = { expiracao: s.expiracao, rotulo: ROTULO_EXPIRACAO[s.expiracao] };
  if (s.direcao === "AGUARDAR") return { ...base, acao: "ESPERAR", motivo: motivoEsperar(s.motivo) };
  if (s.janela_ate === null) return { ...base, acao: "ESPERAR", motivo: MOTIVO_ESPERAR_PADRAO };
  const entreAte = s.janela_ate - MARGEM_JANELA_MS;
  if (agora > entreAte) return { ...base, acao: "ESPERAR", motivo: MOTIVO_JANELA_ENCERRADA };
  return {
    ...base,
    acao: s.direcao === "COMPRA" ? "COMPRAR" : "VENDER",
    faixa: faixaDePreco(s.preco_referencia, s.tolerancia_preco),
    entreAte,
    vencimento: s.vencimento_t ?? null,
  };
}

/** Chave estável de um sinal acionável (para avisar uma vez só). */
export const chaveSinal = (simbolo: string, s: Sinal): string => `${simbolo}:${s.expiracao}:${s.direcao}:${s.janela_ate}`;

/** COMPRA/VENDA ainda dentro da janela que não estão em `vistos`; marca-os como vistos. */
export function novosSinais(simbolo: string, sinais: Sinal[], agora: number, vistos: Set<string>): Sinal[] {
  const novos: Sinal[] = [];
  for (const s of sinais) {
    if (cartaoSimples(s, agora).acao === "ESPERAR") continue;
    const k = chaveSinal(simbolo, s);
    if (vistos.has(k)) continue;
    vistos.add(k);
    novos.push(s);
  }
  return novos;
}

export function mensagemAviso(simbolo: string, c: CartaoSimples, hora: (ms: number) => string): string {
  return `${c.acao} ${nomeCurtoAtivo(simbolo)} · ${c.rotulo}: entre até ${hora(c.entreAte!)}`;
}

/** Últimos sinais públicos já liquidados com WIN/LOSS, do mais recente ao mais antigo. */
export function ultimosLiquidados(area: SinalAoVivo[], limite = 8): SinalAoVivo[] {
  return area
    .filter((x) => x.modo === "publico" && (x.resultado === "WIN" || x.resultado === "LOSS"))
    .sort((a, b) => b.decisao_t - a.decisao_t)
    .slice(0, limite);
}
