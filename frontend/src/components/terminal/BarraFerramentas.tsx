"use client";

import { TEMPOS_DIARIOS } from "@/lib/candles";
import { TEMPOS_GRAFICOS, type Desenho, type IndicadoresGrafico, type TempoGrafico } from "@/lib/api/tipos";
import { descreverDesenho } from "@/lib/grafico/desenhos";
import type { TermoGlossario } from "@/lib/glossario";
import { Dica } from "@/components/ui/Dica";
import { CONFIG_PADRAO, type ConfigIndicadores } from "@/lib/grafico/configIndicadores";
import { nomeFerramenta, type Ferramenta } from "@/lib/grafico/desenhos";
import { ROTULOS_CAMADAS, type CamadaId, type VisibilidadeCamadas } from "@/lib/hud/camadas";
import type { TipoGrafico } from "@/lib/hud/layout";
import { Icone } from "@/components/hud/Icone";

/** Ferramentas com atalho de teclado (Alt + letra), como no TradingView. */
export const FERRAMENTAS: { valor: Ferramenta; icone: string; atalho?: string }[] = [
  { valor: "cursor", icone: "↖", atalho: "Esc" },
  { valor: "tendencia", icone: "╱", atalho: "Alt+T" },
  { valor: "raio", icone: "↗", atalho: "Alt+R" },
  { valor: "reta", icone: "⟋", atalho: "Alt+E" },
  { valor: "linha", icone: "—", atalho: "Alt+H" },
  { valor: "raioH", icone: "→", atalho: "Alt+J" },
  { valor: "vertical", icone: "│", atalho: "Alt+V" },
  { valor: "canal", icone: "⫽", atalho: "Alt+C" },
  { valor: "zona", icone: "▭", atalho: "Alt+Z" },
  { valor: "retangulo", icone: "▢", atalho: "Alt+X" },
  { valor: "fib", icone: "Fib", atalho: "Alt+F" },
  { valor: "texto", icone: "T", atalho: "Alt+N" },
  { valor: "regua", icone: "↔", atalho: "Alt+M" },
  { valor: "long", icone: "L", atalho: "Alt+L" },
  { valor: "short", icone: "S", atalho: "Alt+S" },
];

function rotulosIndicadores(c: ConfigIndicadores): { chave: keyof IndicadoresGrafico; rotulo: string; termo: TermoGlossario; painel?: boolean }[] {
  return [
    { chave: "ema", rotulo: `EMA ${c.emaRapida} / ${c.emaLenta}`, termo: "ema" },
    { chave: "bollinger", rotulo: `Bollinger (${c.bbPeriodo}, ${String(c.bbDesvios).replace(".", ",")})`, termo: "bollinger" },
    { chave: "vwap", rotulo: "VWAP", termo: "vwap" },
    { chave: "rsi", rotulo: `RSI (${c.rsiPeriodo})`, termo: "rsi", painel: true },
    { chave: "macd", rotulo: `MACD (${c.macdRapida}, ${c.macdLenta}, ${c.macdSinal})`, termo: "macd", painel: true },
  ];
}

const grupo = "flex items-center rounded-md border border-borda bg-fundo p-0.5";
const item = (ativo: boolean) =>
  `rounded px-2 py-1 text-[12px] font-medium transition-colors ${ativo ? "bg-painel-2 text-texto" : "text-apagado hover:text-suave"}`;

export function BarraFerramentas({
  tempo,
  aoMudarTempo,
  ferramenta,
  aoMudarFerramenta,
  indicadores,
  aoMudarIndicador,
  avancado,
  desenhos,
  aoRemoverDesenho,
  aoLimparDesenhos,
  som,
  aoMudarSom,
  config = CONFIG_PADRAO,
  aoConfigurarIndicadores,
  aoAbrirIndicadores,
  ima = false,
  aoMudarIma,
  podeDesfazer = false,
  podeRefazer = false,
  aoDesfazer,
  aoRefazer,
  semDesenho = false,
  camadas,
  aoAlternarCamada,
  temCamadas = true,
  tipo = "velas",
  aoMudarTipo,
  log = false,
  porcentagem = false,
  aoMudarEscala,
  aoCapturar,
  aoTelaCheia,
  painelDireito = true,
  aoAlternarPainel,
  docaAberta = true,
  aoAlternarDoca,
}: {
  tempo: TempoGrafico;
  aoMudarTempo: (t: TempoGrafico) => void;
  ferramenta: Ferramenta;
  aoMudarFerramenta: (f: Ferramenta) => void;
  indicadores: IndicadoresGrafico;
  aoMudarIndicador: (chave: keyof IndicadoresGrafico, valor: boolean) => void;
  avancado: boolean;
  desenhos: Desenho[];
  aoRemoverDesenho: (id: string) => void;
  aoLimparDesenhos: () => void;
  som: boolean;
  aoMudarSom: (v: boolean) => void;
  config?: ConfigIndicadores;
  aoConfigurarIndicadores?: () => void;
  /** Abre a janela "Indicadores" (busca, categorias, várias instâncias). */
  aoAbrirIndicadores?: () => void;
  ima?: boolean;
  aoMudarIma?: (v: boolean) => void;
  podeDesfazer?: boolean;
  podeRefazer?: boolean;
  aoDesfazer?: () => void;
  aoRefazer?: () => void;
  /** HUD: as ferramentas de desenho ficam na barra vertical, não aqui. */
  semDesenho?: boolean;
  /** HUD: camadas da análise (zonas, estrutura, pivôs, regimes) com liga/desliga. */
  camadas?: VisibilidadeCamadas;
  aoAlternarCamada?: (id: CamadaId) => void;
  /** A análise atual traz `camadas`? Sem elas, o menu avisa em vez de oferecer chaves inúteis. */
  temCamadas?: boolean;
  tipo?: TipoGrafico;
  aoMudarTipo?: (t: TipoGrafico) => void;
  log?: boolean;
  porcentagem?: boolean;
  aoMudarEscala?: (e: { log: boolean; porcentagem: boolean }) => void;
  aoCapturar?: () => void;
  aoTelaCheia?: () => void;
  painelDireito?: boolean;
  aoAlternarPainel?: () => void;
  docaAberta?: boolean;
  aoAlternarDoca?: () => void;
}) {
  return (
    <div className="flex flex-wrap items-center gap-2 border-b border-borda px-2 py-1.5" role="toolbar" aria-label="Ferramentas do gráfico">
      <div className={grupo} role="group" aria-label="Tempo gráfico">
        {TEMPOS_GRAFICOS.map((t) => (
          <button key={t} type="button" aria-pressed={tempo === t} onClick={() => aoMudarTempo(t)} className={`num ${item(tempo === t)}`}>
            {t}
          </button>
        ))}
      </div>

      {!semDesenho && (<>
      <div className={grupo} role="group" aria-label="Ferramentas de desenho">
        {FERRAMENTAS.map((f) => (
          <button
            key={f.valor}
            type="button"
            aria-pressed={ferramenta === f.valor}
            onClick={() => aoMudarFerramenta(f.valor)}
            title={f.atalho ? `${nomeFerramenta(f.valor)} (${f.atalho})` : nomeFerramenta(f.valor)}
            className={item(ferramenta === f.valor)}
          >
            <span aria-hidden="true">{f.icone}</span>
            <span className="sr-only">{nomeFerramenta(f.valor)}</span>
          </button>
        ))}
      </div>

      {(aoDesfazer || aoMudarIma) && (
        <div className={grupo} role="group" aria-label="Edição">
          {aoDesfazer && (
            <button type="button" onClick={aoDesfazer} disabled={!podeDesfazer} title="Desfazer (Ctrl+Z)" aria-label="Desfazer" className={`${item(false)} disabled:opacity-40`}>
              ↶
            </button>
          )}
          {aoRefazer && (
            <button type="button" onClick={aoRefazer} disabled={!podeRefazer} title="Refazer (Ctrl+Y)" aria-label="Refazer" className={`${item(false)} disabled:opacity-40`}>
              ↷
            </button>
          )}
          {aoMudarIma && (
            <button type="button" aria-pressed={ima} onClick={() => aoMudarIma(!ima)} title="Ímã: o cursor gruda no OHLC da barra" aria-label="Ímã" className={item(ima)}>
              ⌖
            </button>
          )}
        </div>
      )}

      </>)}

      {aoMudarTipo && (
        <div className={grupo} role="group" aria-label="Tipo de gráfico">
          {([["velas", "Velas"], ["vazadas", "Vazadas"]] as const).map(([v, r]) => (
            <button key={v} type="button" aria-pressed={tipo === v} onClick={() => aoMudarTipo(v)} className={item(tipo === v)}>
              {r}
            </button>
          ))}
        </div>
      )}

      {aoAbrirIndicadores && (
        <button type="button" onClick={aoAbrirIndicadores} aria-label="Abrir indicadores" className="rounded-md border border-borda bg-fundo px-2.5 py-1.5 text-[12px] font-medium text-suave hover:text-texto">
          + Indicadores
        </button>
      )}
      <details className="relative">
        <summary className={`${grupo} cursor-pointer list-none px-2.5 py-1 text-[12px] font-medium text-suave hover:text-texto`}>
          Indicadores
        </summary>
        <div className="absolute top-full left-0 z-40 mt-1 w-60 rounded-md border border-borda-forte bg-painel-2 p-2 shadow-2xl shadow-black/60">
          {rotulosIndicadores(config).map((i) => {
            // VWAP é ancorado em 00:00 UTC: em barras de 1 dia ou mais não tem significado.
            const bloqueado = (i.painel && !avancado) || (i.chave === "vwap" && TEMPOS_DIARIOS.includes(tempo));
            return (
              <label key={i.chave} className={`flex items-center gap-2 rounded px-2 py-1.5 text-[12px] ${bloqueado ? "text-apagado" : "text-suave hover:bg-painel"}`}>
                <input
                  type="checkbox"
                  checked={indicadores[i.chave] && !bloqueado}
                  disabled={bloqueado}
                  onChange={(e) => aoMudarIndicador(i.chave, e.target.checked)}
                  className="accent-[var(--color-ouro)]"
                />
                <span className="flex-1">{i.rotulo}</span>
                <Dica termo={i.termo} />
              </label>
            );
          })}
          {camadas && aoAlternarCamada && (
            <fieldset className="mt-1 border-t border-borda pt-1">
              <legend className="px-2 text-[10px] font-semibold text-apagado">Camadas da análise</legend>
              {(Object.keys(ROTULOS_CAMADAS) as CamadaId[]).map((id) => (
                <label key={id} className="flex items-center gap-2 rounded px-2 py-1.5 text-[12px] text-suave hover:bg-painel">
                  <input type="checkbox" checked={camadas[id]} onChange={() => aoAlternarCamada(id)} className="accent-[var(--color-ouro)]" />
                  <span className="flex-1">{ROTULOS_CAMADAS[id]}</span>
                </label>
              ))}
              {!temCamadas && <p className="px-2 pb-1 text-[11px] text-apagado">A análise atual ainda não trouxe as camadas.</p>}
            </fieldset>
          )}
          {!avancado && <p className="px-2 pt-1 text-[11px] text-apagado">RSI e MACD ficam disponíveis no modo Avançado.</p>}
          <p className="px-2 pt-1 text-[11px] text-apagado">VWAP diário, reiniciado às 00:00 UTC (21:00 em Brasília); só em tempos intradiários.</p>
          {aoConfigurarIndicadores && (
            <button type="button" onClick={aoConfigurarIndicadores} className="mt-1 w-full rounded px-2 py-1.5 text-left text-[12px] text-ouro hover:bg-painel">
              Configurar períodos e cores…
            </button>
          )}
        </div>
      </details>

      <details className="relative">
        <summary className={`${grupo} cursor-pointer list-none px-2.5 py-1 text-[12px] font-medium text-suave hover:text-texto`}>
          Desenhos <span className="num ml-1 text-apagado">{desenhos.length}</span>
        </summary>
        <div className="absolute top-full left-0 z-40 mt-1 w-64 rounded-md border border-borda-forte bg-painel-2 p-2 shadow-2xl shadow-black/60">
          {desenhos.length === 0 ? (
            <p className="px-2 py-1.5 text-[11px] text-apagado">
              Escolha uma ferramenta e clique no gráfico. Com o cursor, clique num desenho para selecionar, arraste
              para mover e use Delete para apagar. Os desenhos ficam salvos por ativo.
            </p>
          ) : (
            <ul>
              {desenhos.map((d) => (
                <li key={d.id} className="flex items-center justify-between gap-2 rounded px-2 py-1 text-[12px] text-suave">
                  <span className="num">{descreverDesenho(d)}</span>
                  <button type="button" onClick={() => aoRemoverDesenho(d.id)} className="text-apagado hover:text-baixa" aria-label={`Remover ${descreverDesenho(d)}`}>
                    ✕
                  </button>
                </li>
              ))}
              <li className="mt-1 border-t border-borda pt-1">
                <button type="button" onClick={aoLimparDesenhos} className="w-full rounded px-2 py-1 text-left text-[12px] text-baixa hover:bg-painel">
                  Remover todos
                </button>
              </li>
            </ul>
          )}
        </div>
      </details>

      {(aoAlternarPainel || aoAlternarDoca) && (
        <details className="relative">
          <summary className={`${grupo} cursor-pointer list-none px-2.5 py-1 text-[12px] font-medium text-suave hover:text-texto`}>Layout</summary>
          <div className="absolute top-full left-0 z-40 mt-1 w-56 rounded-md border border-borda-forte bg-painel-2 p-2 shadow-2xl shadow-black/60">
            {aoAlternarPainel && (
              <label className="flex items-center gap-2 rounded px-2 py-1.5 text-[12px] text-suave hover:bg-painel">
                <input type="checkbox" checked={painelDireito} onChange={aoAlternarPainel} className="accent-[var(--color-ouro)]" />
                Painel direito (B)
              </label>
            )}
            {aoAlternarDoca && (
              <label className="flex items-center gap-2 rounded px-2 py-1.5 text-[12px] text-suave hover:bg-painel">
                <input type="checkbox" checked={docaAberta} onChange={aoAlternarDoca} className="accent-[var(--color-ouro)]" />
                Painéis inferiores (D)
              </label>
            )}
          </div>
        </details>
      )}

      {aoMudarEscala && (
        <div className={grupo} role="group" aria-label="Escala de preço">
          <button type="button" aria-pressed={log} onClick={() => aoMudarEscala({ log: !log, porcentagem: false })} title="Escala logarítmica" className={item(log)}>
            Log
          </button>
          <button type="button" aria-pressed={porcentagem} onClick={() => aoMudarEscala({ log: false, porcentagem: !porcentagem })} title="Escala em porcentagem" className={item(porcentagem)}>
            %
          </button>
        </div>
      )}
      {aoCapturar && (
        <button type="button" onClick={aoCapturar} aria-label="Captura de tela do gráfico" title="Baixar imagem do gráfico" className={`${item(false)} flex items-center`}>
          <Icone nome="camera" />
        </button>
      )}
      {aoTelaCheia && (
        <button type="button" onClick={aoTelaCheia} aria-label="Tela cheia" title="Tela cheia (F)" className={`${item(false)} flex items-center`}>
          <Icone nome="tela" />
        </button>
      )}

      <button
        type="button"
        aria-pressed={som}
        onClick={() => aoMudarSom(!som)}
        className={`ml-auto ${grupo} px-2.5 py-1 text-[12px] font-medium ${som ? "text-ouro" : "text-apagado hover:text-suave"}`}
        title="Alerta sonoro quando surgir um sinal"
        aria-label="Alerta sonoro"
      >
        <span className={`mr-1.5 inline-block size-1.5 rounded-full ${som ? "bg-ouro" : "bg-apagado"}`} aria-hidden="true" />
        Som
      </button>
    </div>
  );
}
