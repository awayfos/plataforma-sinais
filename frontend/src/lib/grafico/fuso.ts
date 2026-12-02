// Rótulos de tempo do gráfico. Os dados ficam em UTC (lib/candles.ts › tempoDoGrafico); aqui se escolhe o
// fuso só para mostrar: Brasília no intradiário; no diário e no semanal, a data UTC da barra (a barra de 1d
// abre 00:00 UTC, como na Binance — em Brasília ela cairia às 21:00 do dia anterior).
import type { TempoGrafico } from "@/lib/api/tipos";
import { FUSO } from "@/lib/formato";
import { TEMPOS_DIARIOS } from "@/lib/candles";

type Partes = { ano: number; mes: number; dia: number; hora: number; minuto: number; semana: string };

const MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
const cache = new Map<string, Intl.DateTimeFormat>();

function partes(segundos: number, fuso: string): Partes {
  let f = cache.get(fuso);
  if (!f) {
    f = new Intl.DateTimeFormat("en-US", {
      timeZone: fuso,
      year: "numeric",
      month: "numeric",
      day: "numeric",
      hour: "numeric",
      minute: "numeric",
      weekday: "short",
      hourCycle: "h23",
    });
    cache.set(fuso, f);
  }
  const p: Record<string, string> = {};
  for (const x of f.formatToParts(segundos * 1000)) p[x.type] = x.value;
  const semana = { Sun: "dom", Mon: "seg", Tue: "ter", Wed: "qua", Thu: "qui", Fri: "sex", Sat: "sáb" }[p.weekday ?? ""] ?? "";
  return { ano: Number(p.year), mes: Number(p.month), dia: Number(p.day), hora: Number(p.hour) % 24, minuto: Number(p.minute), semana };
}

const d2 = (n: number) => String(n).padStart(2, "0");

/** Fuso dos rótulos para o tempo gráfico. */
export function fusoDoTempo(tempo: TempoGrafico): string {
  return TEMPOS_DIARIOS.includes(tempo) ? "UTC" : FUSO;
}

/**
 * Rótulo das marcas do eixo de tempo (`timeScale.tickMarkFormatter`). `tipo` é o `TickMarkType` da biblioteca
 * (0 ano, 1 mês, 2 dia, 3 hora, 4 hora com segundos). As marcas de dia/mês/ano da biblioteca caem na virada
 * em UTC; no fuso de Brasília isso é 21:00, então elas viram hora — e a hora 00:00 local vira a data.
 */
export function rotuloMarca(segundos: number, tipo: number, tempo: TempoGrafico): string {
  void tipo; // o peso da marca vem da virada em UTC; o texto segue o fuso escolhido
  const p = partes(segundos, fusoDoTempo(tempo));
  if (p.hora !== 0 || p.minuto !== 0) return `${d2(p.hora)}:${d2(p.minuto)}`;
  if (p.dia !== 1) return String(p.dia);
  return p.mes === 1 ? String(p.ano) : MESES[p.mes - 1]!;
}

/** Rótulo do cursor no eixo de tempo (`localization.timeFormatter`): "sex 27 nov '26 01:30" / "sex 27 nov '26". */
export function rotuloCursor(segundos: number, tempo: TempoGrafico): string {
  const p = partes(segundos, fusoDoTempo(tempo));
  const data = `${p.semana} ${d2(p.dia)} ${MESES[p.mes - 1]} '${String(p.ano).slice(-2)}`;
  return TEMPOS_DIARIOS.includes(tempo) ? data : `${data} ${d2(p.hora)}:${d2(p.minuto)}`;
}
