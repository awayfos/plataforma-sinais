// Execução de um preset de período (1D … Tudo): espera a série do tempo certo, pagina o histórico e enquadra.
// Cancelável: depois de cada espera, `cancelado()` diz se outra ação (novo preset, troca de tempo ou de ativo,
// desmontagem) tomou o lugar; nesse caso nada é aplicado e o resultado vem marcado como cancelado.
import { faixaDoPeriodo, precisaMaisHistorico, type Periodo } from "@/lib/hud/periodos";

export interface DepsPeriodo {
  esperar(ms: number): Promise<void>;
  /** A série exibida já é a do tempo gráfico (e ativo) pedidos. */
  serieAlvoPronta(): boolean;
  cancelado(): boolean;
  /** Aberturas (ms) das barras carregadas, em ordem. */
  tempos(): number[];
  /** true = entraram barras; false = acabou o histórico; null = ocupado ou descartado. */
  carregarAnterior(): Promise<boolean | null>;
  /** Enquadra: `null` = ajustar ao conteúdo (Tudo). */
  aplicar(faixa: { from: number; to: number; curto: boolean } | null): void;
}

export async function executarPeriodo(p: Periodo, d: DepsPeriodo): Promise<{ curto: boolean; cancelado: boolean }> {
  const fim = { curto: false, cancelado: true };
  for (let n = 0; n < 100 && !d.serieAlvoPronta() && !d.cancelado(); n++) await d.esperar(50);
  if (d.cancelado() || !d.serieAlvoPronta() || d.tempos().length === 0) return fim;
  for (let n = 0, ocupado = 0; n < (p === "Tudo" ? 20 : 40); ) {
    const t = d.tempos();
    if (p !== "Tudo" && !precisaMaisHistorico(p, t[0]!, t.at(-1)!)) break;
    const r = await d.carregarAnterior();
    if (d.cancelado()) return fim;
    if (r === null) {
      if (++ocupado > 30) break;
      await d.esperar(100);
      if (d.cancelado()) return fim;
      continue;
    }
    if (!r) break;
    n++;
  }
  if (d.cancelado()) return fim;
  const f = faixaDoPeriodo(p, d.tempos());
  d.aplicar(f);
  return { curto: f?.curto ?? false, cancelado: false };
}
