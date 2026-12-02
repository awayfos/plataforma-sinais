// Renderizador único das imagens dos cursos e do modo treino (SVG, sem bibliotecas externas).
// Um só estilo: paleta do terminal, mesma largura de vela, mesma fonte e o mesmo desenho de anotação.
import type { Anotacao, Cor, Figura, VelaFigura } from "@/lib/api/educacao";
import { bollinger, ema, rsi, vwap } from "@/lib/indicadores";

export const CORES: Record<Cor, string> = {
  alta: "#26b58c",
  baixa: "#f0616d",
  ouro: "#d6ad5c",
  neutro: "#8a94a6",
  info: "#5aa9e6",
  alerta: "#e3a43c",
};
const FUNDO = "#0c1016";
const GRADE = "#1a212c";
const TEXTO = "#a3acba";
const APAGADO = "#687385";
const FONTE = "var(--font-mono, ui-monospace, monospace)";

/** Largura de cada vela (em unidades do SVG): igual em todas as figuras. */
export const PASSO = 12;
const CORPO = 7;
const ESQ = 10;
const DIR = 62;
const ALT_PRECO = 250;
const ALT_SUB = 76;
const TOPO = 22;
const VAO = 14;

function formatar(v: number): string {
  const casas = Math.abs(v) >= 1000 ? 0 : 2;
  return v.toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas });
}

function fechamentos(velas: VelaFigura[]): number[] {
  // Espaços vazios repetem o último fechamento (só para os indicadores ficarem contínuos).
  const saida: number[] = [];
  let ultimo = velas.find((v) => v !== null)?.[3] ?? 0;
  for (const v of velas) {
    if (v) ultimo = v[3];
    saida.push(ultimo);
  }
  return saida;
}

function marcas(min: number, max: number, n = 4): number[] {
  const passoBruto = (max - min) / n;
  const pot = 10 ** Math.floor(Math.log10(passoBruto || 1));
  const passo = [1, 2, 2.5, 5, 10].map((m) => m * pot).find((p) => p >= passoBruto) ?? passoBruto;
  const saida: number[] = [];
  for (let v = Math.ceil(min / passo) * passo; v <= max; v += passo) saida.push(Number(v.toFixed(8)));
  return saida;
}

type Serie = (number | null)[];

function caminhoSerie(serie: Serie, x: (i: number) => number, y: (v: number) => number): string {
  let d = "";
  let aberto = false;
  serie.forEach((v, i) => {
    if (v === null || !Number.isFinite(v)) {
      aberto = false;
      return;
    }
    d += `${aberto ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`;
    aberto = true;
  });
  return d;
}

function precosAnotacao(a: Anotacao): number[] {
  switch (a.tipo) {
    case "linha":
      return (a.painel ?? "preco") === "preco" ? [a.preco] : [];
    case "zona":
      return [a.de, a.ate];
    case "rotulo":
      return (a.painel ?? "preco") === "preco" ? [a.preco] : [];
    case "segmento":
      return (a.painel ?? "preco") === "preco" ? [a.p1, a.p2] : [];
    case "quebra":
      return [a.preco];
    default:
      return [];
  }
}

function Etiqueta({ x, y, texto, cor, ancora = "start" }: { x: number; y: number; texto: string; cor: string; ancora?: "start" | "middle" | "end" }) {
  const largura = texto.length * 5.6 + 8;
  const x0 = ancora === "start" ? x : ancora === "middle" ? x - largura / 2 : x - largura;
  return (
    <g>
      <rect x={x0} y={y - 9} width={largura} height={13} rx={2} fill={FUNDO} fillOpacity={0.85} stroke={cor} strokeOpacity={0.5} strokeWidth={0.6} />
      <text x={x0 + 4} y={y} fill={cor} fontSize={9.5} fontFamily={FONTE}>
        {texto}
      </text>
    </g>
  );
}

export interface Realce {
  /** Índice da primeira vela realçada (ex.: o futuro revelado no treino). */
  de: number;
  rotulo: string;
}

export function GraficoDidatico({
  figura,
  realce,
  mostrarSelo = true,
  rotuloAcessivel,
}: {
  figura: Figura;
  realce?: Realce;
  mostrarSelo?: boolean;
  rotuloAcessivel?: string;
}) {
  const velas = figura.candles;
  const n = velas.length;
  const anotacoes = figura.anotacoes ?? [];
  const painel = figura.painel ?? null;
  const largura = ESQ + n * PASSO + DIR;
  const yPrecoBase = TOPO;
  const ySub = TOPO + ALT_PRECO + VAO;
  const altura = ySub + (painel ? ALT_SUB : 0) + 16;

  const fech = fechamentos(velas);
  const series: { serie: Serie; cor: string; tracejada?: boolean }[] = [];
  for (const ind of figura.indicadores ?? []) {
    const p = ind.periodo ?? 20;
    if (ind.tipo === "ema") series.push({ serie: ema(fech, p), cor: series.length === 0 ? CORES.ouro : CORES.info });
    if (ind.tipo === "bollinger") {
      const b = bollinger(fech, p);
      series.push({ serie: b.superior, cor: CORES.info }, { serie: b.inferior, cor: CORES.info }, { serie: b.media, cor: CORES.neutro, tracejada: true });
    }
    if (ind.tipo === "vwap") {
      const dados = velas.map((v, i) => ({ t: i * 60_000, o: v?.[0] ?? fech[i]!, h: v?.[1] ?? fech[i]!, l: v?.[2] ?? fech[i]!, c: fech[i]!, v: v?.[4] ?? 0 }));
      series.push({ serie: vwap(dados), cor: CORES.alerta });
    }
  }

  const valores: number[] = [];
  for (const v of velas) if (v) valores.push(v[1], v[2]);
  for (const a of anotacoes) valores.push(...precosAnotacao(a));
  for (const s of series) for (const v of s.serie) if (v !== null && Number.isFinite(v)) valores.push(v);
  const minBruto = Math.min(...valores);
  const maxBruto = Math.max(...valores);
  const folga = (maxBruto - minBruto || 1) * 0.1;
  const min = minBruto - folga;
  const max = maxBruto + folga;

  const x = (i: number) => ESQ + i * PASSO + PASSO / 2;
  const y = (p: number) => yPrecoBase + ((max - p) / (max - min)) * ALT_PRECO;
  const rsiSerie = painel === "rsi" ? rsi(fech) : [];
  const yRsi = (v: number) => ySub + ((100 - v) / 100) * ALT_SUB;
  const volMax = Math.max(1, ...velas.map((v) => v?.[4] ?? 0));
  const yVol = (v: number) => ySub + ALT_SUB - (v / volMax) * ALT_SUB;
  const yPainel = (p: number, qual?: string) => (qual === "rsi" ? yRsi(p) : y(p));
  const precoTop = (i: number) => velas[i]?.[1] ?? fech[i]!;
  const precoFundo = (i: number) => velas[i]?.[2] ?? fech[i]!;

  const selo =
    figura.origem === "ilustrativo"
      ? "Ilustrativo"
      : `Dado real · ${figura.origem.fonte} ${figura.origem.simbolo} ${figura.origem.tg} · ${figura.origem.inicio_utc}`;

  return (
    <svg
      viewBox={`0 0 ${largura} ${altura}`}
      width="100%"
      style={{ maxWidth: largura }}
      role="img"
      aria-label={rotuloAcessivel ?? figura.titulo}
      data-testid={`figura-${figura.id}`}
      className="h-auto rounded-md border border-borda"
    >
      <title>{rotuloAcessivel ?? figura.titulo}</title>
      <rect x={0} y={0} width={largura} height={altura} fill={FUNDO} />
      {/* grade e eixo de preço */}
      {marcas(min, max).map((m) => (
        <g key={`m${m}`}>
          <line x1={ESQ} x2={largura - DIR + 4} y1={y(m)} y2={y(m)} stroke={GRADE} strokeWidth={0.6} />
          <text x={largura - DIR + 8} y={y(m) + 3} fill={APAGADO} fontSize={9} fontFamily={FONTE}>
            {formatar(m)}
          </text>
        </g>
      ))}
      {realce && realce.de < n && (
        <g>
          <rect x={ESQ + realce.de * PASSO} y={yPrecoBase} width={(n - realce.de) * PASSO} height={ALT_PRECO} fill={CORES.ouro} fillOpacity={0.06} />
          <line x1={ESQ + realce.de * PASSO} x2={ESQ + realce.de * PASSO} y1={yPrecoBase} y2={yPrecoBase + ALT_PRECO} stroke={CORES.ouro} strokeDasharray="3 3" strokeWidth={0.8} />
          <Etiqueta x={ESQ + realce.de * PASSO + 4} y={yPrecoBase + ALT_PRECO - 4} texto={realce.rotulo} cor={CORES.ouro} />
        </g>
      )}
      {/* zonas primeiro, para ficarem atrás das velas */}
      {anotacoes.map((a, k) =>
        a.tipo === "zona" ? (
          <rect key={`z${k}`} x={ESQ} width={n * PASSO} y={y(Math.max(a.de, a.ate))} height={Math.abs(y(a.de) - y(a.ate))} fill={CORES[a.cor ?? "ouro"]} fillOpacity={0.12} />
        ) : null,
      )}
      {series.map((s, k) => (
        <path key={`s${k}`} d={caminhoSerie(s.serie, x, y)} fill="none" stroke={s.cor} strokeWidth={1.2} strokeDasharray={s.tracejada ? "4 3" : undefined} />
      ))}
      {/* velas */}
      {velas.map((v, i) => {
        if (!v) return null;
        const [o, h, l, c] = v;
        const cor = c >= o ? CORES.alta : CORES.baixa;
        const topo = y(Math.max(o, c));
        const alturaCorpo = Math.max(1, Math.abs(y(o) - y(c)));
        return (
          <g key={`v${i}`} data-testid="vela">
            <line x1={x(i)} x2={x(i)} y1={y(h)} y2={y(l)} stroke={cor} strokeWidth={1} />
            <rect x={x(i) - CORPO / 2} y={topo} width={CORPO} height={alturaCorpo} fill={cor} />
          </g>
        );
      })}
      {/* painel inferior */}
      {painel && (
        <g>
          <line x1={ESQ} x2={largura - DIR + 4} y1={ySub - VAO / 2} y2={ySub - VAO / 2} stroke={GRADE} />
          <text x={largura - DIR + 8} y={ySub + 9} fill={APAGADO} fontSize={9} fontFamily={FONTE}>
            {painel === "rsi" ? "RSI 14" : "Volume"}
          </text>
          {painel === "volume" &&
            velas.map((v, i) =>
              v ? (
                <rect key={`vol${i}`} x={x(i) - CORPO / 2} y={yVol(v[4])} width={CORPO} height={ySub + ALT_SUB - yVol(v[4])} fill={v[3] >= v[0] ? CORES.alta : CORES.baixa} fillOpacity={0.45} />
              ) : null,
            )}
          {painel === "rsi" && <path d={caminhoSerie(rsiSerie, x, yRsi)} fill="none" stroke={CORES.info} strokeWidth={1.2} />}
        </g>
      )}
      {/* anotações */}
      {anotacoes.map((a, k) => {
        switch (a.tipo) {
          case "linha": {
            const cor = CORES[a.cor ?? "ouro"];
            const yy = yPainel(a.preco, a.painel);
            return (
              <g key={k}>
                <line x1={ESQ} x2={largura - DIR + 4} y1={yy} y2={yy} stroke={cor} strokeWidth={1} strokeDasharray={a.tracejada ? "5 4" : undefined} />
                {a.rotulo && <Etiqueta x={ESQ + 2} y={yy - 4} texto={a.rotulo} cor={cor} />}
              </g>
            );
          }
          case "zona":
            return a.rotulo ? <Etiqueta key={k} x={ESQ + 2} y={y(Math.max(a.de, a.ate)) - 3} texto={a.rotulo} cor={CORES[a.cor ?? "ouro"]} /> : null;
          case "vertical": {
            const cor = CORES[a.cor ?? "neutro"];
            return (
              <g key={k}>
                <line x1={x(a.i)} x2={x(a.i)} y1={TOPO - 6} y2={altura - 14} stroke={cor} strokeWidth={0.9} strokeDasharray="3 3" />
                {a.rotulo && <Etiqueta x={x(a.i) + 3} y={TOPO - 8} texto={a.rotulo} cor={cor} />}
              </g>
            );
          }
          case "seta": {
            const cima = a.direcao === "cima";
            const cor = CORES[a.cor ?? (cima ? "alta" : "baixa")];
            const base = cima ? y(precoFundo(a.i)) + 16 : y(precoTop(a.i)) - 16;
            const ponta = cima ? base - 9 : base + 9;
            return (
              <g key={k}>
                <path d={`M${x(a.i)},${ponta} L${x(a.i) - 5},${base} L${x(a.i) + 5},${base} Z`} fill={cor} />
                {a.rotulo && <Etiqueta x={x(a.i)} y={cima ? base + 14 : base - 6} texto={a.rotulo} cor={cor} ancora="middle" />}
              </g>
            );
          }
          case "rotulo":
            return <Etiqueta key={k} x={x(a.i)} y={yPainel(a.preco, a.painel)} texto={a.texto} cor={CORES[a.cor ?? "neutro"]} ancora="middle" />;
          case "pivo": {
            const topo = a.lado === "topo";
            const yy = topo ? y(precoTop(a.i)) - 6 : y(precoFundo(a.i)) + 6;
            const cor = topo ? CORES.baixa : CORES.alta;
            return (
              <g key={k}>
                <circle cx={x(a.i)} cy={yy} r={2.6} fill={cor} />
                {a.texto && (
                  <text x={x(a.i)} y={topo ? yy - 5 : yy + 11} fill={cor} fontSize={9} textAnchor="middle" fontFamily={FONTE}>
                    {a.texto}
                  </text>
                )}
              </g>
            );
          }
          case "segmento": {
            const cor = CORES[a.cor ?? "ouro"];
            const y1 = yPainel(a.p1, a.painel);
            const y2 = yPainel(a.p2, a.painel);
            return (
              <g key={k}>
                <line x1={x(a.i1)} x2={x(a.i2)} y1={y1} y2={y2} stroke={cor} strokeWidth={1.4} strokeDasharray={a.tracejada ? "5 4" : undefined} />
                {a.rotulo && <Etiqueta x={(x(a.i1) + x(a.i2)) / 2 + (a.i1 === a.i2 ? 6 : 0)} y={Math.min(y1, y2) - 5} texto={a.rotulo} cor={cor} ancora={a.i1 === a.i2 ? "start" : "middle"} />}
              </g>
            );
          }
          case "quebra": {
            const cor = CORES[a.cor ?? "ouro"];
            return (
              <g key={k} data-testid="quebra">
                <line x1={x(a.i_pivo)} x2={x(a.i_rompe)} y1={y(a.preco)} y2={y(a.preco)} stroke={cor} strokeWidth={1} strokeDasharray="4 3" />
                <text x={(x(a.i_pivo) + x(a.i_rompe)) / 2} y={y(a.preco) - 4} fill={cor} fontSize={9} fontWeight={600} textAnchor="middle" fontFamily={FONTE}>
                  {a.texto}
                </text>
              </g>
            );
          }
          default:
            return null;
        }
      })}
      {mostrarSelo && (
        <g>
          <rect x={largura - DIR - 4 - selo.length * 5.4 - 10} y={4} width={selo.length * 5.4 + 10} height={13} rx={6.5} fill={FUNDO} stroke={figura.origem === "ilustrativo" ? CORES.ouro : CORES.info} strokeWidth={0.7} />
          <text x={largura - DIR - 4 - selo.length * 5.4 - 5} y={13.5} fill={figura.origem === "ilustrativo" ? CORES.ouro : CORES.info} fontSize={8.5} fontFamily={FONTE}>
            {selo}
          </text>
        </g>
      )}
      <text x={ESQ} y={altura - 4} fill={TEXTO} fillOpacity={0.4} fontSize={8} fontFamily={FONTE}>
        Plataforma Sinais
      </text>
    </svg>
  );
}

/** Converte candles da API (preços em texto) para o formato das figuras. */
export function velasDaApi(candles: { o: string; h: string; l: string; c: string; v: string | number }[]): VelaFigura[] {
  return candles.map((c) => [Number(c.o), Number(c.h), Number(c.l), Number(c.c), Number(c.v)]);
}
