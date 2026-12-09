// Derivativos da Binance Futures no dock: frescor ("atualizado há X s"), contagem e formatação pt-BR.
// Nada aqui inventa número: sem dado recente o painel mostra MSG_SEM_DADOS.

export const MSG_SEM_DADOS = "Sem dados da Binance Futures no momento";

/** Limites de idade (s) além dos quais o painel trata o bloco como defasado, mesmo sem resposta nova. */
export const LIMITE_RAPIDO_S = 180;
export const LIMITE_METRICAS_S = 1200;

/** Idade do dado: a informada pelo servidor + o que passou aqui desde o recebimento (sem depender do relógio do servidor). */
export function idadeSegundos(haNoServidorS: number, recebidoEm: number, agora: number): number {
  return haNoServidorS + Math.max(0, Math.floor((agora - recebidoEm) / 1000));
}

export function rotuloIdade(s: number): string {
  if (s < 120) return `atualizado há ${s} s`;
  if (s < 7200) return `atualizado há ${Math.floor(s / 60)} min`;
  return `atualizado há ${Math.floor(s / 3600)} h`;
}

export function blocoValido(bloco: { atualizado_ha_s: number } | null | undefined, limiteS: number, recebidoEm: number, agora: number): boolean {
  return !!bloco && idadeSegundos(bloco.atualizado_ha_s, recebidoEm, agora) <= limiteS;
}

export function segundosAteFunding(faltamS: number, recebidoEm: number, agora: number): number {
  return Math.max(0, faltamS - Math.max(0, Math.floor((agora - recebidoEm) / 1000)));
}

const nf = (casas: number, sinal = false) =>
  new Intl.NumberFormat("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas, ...(sinal ? { signDisplay: "exceptZero" as const } : {}) });

/** Taxa de funding (fração) em %, 4 casas: 0,0001 → "0,0100%". */
export function formatarFunding(taxa: number): string {
  return `${nf(4).format(taxa * 100)}%`;
}

export function formatarVariacao(pct: number | null | undefined): string {
  if (pct === null || pct === undefined || !Number.isFinite(pct)) return "—";
  return `${nf(2, true).format(pct)}%`;
}

export function formatarRazao(r: number): string {
  return nf(2).format(r);
}

/** Valor em dólares, compacto: US$ 1,23 mi, US$ 98,5 mil, US$ 420. */
export function formatarUsd(v: number): string {
  const a = Math.abs(v);
  if (a >= 1e9) return `US$ ${nf(2).format(v / 1e9)} bi`;
  if (a >= 1e6) return `US$ ${nf(2).format(v / 1e6)} mi`;
  if (a >= 1e3) return `US$ ${nf(1).format(v / 1e3)} mil`;
  return `US$ ${new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 0 }).format(v)}`;
}

/** "2h 14min 05s" / "14min 05s" / "5s". */
export function formatarContagem(s: number): string {
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const seg = String(s % 60).padStart(2, "0");
  if (h > 0) return `${h}h ${String(m).padStart(2, "0")}min ${seg}s`;
  if (m > 0) return `${m}min ${seg}s`;
  return `${s}s`;
}

/** null = cobertura completa; senão "parcial (últimos 30 min)" (ou "parcial (sem cobertura)"). */
export function rotuloCobertura(janelaS: number, coberturaS: number): string | null {
  if (janelaS <= 0 || coberturaS >= janelaS) return null;
  const min = Math.floor(coberturaS / 60);
  if (min < 1) return "parcial (menos de 1 min)";
  if (min < 120) return `parcial (últimos ${min} min)`;
  return `parcial (últimas ${Math.floor(min / 60)} h)`;
}
