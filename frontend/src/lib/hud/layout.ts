import type { CamadaId, VisibilidadeCamadas } from "./camadas";
import { VISIBILIDADE_PADRAO } from "./camadas";

export type TemaHud = "escuro" | "claro";
export type AbaDoca = "mente" | "livro" | "negocios" | "funding" | "liquidacoes" | "oi" | "longshort" | "diario" | "alertas";
export type TipoGrafico = "velas" | "vazadas";
export const ABAS_DOCA: readonly AbaDoca[] = ["mente", "livro", "negocios", "funding", "liquidacoes", "oi", "longshort", "diario", "alertas"];
export const SECOES_PAINEL = ["favoritos", "ativo", "leitura", "situacao", "sinais", "analise", "detalhes"] as const;
export type SecaoPainel = (typeof SECOES_PAINEL)[number];

/** Estado do HUD que o usuário controla; vai dentro de `layout.hud` (salvo no servidor e no navegador). */
export interface LayoutHud {
  camadas: VisibilidadeCamadas;
  /** true = seção aberta. */
  secoes: Record<SecaoPainel, boolean>;
  doca: AbaDoca;
  docaAberta: boolean;
  painelDireito: boolean;
  tema: TemaHud;
  tipo: TipoGrafico;
  log: boolean;
  porcentagem: boolean;
}

export const LAYOUT_HUD_PADRAO: LayoutHud = {
  camadas: VISIBILIDADE_PADRAO,
  // Leitura em semáforo: Detalhes, Ativo, Favoritos e Análise completa começam recolhidos.
  secoes: { favoritos: false, ativo: false, leitura: true, situacao: true, sinais: true, analise: false, detalhes: false },
  doca: "mente",
  docaAberta: true,
  painelDireito: true,
  tema: "escuro",
  tipo: "velas",
  log: false,
  porcentagem: false,
};

const eObjeto = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null && !Array.isArray(v);

/** Lê o layout salvo sem confiar nele: campo inválido volta ao padrão. */
export function lerLayoutHud(bruto: unknown): LayoutHud {
  const p = LAYOUT_HUD_PADRAO;
  if (!eObjeto(bruto)) return p;
  const camadas = { ...p.camadas };
  if (eObjeto(bruto.camadas)) {
    for (const k of Object.keys(camadas) as CamadaId[]) {
      const v = bruto.camadas[k];
      if (typeof v === "boolean") camadas[k] = v;
    }
  }
  const secoes = { ...p.secoes };
  if (eObjeto(bruto.secoes)) {
    for (const k of SECOES_PAINEL) {
      const v = bruto.secoes[k];
      if (typeof v === "boolean") secoes[k] = v;
    }
  }
  const bool = (v: unknown, padrao: boolean) => (typeof v === "boolean" ? v : padrao);
  return {
    camadas,
    secoes,
    doca: ABAS_DOCA.includes(bruto.doca as AbaDoca) ? (bruto.doca as AbaDoca) : p.doca,
    docaAberta: bool(bruto.docaAberta, p.docaAberta),
    painelDireito: bool(bruto.painelDireito, p.painelDireito),
    tema: bruto.tema === "claro" || bruto.tema === "escuro" ? bruto.tema : p.tema,
    tipo: bruto.tipo === "vazadas" || bruto.tipo === "velas" ? bruto.tipo : p.tipo,
    log: bool(bruto.log, p.log),
    porcentagem: bool(bruto.porcentagem, p.porcentagem),
  };
}

export const alternarCamada = (l: LayoutHud, id: CamadaId): LayoutHud => ({ ...l, camadas: { ...l.camadas, [id]: !l.camadas[id] } });
export const alternarSecao = (l: LayoutHud, id: SecaoPainel): LayoutHud => ({ ...l, secoes: { ...l.secoes, [id]: !l.secoes[id] } });

/** Parcial para `salvarLayout`: só a chave `hud` (o resto do layout não é tocado). */
export function mesclarLayoutHud(_atual: object, hud: LayoutHud): { hud: LayoutHud } {
  return { hud };
}
