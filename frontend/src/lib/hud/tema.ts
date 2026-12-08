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

/** Cores do gráfico a partir das variáveis CSS do tema ativo. */
export function coresDoTema(): { fundo: string; grade: string; texto: string; cursor: string; alta: string; baixa: string; borda: string } {
  const css = getComputedStyle(document.documentElement);
  const v = (nome: string, padrao: string) => css.getPropertyValue(nome).trim() || padrao;
  return {
    fundo: v("--grafico-fundo", "#0b0e13"),
    grade: v("--grafico-grade", "#141a23"),
    texto: v("--grafico-texto", "#8a93a6"),
    cursor: v("--grafico-cursor", "#3a4556"),
    alta: v("--color-alta", "#26a69a"),
    baixa: v("--color-baixa", "#ef5350"),
    borda: v("--color-borda", "#1e2430"),
  };
}
