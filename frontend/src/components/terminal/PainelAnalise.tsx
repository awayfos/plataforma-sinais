"use client";

import type { Analise, Direcao3, EventoEstrutura, Leitura, Modo, Regiao, TempoTendencia } from "@/lib/api/tipos";
import { fasePriceAction, ladoDaPressao, parcelaCompradora, ROTULO_PRESSAO } from "@/lib/analise";
import { formatarHora, formatarNumero, formatarPercentual, formatarPreco } from "@/lib/formato";
import type { TermoGlossario } from "@/lib/glossario";
import { Dica } from "@/components/ui/Dica";
import { Carregando, ErroEstado } from "@/components/ui/Estado";
import { tituloPainel } from "@/components/ui/estilos";

/** A partir de quantos toques a região é tratada como "difícil de romper". */
export const TOQUES_DIFICIL = 3;

const TEMPOS: TempoTendencia[] = ["1m", "5m", "15m", "1h"];

const TENDENCIA: Record<`${Direcao3}`, { texto: string; icone: string; cor: string }> = {
  "1": { texto: "Alta", icone: "▲", cor: "text-alta border-alta/30 bg-alta/[0.07]" },
  "0": { texto: "Lateral", icone: "■", cor: "text-neutro border-borda-forte bg-painel-2" },
  "-1": { texto: "Baixa", icone: "▼", cor: "text-baixa border-baixa/30 bg-baixa/[0.07]" },
};

const EVENTO: Record<EventoEstrutura, { texto: string; cor: string }> = {
  BOS_ALTA: { texto: "Rompimento de estrutura para cima (BOS)", cor: "text-alta" },
  BOS_BAIXA: { texto: "Rompimento de estrutura para baixo (BOS)", cor: "text-baixa" },
  CHOCH_ALTA: { texto: "Mudança de caráter para alta (CHoCH)", cor: "text-alta" },
  CHOCH_BAIXA: { texto: "Mudança de caráter para baixa (CHoCH)", cor: "text-baixa" },
};

function Secao({ titulo, termo, children }: { titulo: string; termo?: TermoGlossario; children: React.ReactNode }) {
  return (
    <section className="border-t border-borda px-4 py-3">
      <h3 className={`${tituloPainel} mb-2 flex items-center`}>
        {titulo}
        {termo && <Dica termo={termo} />}
      </h3>
      {children}
    </section>
  );
}

function LinhaRegiao({ tipo, regiao }: { tipo: "resistencia" | "suporte"; regiao: Regiao | null }) {
  const nome = tipo === "resistencia" ? "Resistência" : "Suporte";
  return (
    <div data-testid={`regiao-${tipo}`} className="flex items-start justify-between gap-3 py-1">
      <div>
        <p className="flex items-center text-xs font-medium text-suave">
          <span className={`mr-2 inline-block h-2.5 w-0.5 rounded ${tipo === "resistencia" ? "bg-baixa" : "bg-alta"}`} aria-hidden="true" />
          {nome}
          <Dica termo={tipo} />
        </p>
        {regiao ? (
          <p className="mt-0.5 text-[11px] text-apagado">
            a <span className="num text-suave">{formatarNumero(regiao.distancia_atr, 1)} ATR</span>
            <Dica termo="distancia_atr" /> · {regiao.toques} {regiao.toques === 1 ? "toque" : "toques"}
            {regiao.toques >= TOQUES_DIFICIL && (
              <span className="ml-1.5 rounded border border-ouro/40 bg-ouro/10 px-1 py-px text-[10px] font-semibold text-ouro">
                difícil de romper
              </span>
            )}
          </p>
        ) : (
          <p className="mt-0.5 text-[11px] text-apagado">Nenhuma região próxima</p>
        )}
      </div>
      {regiao && <span className="num text-sm text-texto">{formatarPreco(regiao.preco)}</span>}
    </div>
  );
}

/** Barra de 0 a 100% de compradores, com a linha do meio em 50% (equilíbrio) e preenchimento a partir dela. */
function Medidor({ fracao, rotulo }: { fracao: number; rotulo: string }) {
  const p = Math.max(0, Math.min(1, fracao));
  const compradores = p >= 0.5;
  return (
    <div className="relative mt-1.5 h-1.5 rounded-full bg-painel-2" role="img" aria-label={rotulo}>
      <div
        className={`absolute inset-y-0 rounded-full ${compradores ? "bg-alta" : "bg-baixa"}`}
        style={compradores ? { left: "50%", width: `${(p - 0.5) * 100}%` } : { left: `${p * 100}%`, width: `${(0.5 - p) * 100}%` }}
      />
      <div className="absolute inset-y-[-2px] left-1/2 w-px bg-suave" aria-hidden="true" data-testid="linha-50" />
    </div>
  );
}

const ROTULO_CONTEXTO: Record<Leitura["contexto"], string> = {
  tendencia: "Tendência",
  lateral: "Lateral",
  zona_de_decisao: "Zona de decisão",
  exaustao: "Exaustão",
};
const ROTULO_VIES: Record<Leitura["vies"], string> = {
  comprador: "Viés comprador",
  vendedor: "Viés vendedor",
  neutro: "Sem viés definido",
};
const ROTULO_CONFIANCA: Record<Leitura["nivel_de_confianca_da_leitura"], string> = {
  baixa: "baixa",
  media: "média",
  alta: "alta",
};

const ROTULO_ALINHAMENTO: Record<NonNullable<Leitura["alinhamento"]>, string> = {
  a_favor: "a favor",
  contra: "contra",
  neutro: "neutro",
};

/** Leitura da IA: síntese descritiva no topo do painel. Nunca é sinal: sem COMPRA/VENDA nem probabilidade. */
export function LeituraIA({ leitura }: { leitura: Leitura }) {
  return (
    <section className="border-b border-borda px-4 pb-3" aria-label="Leitura da IA" data-testid="leitura-ia">
      <div className="flex flex-wrap items-baseline justify-between gap-2 pt-1">
        <h3 className={tituloPainel}>Leitura da IA</h3>
        <span className="text-[10px] text-apagado" data-testid="leitura-aviso">
          {leitura.aviso} · pesos não validados
        </span>
      </div>
      <p className="mt-1.5 flex flex-wrap items-center gap-1.5 text-[13px] font-semibold text-texto">
        <span data-testid="leitura-vies">
          {ROTULO_VIES[leitura.vies]}
          {leitura.vies !== "neutro" ? ` ${leitura.forca}` : ""}
        </span>
        <span className="rounded border border-borda-forte px-1.5 py-px text-[10px] font-medium text-suave" data-testid="leitura-contexto">
          {ROTULO_CONTEXTO[leitura.contexto]}
        </span>
      </p>
      {leitura.alinhamento && (
        <p className="mt-1 text-[11px] text-apagado" data-testid="leitura-alinhamento">
          Tendência maior (4h/1D): {ROTULO_ALINHAMENTO[leitura.alinhamento]}
          {leitura.contra_tendencia_maior ? " — contra a tendência maior, peso reduzido" : ""}
        </p>
      )}
      <p className="mt-1 text-[11px] text-apagado" data-testid="leitura-confianca">
        Concordância dos sinais: {ROTULO_CONFIANCA[leitura.nivel_de_confianca_da_leitura]} ({leitura.sinais_concordantes} de{" "}
        {leitura.sinais_considerados}). Não é probabilidade de acerto.
      </p>
      <p className="mt-2 text-[13px] leading-snug text-texto" data-testid="leitura-esperar">
        {leitura.o_que_esperar}
      </p>
      {(leitura.pontos_a_favor.length > 0 || leitura.pontos_contra.length > 0) && (
        <div className="mt-2 grid grid-cols-1 gap-2 text-[12px] sm:grid-cols-2">
          <div>
            <p className="text-[10px] font-semibold tracking-wide text-apagado uppercase">A favor</p>
            <ul className="mt-0.5 space-y-0.5" data-testid="leitura-a-favor">
              {leitura.pontos_a_favor.length === 0 ? <li className="text-apagado">—</li> : leitura.pontos_a_favor.map((p) => <li key={p}>{p}</li>)}
            </ul>
          </div>
          <div>
            <p className="text-[10px] font-semibold tracking-wide text-apagado uppercase">Contra</p>
            <ul className="mt-0.5 space-y-0.5" data-testid="leitura-contra">
              {leitura.pontos_contra.length === 0 ? <li className="text-apagado">—</li> : leitura.pontos_contra.map((p) => <li key={p}>{p}</li>)}
            </ul>
          </div>
        </div>
      )}
    </section>
  );
}

function LinhaFaixa({ faixa }: { faixa: NonNullable<Analise["regioes"]["faixa"]> }) {
  return (
    <div data-testid="regiao-faixa" className="flex items-start justify-between gap-3 py-1">
      <div>
        <p className="text-xs font-medium text-suave">Faixa de consolidação</p>
        <p className="mt-0.5 text-[11px] text-apagado">
          suporte e resistência colados: {faixa.toques_inferior} {faixa.toques_inferior === 1 ? "toque" : "toques"} embaixo e{" "}
          {faixa.toques_superior} {faixa.toques_superior === 1 ? "toque" : "toques"} em cima
        </p>
      </div>
      <span className="num text-sm text-texto">
        {formatarPreco(faixa.inferior)} – {formatarPreco(faixa.superior)}
      </span>
    </div>
  );
}

export function PainelAnalise({
  analise,
  modo,
  aberto,
  carregando = false,
  erro,
  aoTentarDeNovo,
  semLeitura = false,
}: {
  analise: Analise | null;
  modo: Modo;
  aberto: boolean;
  carregando?: boolean;
  erro?: string | null;
  aoTentarDeNovo?: () => void;
  /** A Leitura da IA é mostrada em outro lugar (seção própria do HUD). */
  semLeitura?: boolean;
}) {
  if (!aberto) {
    return (
      <p className="px-4 py-6 text-center text-sm text-apagado">
        Mercado fechado. Fora do horário do ativo não há análise nem sinal.
      </p>
    );
  }
  if (erro) return <div className="p-4"><ErroEstado mensagem={erro} aoTentarDeNovo={aoTentarDeNovo} /></div>;
  if (!analise || carregando) return <div className="p-4"><Carregando rotulo="Carregando análise…" linhas={6} /></div>;

  const avancado = modo === "avancado";
  const pressaoFracao = parcelaCompradora(analise.volume);
  const ladoPressao = pressaoFracao === null ? null : ladoDaPressao(pressaoFracao);
  const fase = fasePriceAction(analise.price_action);
  const tempoAdx = analise.forca_tendencia_tempo ?? "1m";

  return (
    <div>
      <div className="flex items-baseline justify-between px-4 pt-3 pb-2">
        <span className="num text-lg font-semibold text-texto">{formatarPreco(analise.preco)}</span>
        <span className="text-[11px] text-apagado">
          {/* t é a abertura do último candle de 1m fechado */}
          Último minuto fechado ·{" "}
          <span className="num" data-testid="minuto-analise">
            {formatarHora(analise.t).slice(0, 5)}–{formatarHora(analise.t + 60_000).slice(0, 5)}
          </span>
        </span>
      </div>

      {analise.leitura && !semLeitura && <LeituraIA leitura={analise.leitura} />}

      {analise.resumo.length > 0 && (
        <section className="px-4 pb-3" aria-label="Leitura do momento">
          <ul className="space-y-1.5">
            {analise.resumo.map((frase) => (
              <li key={frase} className="flex gap-2 text-[13px] leading-snug text-texto">
                <span className="mt-[7px] size-1 shrink-0 rounded-full bg-ouro" aria-hidden="true" />
                {frase}
              </li>
            ))}
          </ul>
        </section>
      )}

      <Secao titulo="Tendência" termo="tendencia">
        <div className="grid grid-cols-4 gap-1.5">
          {TEMPOS.map((tg) => {
            const valor = analise.tendencia[tg] as Direcao3 | undefined;
            const t = valor === undefined ? null : (TENDENCIA[`${valor}`] ?? null);
            return (
              <div
                key={tg}
                data-testid={`tendencia-${tg}`}
                className={`rounded border px-2 py-1.5 text-center ${t ? t.cor : "border-borda text-apagado"}`}
              >
                <span className="num block text-[10px] text-apagado">{tg}</span>
                {t ? (
                  <span className="text-xs font-semibold">
                    <span aria-hidden="true" className="mr-1 text-[0.7em]">
                      {t.icone}
                    </span>
                    {t.texto}
                  </span>
                ) : (
                  <span className="text-xs" title="Sem dado deste tempo gráfico">—</span>
                )}
              </div>
            );
          })}
        </div>
        {avancado && (
          <p className="mt-2 flex items-center text-[11px] text-apagado">
            Força (ADX do {tempoAdx}): <span className="num ml-1 text-suave">{formatarNumero(analise.forca_tendencia, 1)}</span>
            <Dica termo="adx" />
          </p>
        )}
      </Secao>

      <Secao titulo="Regiões">
        {analise.regioes.faixa ? (
          <LinhaFaixa faixa={analise.regioes.faixa} />
        ) : (
          <>
            <LinhaRegiao tipo="resistencia" regiao={analise.regioes.resistencia} />
            <LinhaRegiao tipo="suporte" regiao={analise.regioes.suporte} />
          </>
        )}
      </Secao>

      <Secao titulo="Estrutura" termo="estrutura">
        {analise.estrutura.ultimo_evento ? (
          <p className={`text-[13px] font-medium ${EVENTO[analise.estrutura.ultimo_evento].cor}`}>
            {EVENTO[analise.estrutura.ultimo_evento].texto}
          </p>
        ) : (
          <p className="text-[13px] text-apagado">Sem rompimento recente</p>
        )}
        {avancado && (
          <p className="mt-1 text-[11px] text-apagado">
            Topo <span className="num text-suave">{formatarPreco(analise.estrutura.topo)}</span> · Fundo{" "}
            <span className="num text-suave">{formatarPreco(analise.estrutura.fundo)}</span>
          </p>
        )}
      </Secao>

      <Secao titulo="Volume e fluxo">
        <div className="grid grid-cols-2 gap-3">
          <div>
            <p className="flex items-center text-[11px] text-apagado">
              Volume relativo
              <Dica termo="volume_relativo" />
            </p>
            <p className="num text-sm text-texto" data-testid="volume-relativo">
              {analise.volume.relativo === null ? "—" : `${formatarNumero(analise.volume.relativo, 1)}× a média`}
            </p>
          </div>
          <div>
            <p className="flex items-center text-[11px] text-apagado">
              Pressão compradora
              <Dica termo="pressao_compradora" />
            </p>
            <p className="num text-sm text-texto" data-testid="pressao-compradora">
              {pressaoFracao === null ? "—" : `Compradores ${formatarPercentual(pressaoFracao, 0)}`}
            </p>
            {pressaoFracao !== null && ladoPressao !== null && (
              <>
                <Medidor
                  fracao={pressaoFracao}
                  rotulo={`Compradores ${formatarPercentual(pressaoFracao, 0)} do volume agressor; 50% é o equilíbrio`}
                />
                <p className="mt-1 text-[11px] text-apagado" data-testid="pressao-rotulo">
                  {ROTULO_PRESSAO[ladoPressao]}
                </p>
              </>
            )}
          </div>
        </div>
      </Secao>

      <Secao titulo="Price action">
        <ul className="flex flex-wrap gap-1.5 text-[11px]">
          <li
            data-testid="fase-price-action"
            className={`inline-flex items-center rounded border px-2 py-1 ${
              fase?.includes("perdendo") ? "border-alerta/40 text-alerta" : fase?.includes("forte") ? "border-info/40 text-info" : "border-borda text-apagado"
            }`}
          >
            {fase ?? "Impulso: —"}
            {avancado && analise.price_action.impulso !== null ? ` (${formatarNumero(analise.price_action.impulso, 2)} ATR)` : ""}
            <Dica termo="impulso" />
          </li>
          <li
            className={`inline-flex items-center rounded border px-2 py-1 ${
              analise.price_action.lateral ? "border-alerta/40 text-alerta" : "border-borda text-apagado"
            }`}
          >
            {analise.price_action.lateral ? "Mercado lateral" : "Fora de lateralização"}
            <Dica termo="lateral" />
          </li>
        </ul>
      </Secao>

      {avancado && (
        <Secao titulo="Indicadores">
          <dl className="grid grid-cols-3 gap-x-3 gap-y-2 text-[11px]">
            {(
              [
                ["RSI", "rsi", formatarNumero(analise.indicadores.rsi, 1)],
                ["MACD hist.", "macd", formatarNumero(analise.indicadores.macd_hist, 2)],
                ["Estoc. %K", "estocastico", formatarNumero(analise.indicadores.estoc_k, 1)],
                ["Bollinger %B", "bollinger", formatarNumero(analise.indicadores.bb_pct, 2)],
                ["ATR", "atr", formatarNumero(analise.indicadores.atr, 2)],
              ] as const
            ).map(([nome, termo, valor]) => (
              <div key={nome}>
                <dt className="flex items-center text-apagado">
                  <span>{nome}</span>
                  <Dica termo={termo} />
                </dt>
                <dd className="num text-[13px] text-texto">{valor}</dd>
              </div>
            ))}
          </dl>
        </Secao>
      )}
    </div>
  );
}
