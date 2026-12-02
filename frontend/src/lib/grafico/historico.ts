// Histórico infinito: junta páginas mais antigas (REST com `ate`) às barras já carregadas.
import type { Candle } from "@/lib/api/tipos";

/**
 * Prefixa `antigas` (página anterior) em `atuais`: só entram barras com t menor que a primeira atual,
 * em ordem e sem repetição. Devolve a nova lista e quantas barras entraram.
 */
export function prefixar<T extends Candle>(atuais: T[], antigas: T[]): { lista: T[]; inseridas: number } {
  const primeira = atuais[0]?.t ?? Infinity;
  const novas: T[] = [];
  let ultimo = -Infinity;
  for (const k of [...antigas].sort((a, b) => a.t - b.t)) {
    if (k.t >= primeira || k.t === ultimo) continue;
    novas.push(k);
    ultimo = k.t;
  }
  return { lista: novas.length ? [...novas, ...atuais] : atuais, inseridas: novas.length };
}

/** Uma página por vez; para quando o servidor devolve vazio (não há mais histórico). */
export class CarregadorHistorico {
  carregando = false;
  acabou = false;
  /** Muda a cada `reiniciar`: quem iniciou uma busca compara para saber se ela foi descartada. */
  geracao = 0;
  private aborto: AbortController | null = null;

  constructor(private readonly buscar: (ate: number, sinal: AbortSignal) => Promise<Candle[]>) {}

  /** Esquece o estado (troca de ativo/tempo gráfico): respostas antigas são descartadas. */
  reiniciar(): void {
    this.geracao += 1;
    this.aborto?.abort();
    this.aborto = null;
    this.carregando = false;
    this.acabou = false;
  }

  /** Busca a página anterior a `primeiraT`. null = nada a fazer (ocupado, acabou ou descartado). */
  async anterior(primeiraT: number | undefined): Promise<Candle[] | null> {
    if (this.carregando || this.acabou || primeiraT === undefined) return null;
    const geracao = this.geracao;
    this.carregando = true;
    const aborto = new AbortController();
    this.aborto = aborto;
    try {
      const pagina = await this.buscar(primeiraT, aborto.signal);
      if (geracao !== this.geracao) return null;
      if (pagina.length === 0) this.acabou = true;
      return pagina;
    } finally {
      if (geracao === this.geracao) {
        this.carregando = false;
        this.aborto = null;
      }
    }
  }
}
