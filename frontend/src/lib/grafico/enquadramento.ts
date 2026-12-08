// Enquadramento do eixo de tempo (faixa lógica = índices de barra), como na Binance/TradingView:
// cada tempo gráfico abre com espaçamento fixo e a última barra perto da borda direita; o zoom segura a
// borda direita; histórico curto preenche a largura em vez de deixar vazio à esquerda.

export interface Faixa {
  from: number;
  to: number;
}

/** Pixels por barra na abertura (a Binance usa ~8). */
export const ESPACO_BARRA = 8;
/** Barras vazias à direita da última. */
export const MARGEM_DIREITA = 6;
/** Menos barras que isso não cabe no zoom máximo. */
export const MIN_BARRAS = 12;
/** Começa a pedir histórico mais antigo quando a borda esquerda passa deste índice. */
export const LIMIAR_HISTORICO = 60;

/** Faixa inicial para `n` barras numa área de `largura` px. Sem barras: null. */
export function faixaInicial(n: number, largura: number, espaco = ESPACO_BARRA, margem = MARGEM_DIREITA): Faixa | null {
  if (n <= 0) return null;
  const visiveis = Math.max(MIN_BARRAS, Math.floor(Math.max(0, largura) / espaco));
  const to = n - 1 + margem;
  // Histórico curto: começa na primeira barra (espaçamento maior) em vez de deixar a esquerda vazia.
  const from = Math.max(-0.5, to - visiveis);
  return { from, to };
}

/**
 * Zoom pelos botões (fator < 1 aproxima, > 1 afasta), segurando a borda direita. O afastamento para na
 * primeira barra carregada: dali em diante, quem traz mais barras é o histórico infinito.
 */
export function zoomFaixa(f: Faixa, fator: number): Faixa {
  const largura = f.to - f.from;
  const maxLargura = Math.max(MIN_BARRAS, f.to + 0.5);
  const nova = Math.min(maxLargura, Math.max(MIN_BARRAS, largura * fator));
  return { from: f.to - nova, to: f.to };
}

/** A última barra saiu da tela (o usuário rolou para o passado): mostra "ir para o tempo real". */
export function foraDoTempoReal(f: Faixa | null, n: number): boolean {
  return f !== null && n > 0 && f.to < n - 1;
}

/** Mesma largura, com a última barra de volta à direita. */
export function faixaTempoReal(f: Faixa, n: number, margem = MARGEM_DIREITA): Faixa {
  const largura = f.to - f.from;
  const to = n - 1 + margem;
  return { from: to - largura, to };
}

/** Pedir mais histórico (borda esquerda perto do começo)? */
export function precisaHistorico(f: Faixa | null, limiar = LIMIAR_HISTORICO): boolean {
  return f !== null && f.from < limiar;
}

/** Depois de inserir `inseridas` barras no começo, a mesma janela fica `inseridas` índices à frente. */
export function deslocarFaixa(f: Faixa, inseridas: number): Faixa {
  return { from: f.from + inseridas, to: f.to + inseridas };
}
