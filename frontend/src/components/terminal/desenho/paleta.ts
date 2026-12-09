import type { Desenho } from "@/lib/api/tipos";

export const PALETA = ["#d6ad5c", "#f0616d", "#26b58c", "#5aa9e6", "#b48cf2", "#f5a524", "#ffffff", "#a3acba"] as const;
export const ESPESSURAS = [1, 2, 3, 4] as const;

/** Tipos com retas que podem ser estendidas para os lados. */
export function aceitaExtensao(d: Desenho): boolean {
  return d.tipo === "tendencia" || d.tipo === "raio" || d.tipo === "reta" || d.tipo === "raioH" || d.tipo === "canal" || d.tipo === "fib";
}

/** Tipos cuja linha pode ser sólida, tracejada ou pontilhada. */
export function aceitaLinha(d: Desenho): boolean {
  return d.tipo !== "texto" && d.tipo !== "posicao" && d.tipo !== "regua";
}

export interface AcoesDesenho {
  estilo: (id: string, parcial: Partial<NonNullable<Desenho["estilo"]>>) => void;
  alternarBloqueio: (id: string) => void;
  alternarOculto: (id: string) => void;
  clonar: (id: string) => void;
  remover: (id: string) => void;
  configurar: (id: string) => void;
}
