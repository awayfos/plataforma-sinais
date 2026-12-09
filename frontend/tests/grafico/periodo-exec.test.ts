import { describe, expect, it } from "vitest";
import { executarPeriodo, type DepsPeriodo } from "@/lib/grafico/periodoExec";

const DIA = 86_400_000;
const FIM = Date.UTC(2026, 11, 8);

/** Série diária de `n` barras terminando em FIM; cada `carregarAnterior` prefixa `pagina` barras (até `max`). */
function cenario(n: number, pagina: number, max: number) {
  let tempos = Array.from({ length: n }, (_, i) => FIM - (n - 1 - i) * DIA);
  const log = { aplicados: [] as unknown[], paginas: 0 };
  let token = 0;
  const deps = (minha: () => boolean = () => false): DepsPeriodo => ({
    esperar: async () => {},
    serieAlvoPronta: () => true,
    cancelado: () => minha(),
    tempos: () => tempos,
    carregarAnterior: async () => {
      await Promise.resolve();
      if (tempos.length >= max) return false;
      log.paginas++;
      const primeira = tempos[0]!;
      tempos = [...Array.from({ length: pagina }, (_, i) => primeira - (pagina - i) * DIA), ...tempos];
      return true;
    },
    aplicar: (f) => void log.aplicados.push(f),
  });
  return { deps, log, nova: () => ++token, token: () => token };
}

describe("executarPeriodo", () => {
  it("1 ano num gráfico de 100 barras: pagina até cobrir o preset e enquadra", async () => {
    const c = cenario(100, 100, 5000);
    const r = await executarPeriodo("1A", c.deps());
    expect(c.log.paginas).toBe(3); // 100 → 400 barras (>= 365)
    expect(r).toEqual({ curto: false, cancelado: false });
    expect(c.log.aplicados).toHaveLength(1);
    expect(c.log.aplicados[0]).toMatchObject({ curto: false });
  });

  it("histórico menor que o preset: mostra tudo e avisa (curto)", async () => {
    const c = cenario(50, 50, 120);
    const r = await executarPeriodo("1A", c.deps());
    expect(r).toEqual({ curto: true, cancelado: false });
    expect(c.log.aplicados[0]).toMatchObject({ from: -1, curto: true });
  });

  it("Tudo seguido de 1M: o Tudo é cancelado, sem fitContent atrasado e sem aviso", async () => {
    const c = cenario(100, 100, 100_000);
    const t1 = c.nova();
    const tudo = executarPeriodo("Tudo", c.deps(() => c.token() !== t1));
    // O usuário clica 1M logo depois: nova geração.
    const t2 = c.nova();
    const mes = executarPeriodo("1M", c.deps(() => c.token() !== t2));
    const [rt, rm] = await Promise.all([tudo, mes]);
    expect(rt).toEqual({ curto: false, cancelado: true });
    expect(rm.cancelado).toBe(false);
    // Só o 1M aplicou faixa; nenhum `null` (fitContent) do Tudo.
    expect(c.log.aplicados).toHaveLength(1);
    expect(c.log.aplicados[0]).toMatchObject({ curto: false });
    expect(c.log.aplicados[0]).not.toBeNull();
  });

  it("troca de ativo no meio da carga: para de paginar e não aplica nada", async () => {
    const c = cenario(100, 100, 100_000);
    let trocou = false;
    const d = c.deps(() => trocou);
    const original = d.carregarAnterior;
    d.carregarAnterior = async () => {
      const r = await original();
      trocou = true; // o ativo mudou enquanto a página chegava
      return r;
    };
    const r = await executarPeriodo("1A", d);
    expect(r).toEqual({ curto: false, cancelado: true });
    expect(c.log.paginas).toBe(1);
    expect(c.log.aplicados).toHaveLength(0);
  });

  it("cancelado enquanto espera a série do tempo novo", async () => {
    const c = cenario(100, 100, 1000);
    let n = 0;
    const d = c.deps(() => n > 2);
    d.serieAlvoPronta = () => false;
    d.esperar = async () => void n++;
    const r = await executarPeriodo("1M", d);
    expect(r.cancelado).toBe(true);
    expect(c.log.aplicados).toHaveLength(0);
  });

  it("série do tempo novo que nunca chega: desiste sem aplicar", async () => {
    const c = cenario(100, 100, 1000);
    const d = c.deps();
    d.serieAlvoPronta = () => false;
    const r = await executarPeriodo("1M", d);
    expect(r.cancelado).toBe(true);
    expect(c.log.aplicados).toHaveLength(0);
  });
});
