// Motor incremental de um indicador: mesma semântica de `IndicadoresIncrementais` (barra igual à última =
// recalcula só ela; barra nova = anexa; barra atrasada = recalcula dali até o fim).
import type { CandleNumerico } from "@/lib/indicadores";
import { DEF, type Calculador, type Entradas, type Saidas, type TipoIndicador } from "./catalogo";

export class MotorIndicador {
  private k: CandleNumerico[] = [];
  private out: Saidas = {};
  private calc: Calculador;

  constructor(
    readonly tipo: TipoIndicador,
    private entradas: Entradas,
  ) {
    this.calc = DEF[tipo].criar(entradas);
  }

  /** Troca as entradas e recalcula tudo. */
  configurar(entradas: Entradas): void {
    this.entradas = entradas;
    this.carregar([...this.k]);
  }

  carregar(candles: CandleNumerico[]): void {
    this.k = [];
    this.out = {};
    this.calc = DEF[this.tipo].criar(this.entradas);
    for (const c of candles) this.aplicar(c);
  }

  series(): Saidas {
    return this.out;
  }

  /** Índice, se a barra é nova e a primeira posição recalculada (`desde`). */
  aplicar(c: CandleNumerico): { indice: number; nova: boolean; desde: number } {
    const ultimo = this.k.at(-1);
    const nova = !ultimo || c.t > ultimo.t;
    if (!nova && c.t < ultimo!.t) {
      let j = this.k.length - 2;
      while (j >= 0 && this.k[j]!.t > c.t) j--;
      if (j < 0 || this.k[j]!.t !== c.t) return { indice: this.k.length - 1, nova: false, desde: this.k.length };
      this.k[j] = c;
      for (let x = j; x < this.k.length; x++) this.calc.passo(this.k, x, this.out);
      return { indice: j, nova: false, desde: j };
    }
    const i = nova ? this.k.length : this.k.length - 1;
    this.k[i] = c;
    this.calc.passo(this.k, i, this.out);
    return { indice: i, nova, desde: i };
  }

  /** Pontos das barras futuras (vazio na maioria dos indicadores). */
  projecao(): Saidas {
    return this.calc.projecao?.() ?? {};
  }

  /** Valor de cada saída na barra `i` (null quando ainda não existe). */
  ponto(i: number): Record<string, number | null> {
    const r: Record<string, number | null> = {};
    for (const [chave, serie] of Object.entries(this.out)) r[chave] = serie[i] ?? null;
    return r;
  }
}
