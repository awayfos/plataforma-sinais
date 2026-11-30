// Marcações dos sinais no gráfico (puro): entrada no candle e no preço exato, linha da entrada
// enquanto o sinal está ativo, linha vertical do vencimento e o resultado desenhado ao vencer.
import type { SinalAoVivo, TempoGrafico } from "./api/tipos";
import { duracaoTempo, tempoDoGrafico } from "./candles";
import { formatarHora } from "./formato";
import { ROTULO_EXPIRACAO } from "./sinais";

export type CorMarca = "alta" | "baixa" | "neutro" | "ouro";

export interface Marcador {
  time: number;
  preco: number;
  forma: "arrowUp" | "arrowDown" | "circle" | "square";
  texto: string;
  cor: CorMarca;
}

export interface Marcacoes {
  marcadores: Marcador[];
  linhasEntrada: { preco: number; titulo: string; cor: CorMarca }[];
  verticais: { time: number; rotulo: string; cor: CorMarca }[];
}

function alinhar(ms: number, tempo: TempoGrafico): number {
  const d = duracaoTempo(tempo);
  return tempoDoGrafico(ms - (((ms % d) + d) % d), tempo);
}

const COR_RESULTADO: Record<string, CorMarca> = { WIN: "alta", LOSS: "baixa", EMPATE: "neutro", SEM_DADO: "neutro" };
const TEXTO_RESULTADO: Record<string, string> = { WIN: "WIN", LOSS: "LOSS", EMPATE: "EMPATE", SEM_DADO: "SEM DADO" };

export function marcacoesDeSinais(sinais: SinalAoVivo[], tempo: TempoGrafico): Marcacoes {
  const marcadores: Marcador[] = [];
  const linhasEntrada: Marcacoes["linhasEntrada"] = [];
  const verticais: Marcacoes["verticais"] = [];
  for (const s of sinais) {
    const compra = s.direcao === "COMPRA";
    const cor: CorMarca = compra ? "alta" : "baixa";
    const preco = Number(s.preco_referencia);
    marcadores.push({
      time: alinhar(s.decisao_t, tempo),
      preco,
      forma: compra ? "arrowUp" : "arrowDown",
      texto: `${s.direcao} ${ROTULO_EXPIRACAO[s.expiracao]}`,
      cor,
    });
    if (s.resultado === null) {
      linhasEntrada.push({ preco, titulo: `Entrada ${s.direcao}`, cor });
      verticais.push({ time: alinhar(s.vencimento_t, tempo), rotulo: `Vence ${formatarHora(s.vencimento_t).slice(0, 5)}`, cor: "ouro" });
    } else {
      const final = s.preco_final !== null ? Number(s.preco_final) : preco;
      marcadores.push({
        time: alinhar(s.vencimento_t, tempo),
        preco: final,
        forma: "circle",
        texto: TEXTO_RESULTADO[s.resultado] ?? s.resultado,
        cor: COR_RESULTADO[s.resultado] ?? "neutro",
      });
    }
  }
  marcadores.sort((a, b) => a.time - b.time);
  return { marcadores, linhasEntrada, verticais };
}
