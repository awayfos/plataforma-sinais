// Valores digitados em reais ("1.234,56", "10", "10.5") ↔ centavos. Sem float na conta final.

export function lerReais(texto: string): number | null {
  const t = texto.replace(/[R$\s]/g, "");
  if (!t) return null;
  let normal = t;
  if (t.includes(",")) normal = t.replace(/\./g, "").replace(",", ".");
  else if (/^\d{1,3}(\.\d{3})+$/.test(t)) normal = t.replace(/\./g, "");
  if (!/^\d+(\.\d{1,2})?$/.test(normal)) return null;
  const [inteiro, fracao = ""] = normal.split(".");
  return Number(inteiro) * 100 + Number(fracao.padEnd(2, "0"));
}

export function reaisTexto(centavos: number | null | undefined): string {
  if (centavos === null || centavos === undefined) return "";
  return (centavos / 100).toFixed(2).replace(".", ",");
}

/** Mesmo separador de colunas do backend: tab, ";" ou dois ou mais espaços. */
export function dividirLinha(linha: string): string[] {
  const partes = linha.includes("\t") ? linha.split("\t") : linha.includes(";") ? linha.split(";") : linha.trim().split(/\s{2,}/);
  return partes.map((p) => p.trim());
}
