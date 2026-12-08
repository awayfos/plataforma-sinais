import { caminhoSparkline } from "@/lib/hud/sparkline";

/** Mini-gráfico de linha (SVG), cor pela direção do período. */
export function Sparkline({ valores, largura = 64, altura = 22 }: { valores: readonly number[]; largura?: number; altura?: number }) {
  const caminho = caminhoSparkline(valores, largura, altura);
  if (!caminho) return <span className="inline-block" style={{ width: largura, height: altura }} aria-hidden="true" />;
  const alta = valores[valores.length - 1]! >= valores[0]!;
  return (
    <svg width={largura} height={altura} viewBox={`0 0 ${largura} ${altura}`} aria-hidden="true" className={alta ? "text-alta" : "text-baixa"}>
      <path d={caminho} fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinejoin="round" strokeLinecap="round" />
    </svg>
  );
}
