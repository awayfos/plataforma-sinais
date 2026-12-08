import { VELAS_ILUSTRACAO } from "./velas-ilustracao";

/** Gráfico decorativo do herói. Desenho fixo: NÃO é preço nem dado ao vivo (o endpoint de velas exige login). */
export function GraficoIlustracao() {
  return (
    <svg className="graf-svg" viewBox="0 0 760 300" preserveAspectRatio="none" role="img" aria-label="Ilustração de um gráfico de velas, sem dados reais">
      <rect x="0" y="36.5" width="760" height="27.3" fill="#ff4d4f" fillOpacity="0.14" />
      <rect x="0" y="254.4" width="760" height="27.4" fill="#26d07c" fillOpacity="0.12" />
      {VELAS_ILUSTRACAO.map(([x, y1, y2, ry, rh, alta]) => {
        const cor = alta ? "#26d07c" : "#ff4d4f";
        return (
          <g key={x}>
            <line x1={x} y1={y1} x2={x} y2={y2} stroke={cor} />
            <rect x={x - 4} y={ry} width={8} height={rh} fill={cor} />
          </g>
        );
      })}
    </svg>
  );
}
