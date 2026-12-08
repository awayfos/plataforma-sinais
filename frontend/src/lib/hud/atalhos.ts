import type { TempoGrafico } from "@/lib/api/tipos";
import type { CamadaId } from "./camadas";

export type AcaoAtalho =
  | { tipo: "tempo"; tempo: TempoGrafico }
  | { tipo: "camada"; id: CamadaId }
  | { tipo: "tema" }
  | { tipo: "painel" }
  | { tipo: "doca" }
  | { tipo: "busca" }
  | { tipo: "tela-cheia" }
  | { tipo: "ajuda" };

const TEMPOS: Record<string, TempoGrafico> = { "1": "1m", "2": "5m", "3": "15m", "4": "1h", "5": "4h", "6": "1d", "7": "1w" };
const CAMADAS: Record<string, CamadaId> = { z: "zonas", e: "estrutura", p: "pivos", r: "regimes" };

export interface TeclaEntrada {
  key: string;
  code?: string;
  alvoEditavel?: boolean;
  ctrl?: boolean;
  meta?: boolean;
  alt?: boolean;
  shift?: boolean;
}

/**
 * Atalhos do HUD: 1–7 trocam o tempo gráfico; Shift+Z/E/P/R ligam as camadas; T tema; B painel direito;
 * D doca; "/" ou Ctrl+K busca ativo; F tela cheia; "?" ajuda. Alt+letra segue com as ferramentas de desenho.
 */
export function acaoDoAtalho(t: TeclaEntrada): AcaoAtalho | null {
  if (t.alvoEditavel) return null;
  const k = t.key.toLowerCase();
  if ((t.ctrl || t.meta) && k === "k") return { tipo: "busca" };
  if (t.ctrl || t.meta || t.alt) return null;
  if (k === "/") return { tipo: "busca" };
  if (k === "?") return { tipo: "ajuda" };
  if (t.shift) return k in CAMADAS ? { tipo: "camada", id: CAMADAS[k]! } : null;
  if (k in TEMPOS) return { tipo: "tempo", tempo: TEMPOS[k]! };
  if (k === "t") return { tipo: "tema" };
  if (k === "b") return { tipo: "painel" };
  if (k === "d") return { tipo: "doca" };
  if (k === "f") return { tipo: "tela-cheia" };
  return null;
}
