import type { LivroAoVivo, NegocioAoVivo } from "@/lib/api/tipos";

export interface NivelLivro {
  preco: string;
  qtd: string;
  /** Quantidade acumulada do topo até este nível. */
  acumulada: number;
  /** 0..1: acumulada / maior acumulada entre os dois lados (barra de profundidade). */
  fracao: number;
}

export interface LivroCalculado {
  bids: NivelLivro[];
  asks: NivelLivro[];
  spread: number | null;
  spreadPct: number | null;
}

function acumular(lado: [string, string][], maximo: number): NivelLivro[] {
  let soma = 0;
  return lado.map(([preco, qtd]) => {
    soma += Number(qtd);
    return { preco, qtd, acumulada: soma, fracao: maximo > 0 ? soma / maximo : 0 };
  });
}

/** Barras de profundidade (acumuladas, na mesma escala nos dois lados) e spread (venda − compra). */
export function calcularLivro(livro: LivroAoVivo): LivroCalculado {
  const total = (l: [string, string][]) => l.reduce((s, [, q]) => s + Number(q), 0);
  const maximo = Math.max(total(livro.bids), total(livro.asks));
  const melhorCompra = livro.bids[0] ? Number(livro.bids[0][0]) : null;
  const melhorVenda = livro.asks[0] ? Number(livro.asks[0][0]) : null;
  const spread = melhorCompra !== null && melhorVenda !== null ? melhorVenda - melhorCompra : null;
  return {
    bids: acumular(livro.bids, maximo),
    asks: acumular(livro.asks, maximo),
    spread,
    spreadPct: spread !== null && melhorVenda ? (spread / melhorVenda) * 100 : null,
  };
}

export const MAX_NEGOCIOS_TELA = 50;

/** Mais recente primeiro, sem repetidos (por id), no máximo `MAX_NEGOCIOS_TELA`. */
export function juntarNegocios(atuais: NegocioAoVivo[], novos: NegocioAoVivo[]): NegocioAoVivo[] {
  const vistos = new Set(atuais.map((n) => n.id));
  const extra = novos.filter((n) => !vistos.has(n.id)).sort((a, b) => b.id - a.id);
  return [...extra, ...atuais].slice(0, MAX_NEGOCIOS_TELA);
}
