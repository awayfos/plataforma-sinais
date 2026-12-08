import type { TemaHud } from "./layout";

export const CHAVE_TEMA = "sinais:tema";

/** Script inline (antes da pintura) que aplica o tema salvo no navegador, sem piscar. */
export const SCRIPT_TEMA = `try{var t=localStorage.getItem("${CHAVE_TEMA}");if(t==="claro"||t==="escuro")document.documentElement.dataset.tema=t}catch(e){}`;

export function aplicarTema(tema: TemaHud): void {
  document.documentElement.dataset.tema = tema;
  try {
    localStorage.setItem(CHAVE_TEMA, tema);
  } catch {
    /* armazenamento indisponível: o tema vale só nesta sessão */
  }
}

export interface CoresGrafico {
  fundo: string;
  grade: string;
  texto: string;
  cursor: string;
  alta: string;
  baixa: string;
  borda: string;
}

/** Cores do gráfico (canvas) por tema; espelham as variáveis `--grafico-*` e `--color-*` do globals.css. */
export const CORES_GRAFICO: Record<TemaHud, CoresGrafico> = {
  escuro: { fundo: "#0b0e13", grade: "#141a23", texto: "#8a93a6", cursor: "#3a4556", alta: "#26a69a", baixa: "#ef5350", borda: "#1e2430" },
  claro: { fundo: "#ffffff", grade: "#eef1f6", texto: "#586277", cursor: "#9aa5b8", alta: "#0b7a6e", baixa: "#c62828", borda: "#dde2ea" },
};

export const coresDoTema = (tema: TemaHud): CoresGrafico => CORES_GRAFICO[tema];

/** Cores das etiquetas das camadas no canvas: preenchimento sólido (alta/baixa) e a cor do texto sobre ele. */
export function coresCamadas(tema: TemaHud): { alta: string; baixa: string; texto: string } {
  const c = coresDoTema(tema);
  return { alta: c.alta, baixa: c.baixa, texto: tema === "claro" ? "#ffffff" : "#0b0e13" };
}
