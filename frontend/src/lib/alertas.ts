import type { AlertaUsuario, Analise, SituacoesAgora } from "@/lib/api/tipos";
import { formatarPreco } from "@/lib/formato";

export interface EstadoMercado {
  preco: number | null;
  precoAnterior: number | null;
  analise: Analise | null;
  situacoes: SituacoesAgora | null;
}

/** A partir de quantos toques uma região é "forte" (o mesmo corte do painel de análise). */
export const TOQUES_REGIAO_FORTE = 3;

const EVENTO: Record<string, string> = {
  BOS_ALTA: "BOS de alta",
  BOS_BAIXA: "BOS de baixa",
  CHOCH_ALTA: "CHoCH de alta",
  CHOCH_BAIXA: "CHoCH de baixa",
};

/**
 * Avalia UM alerta contra o mercado ao vivo. Devolve a mensagem se disparou, senão null.
 * `vistas` guarda o que já avisou (chave por alerta + fato) para não repetir a cada tick.
 * Todos os textos são descritivos: nenhum alerta é um sinal de compra ou venda.
 */
export function avaliarAlerta(a: AlertaUsuario, e: EstadoMercado, vistas: Set<string>): string | null {
  if (!a.ativo) return null;
  const p = a.parametros;
  if (a.tipo === "preco") {
    const nivel = Number(p.nivel);
    if (e.preco === null || e.precoAnterior === null || !Number.isFinite(nivel)) return null;
    const cruzou =
      p.sentido === "acima" ? e.precoAnterior < nivel && e.preco >= nivel : e.precoAnterior > nivel && e.preco <= nivel;
    return cruzou ? `${a.simbolo} cruzou ${p.sentido === "acima" ? "acima" : "abaixo"} de ${formatarPreco(nivel)}` : null;
  }
  if (a.tipo === "situacao") {
    const variacao = typeof p.variacao === "string" ? p.variacao : null;
    for (const it of e.situacoes?.itens ?? []) {
      if (variacao && it.variacao !== variacao) continue;
      const chave = `${a.id}:${it.variacao}:${it.decisao_t}`;
      if (vistas.has(chave)) continue;
      vistas.add(chave);
      return `${a.simbolo}: situação detectada, ${it.nome} (aponta para ${it.aponta_para}; descritivo, não é sinal)`;
    }
    return null;
  }
  if (a.tipo === "regiao") {
    const margem = typeof p.margem_atr === "number" ? p.margem_atr : 0.5;
    const regioes = e.analise?.regioes;
    for (const [nome, r] of [
      ["resistência", regioes?.resistencia],
      ["suporte", regioes?.suporte],
    ] as const) {
      if (!r || r.toques < TOQUES_REGIAO_FORTE || r.distancia_atr > margem) continue;
      const chave = `${a.id}:${nome}:${r.preco}`;
      if (vistas.has(chave)) continue;
      vistas.add(chave);
      return `${a.simbolo} chegando na ${nome} ${formatarPreco(r.preco)} (${r.toques} toques)`;
    }
    return null;
  }
  // rompimento: BOS/CHoCH novo no último candle fechado
  const estrutura = e.analise?.estrutura;
  if (!e.analise || !estrutura?.ultimo_evento || estrutura.evento_ha_min !== 0) return null;
  const chave = `${a.id}:${e.analise.t}`;
  if (vistas.has(chave)) return null;
  vistas.add(chave);
  return `${a.simbolo}: rompimento de estrutura, ${EVENTO[estrutura.ultimo_evento]}`;
}
