"use client";

import type { AmplitudeProximoCandle, AmplitudeTempo, Analise, Condicao, EstadoCondicao, ItemChecklist, Leitura, NivelReferencia, SinalValidado, TempoRegua } from "@/lib/api/tipos";
import { formatarHora, formatarNumero, formatarPreco } from "@/lib/formato";
import { Icone } from "@/components/hud/Icone";

/**
 * Leitura da IA em semáforo de condição. Este arquivo só EXIBE o que a API devolve em
 * `Leitura.condicao` (estado, motivo, checklist, níveis): nenhuma regra de mercado mora aqui.
 * Nada de probabilidade, taxa de acerto ou ordem de entrada. Dado ausente aparece como "sem dados".
 */
export const SEM_DADOS = "sem dados";
export const AVISO_LEITURA = "Leitura descritiva — não é sinal";

type Visual = { cor: string; borda: string; fundo: string; ponto: string };

const VISUAL: Record<EstadoCondicao, Visual> = {
  condicao_de_alta: { cor: "text-alta", borda: "border-alta/55", fundo: "bg-alta/[0.07]", ponto: "bg-alta" },
  condicao_de_baixa: { cor: "text-baixa", borda: "border-baixa/55", fundo: "bg-baixa/[0.07]", ponto: "bg-baixa" },
  esperar: { cor: "text-alerta", borda: "border-alerta/45", fundo: "bg-alerta/[0.06]", ponto: "bg-alerta" },
  sem_condicao: { cor: "text-suave", borda: "border-borda-forte", fundo: "bg-painel-2", ponto: "bg-neutro" },
};

/** Cor nunca vem sozinha: cada estado tem ícone e palavra. */
function IconeEstado({ estado }: { estado: EstadoCondicao }) {
  const caminho =
    estado === "condicao_de_alta"
      ? "M7 17L17 7M9 7h8v8"
      : estado === "condicao_de_baixa"
        ? "M7 7l10 10M17 9v8H9"
        : estado === "esperar"
          ? "M9 6v12M15 6v12"
          : "M5 12h14";
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={caminho} />
    </svg>
  );
}

const DIRECAO: Record<TempoRegua["direcao"], { texto: string; caminho: string; cor: string }> = {
  alta: { texto: "alta", caminho: "M7 17L17 7M9 7h8v8", cor: "text-alta border-alta/40 bg-alta/10" },
  baixa: { texto: "baixa", caminho: "M7 7l10 10M17 9v8H9", cor: "text-baixa border-baixa/40 bg-baixa/10" },
  lateral: { texto: "lateral", caminho: "M5 12h14", cor: "text-suave border-borda bg-painel-2" },
  sem_dados: { texto: SEM_DADOS, caminho: "M7 12h2M11 12h2M15 12h2", cor: "text-apagado border-dashed border-borda-forte" },
};

function Regua({ regua }: { regua: TempoRegua[] }) {
  return (
    <div className="flex flex-col gap-1" data-testid="regua-tempos">
      <div className="flex justify-between text-[10px] font-semibold text-apagado">
        <span>Curto prazo</span>
        <span className="text-suave">Contexto maior · pesa mais</span>
      </div>
      <ul className="flex items-end gap-1" aria-label="Direção por tempo gráfico">
        {regua.map((t) => {
          const d = DIRECAO[t.direcao];
          const maior = t.peso === "maior";
          return (
            <li
              key={t.tempo}
              data-testid={`regua-${t.tempo}`}
              data-peso={t.peso}
              className={`flex flex-col items-center rounded border text-center ${d.cor} ${
                maior ? "flex-[1.6] gap-0.5 border-[1.5px] py-2 font-bold" : "flex-1 gap-0.5 py-1"
              }`}
            >
              <span className={`num ${maior ? "text-[13px]" : "text-[10px]"} font-semibold`}>{t.tempo}</span>
              <svg width={maior ? 18 : 12} height={maior ? 18 : 12} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d={d.caminho} />
              </svg>
              <span className={maior ? "text-[11px] font-bold" : "text-[9px] font-semibold"}>{d.texto}</span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function BarraPreco({ condicao, preco }: { condicao: Condicao; preco: string | number }) {
  const f = condicao.faixa_preco;
  if (!f || f.suporte_pct === null || f.resistencia_pct === null) {
    return (
      <p className="text-[11px] text-apagado" data-testid="barra-preco-sem-dados">
        Faixa entre suporte e resistência: {SEM_DADOS}
      </p>
    );
  }
  const largura = f.resistencia_pct - f.suporte_pct;
  const rotuloSituacao = f.situacao === "acima" ? "acima da resistência" : f.situacao === "abaixo" ? "abaixo do suporte" : null;
  return (
    <div className="flex flex-col gap-1" data-testid="barra-preco">
      <div className="relative h-[18px]" aria-hidden="true">
        <span className="num absolute top-0 -translate-x-1/2 text-[10px] font-bold whitespace-nowrap text-texto" style={{ left: `${f.preco_pct}%` }}>
          {formatarPreco(preco)}
        </span>
      </div>
      <div
        className="relative h-2 rounded bg-borda"
        role="img"
        aria-label={`Preço ${formatarPreco(preco)} ${rotuloSituacao ?? "dentro da faixa"} entre suporte ${formatarPreco(f.suporte)} e resistência ${formatarPreco(f.resistencia)}`}
      >
        <div className="absolute inset-y-0 bg-borda-forte" style={{ left: `${f.suporte_pct}%`, width: `${largura}%` }} />
        <div className="absolute -top-[3px] h-3.5 w-0.5 bg-alta" style={{ left: `${f.suporte_pct}%` }} />
        <div className="absolute -top-[3px] h-3.5 w-0.5 bg-baixa" style={{ left: `${f.resistencia_pct}%` }} />
        <div className="absolute -top-[5px] h-[18px] w-[3px] -translate-x-px rounded bg-texto" style={{ left: `${f.preco_pct}%` }} />
      </div>
      <div className="flex justify-between text-[10px] text-apagado">
        <span>
          <b className="text-alta">S</b> <span className="num text-suave">{formatarPreco(f.suporte)}</span>
          {f.suporte_toques !== null && ` · ${f.suporte_toques} ${f.suporte_toques === 1 ? "toque" : "toques"}`}
        </span>
        <span>
          <b className="text-baixa">R</b> <span className="num text-suave">{formatarPreco(f.resistencia)}</span>
          {f.resistencia_toques !== null && ` · ${f.resistencia_toques} ${f.resistencia_toques === 1 ? "toque" : "toques"}`}
        </span>
      </div>
      {rotuloSituacao && <p className="text-[10px] text-apagado">Preço {rotuloSituacao}.</p>}
    </div>
  );
}

function faixaDePrecos(n: NivelReferencia): string {
  return n.ate === null ? formatarPreco(n.de) : `${formatarPreco(n.de)} – ${formatarPreco(n.ate)}`;
}

function LinhaNivel({ nivel }: { nivel: NivelReferencia }) {
  const cor = nivel.papel === "invalidacao" ? "text-baixa" : nivel.papel === "confirmacao" ? "text-alta" : "text-texto";
  return (
    <li data-testid={`nivel-${nivel.papel}`} className="flex flex-col gap-0.5 border-t border-borda py-1.5 first:border-t-0">
      <div className="flex items-baseline justify-between gap-2">
        <span className="text-[11px] font-semibold text-suave">{nivel.rotulo}</span>
        <span className={`num text-[12px] font-bold ${cor}`}>{faixaDePrecos(nivel)}</span>
      </div>
      <p className="text-[11px] leading-snug text-suave">{nivel.texto}</p>
      <p className="text-[10px] text-apagado">
        {nivel.origem}
        {nivel.toques !== null && ` · ${nivel.toques} ${nivel.toques === 1 ? "toque" : "toques"}`} · a{" "}
        <span className="num text-suave">{formatarPreco(nivel.distancia)}</span> do preço (
        {nivel.distancia_atr === null ? `ATR: ${SEM_DADOS}` : <span className="num text-suave">{formatarNumero(nivel.distancia_atr, 2)} ATR</span>}) ·{" "}
        {nivel.rompido_ha_min === null ? `último toque: ${SEM_DADOS}` : `rompido há ${nivel.rompido_ha_min} min`}
      </p>
    </li>
  );
}

function NiveisDeReferencia({ condicao }: { condicao: Condicao }) {
  const n = condicao.niveis;
  return (
    <div className="rounded-md border border-borda bg-painel-2 px-2.5 py-2" data-testid="niveis-referencia">
      <p className="text-[10px] font-semibold text-apagado">Níveis de referência</p>
      {n.sem_dados || n.itens.length === 0 ? (
        <p className="mt-1 text-[12px] text-apagado" data-testid="niveis-sem-dados">
          {SEM_DADOS}
        </p>
      ) : (
        <ul className="mt-1">
          {n.itens.map((i) => (
            <LinhaNivel key={i.papel} nivel={i} />
          ))}
        </ul>
      )}
      <p className="mt-1 text-[10px] text-apagado" data-testid="niveis-aviso">
        {n.aviso}
      </p>
    </div>
  );
}

function Item({ item }: { item: ItemChecklist }) {
  const base = "flex items-center gap-1 rounded-full px-2 py-[3px] text-[11px] font-semibold";
  if (item.ok === true) {
    return (
      <li data-testid={`checklist-${item.id}`} data-ok="sim" className={`${base} bg-alta/10 text-alta`}>
        <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M5 12l5 5 9-10" />
        </svg>
        <span className="sr-only">Cumprido: </span>
        {item.rotulo}
      </li>
    );
  }
  const semDados = item.ok === null;
  return (
    <li data-testid={`checklist-${item.id}`} data-ok={semDados ? "sem-dados" : "nao"} className={`${base} border border-dashed border-borda-forte text-suave`}>
      <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" aria-hidden="true">
        <path d={semDados ? "M8 12h8" : "M7 7l10 10M17 7L7 17"} />
      </svg>
      <span className="sr-only">{semDados ? "Sem dados: " : "Não cumprido: "}</span>
      {item.rotulo}
      {semDados && <span className="font-normal"> ({SEM_DADOS})</span>}
    </li>
  );
}

function usd(v: number): string {
  return formatarNumero(v, v >= 10 ? 0 : v >= 1 ? 1 : 2);
}

function LinhaAmplitude({ item }: { item: AmplitudeTempo }) {
  const c = item.cobertura;
  return (
    <li data-testid={`amplitude-${item.tempo}`} data-calibrado={String(c.calibrado)} data-regime={item.regime} className="flex flex-col gap-0.5 border-t border-borda py-1.5 first:border-t-0">
      <p className="text-[12px] leading-snug font-semibold text-texto">{item.texto}</p>
      <p className="text-[10px] text-apagado">
        Intervalo de 50%: US$ <span className="num text-suave">{usd(item.amplitude.q25)}–{usd(item.amplitude.q75)}</span> · de 80%: US${" "}
        <span className="num text-suave">{usd(item.amplitude.q10)}–{usd(item.amplitude.q90)}</span> · faixa máx−mín esperada: US${" "}
        <span className="num text-suave">{usd(item.faixa.q50)}</span>
      </p>
    </li>
  );
}

/** Amplitude esperada do próximo candle (só magnitude): texto, intervalos e calibração vêm da API. */
function ProximoCandle({ amplitude }: { amplitude: AmplitudeProximoCandle | null | undefined }) {
  return (
    <div className="rounded-md border border-borda bg-painel-2 px-2.5 py-2" data-testid="amplitude-proximo-candle">
      <p className="text-[10px] font-semibold text-apagado">Próximo candle · só a magnitude</p>
      {!amplitude || amplitude.itens.length === 0 ? (
        <p className="mt-1 text-[12px] text-apagado" data-testid="amplitude-sem-dados">
          {SEM_DADOS}
        </p>
      ) : (
        <>
          <ul className="mt-1">
            {amplitude.itens.map((i) => (
              <LinhaAmplitude key={i.tempo} item={i} />
            ))}
          </ul>
          <p className="mt-1 text-[10px] text-apagado" data-testid="amplitude-aviso">
            {amplitude.aviso}
          </p>
        </>
      )}
    </div>
  );
}

/** Cartão fixo no topo do painel direito. */
export function CartaoCondicao({ analise }: { analise: Analise }) {
  const condicao = analise.leitura?.condicao ?? null;
  const hora = `${formatarHora(analise.t).slice(0, 5)}–${formatarHora(analise.t + 60_000).slice(0, 5)}`;
  if (!condicao) {
    return (
      <div className="sticky top-0 z-10 border-b border-borda bg-painel p-3 shadow-[0_6px_14px_rgba(0,0,0,0.25)]" data-testid="cartao-condicao">
        <div className="rounded-[10px] border border-borda-forte bg-painel-2 p-3">
          <p className="text-[13px] font-semibold text-suave" data-testid="condicao-estado">
            Condição: {SEM_DADOS}
          </p>
          <p className="mt-2 flex items-center gap-1 text-[10px] text-apagado" data-testid="condicao-aviso">
            {AVISO_LEITURA}
          </p>
        </div>
      </div>
    );
  }
  const v = VISUAL[condicao.estado];
  return (
    <div
      className="sticky top-0 z-10 max-h-[78dvh] overflow-y-auto border-b border-borda bg-painel p-3 shadow-[0_6px_14px_rgba(0,0,0,0.25)]"
      data-testid="cartao-condicao"
      data-estado={condicao.estado}
      aria-label="Leitura da IA"
      role="region"
    >
      <div className={`flex flex-col gap-2.5 rounded-[10px] border p-3 ${v.borda} ${v.fundo}`}>
        <div className="flex items-baseline justify-between">
          <span className="num text-[13px] font-semibold text-texto">{formatarPreco(analise.preco)}</span>
          <span className="text-[10px] text-apagado">
            Último minuto fechado · <span className="num" data-testid="minuto-analise">{hora}</span>
          </span>
        </div>

        <div className="flex items-center gap-2.5">
          <span className={`flex size-[34px] shrink-0 items-center justify-center rounded-full border-[1.5px] ${v.cor} ${v.borda}`}>
            <IconeEstado estado={condicao.estado} />
          </span>
          <div className="flex flex-col">
            <h3 className={`m-0 text-[20px] leading-tight font-extrabold ${v.cor}`} data-testid="condicao-estado">
              {condicao.rotulo}
            </h3>
            <p className="text-[12px] font-semibold text-suave" data-testid="condicao-subtitulo">
              {condicao.subtitulo}
            </p>
          </div>
        </div>

        <p className="text-[12px] leading-normal text-suave" data-testid="condicao-motivo">
          {condicao.motivo}
        </p>

        <div className="rounded-md border border-borda bg-painel-2 px-2.5 py-2">
          <p className="text-[10px] font-semibold text-apagado">O que esperar</p>
          <p className="text-[12px] leading-snug font-semibold text-texto" data-testid="condicao-esperar">
            {condicao.o_que_esperar}
          </p>
        </div>

        <BarraPreco condicao={condicao} preco={analise.preco} />
        <NiveisDeReferencia condicao={condicao} />
        <ProximoCandle amplitude={analise.amplitude} />
        <Regua regua={condicao.regua} />

        <div className="flex items-center justify-between border-t border-borda pt-2 text-[11px]" data-testid="condicao-expiracao">
          <span className="text-apagado">Para expiração de {condicao.expiracao.faixa}</span>
          <span className={`flex items-center gap-1.5 font-bold ${VISUAL[condicao.expiracao.estado].cor}`}>
            <span className={`inline-block size-[7px] rounded-full ${VISUAL[condicao.expiracao.estado].ponto}`} aria-hidden="true" />
            {condicao.expiracao.texto}
          </span>
        </div>

        <div className="flex flex-col gap-1.5">
          <p className="text-[10px] font-semibold text-apagado" data-testid="checklist-titulo">
            O que falta para uma condição clara{condicao.falta.length === 0 ? ": nada" : ""}
          </p>
          <ul className="flex flex-wrap gap-1.5" data-testid="checklist">
            {condicao.checklist.map((i) => (
              <Item key={i.id} item={i} />
            ))}
          </ul>
        </div>

        <p className="text-[11px] leading-snug text-suave" data-testid="condicao-nota">
          {condicao.nota}
        </p>
        <p className="flex items-center gap-1 text-[10px] text-apagado" data-testid="condicao-aviso">
          <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
            <circle cx="12" cy="12" r="9" />
            <path d="M12 11v6M12 7.5v.5" />
          </svg>
          {condicao.aviso}
        </p>
      </div>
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
const ROTULO_CONFIANCA: Record<Leitura["nivel_de_confianca_da_leitura"], string> = { baixa: "baixa", media: "média", alta: "alta" };
const ROTULO_ALINHAMENTO: Record<NonNullable<Leitura["alinhamento"]>, string> = { a_favor: "a favor", contra: "contra", neutro: "neutro" };

function ColunaPontos({ titulo, pontos, id }: { titulo: string; pontos: string[]; id: string }) {
  return (
    <div className="flex flex-col gap-1.5 rounded-md border border-borda bg-painel-2 px-2.5 py-2" data-testid={`leitura-${id}-caixa`}>
      <div className="flex items-baseline justify-between">
        <span className="text-[11px] font-semibold text-apagado">{titulo}</span>
        <span className="num text-[18px] font-bold text-texto" data-testid={`leitura-${id}-contagem`}>
          {pontos.length}
        </span>
      </div>
      <ul className="flex flex-col gap-0.5 text-[11px] leading-snug text-suave" data-testid={`leitura-${id}`}>
        {pontos.length === 0 ? <li className="text-apagado">—</li> : pontos.map((p) => <li key={p}>{p}</li>)}
      </ul>
    </div>
  );
}

/** Viés, contexto, concordância e as listas A favor / Contra, com contagem. */
export function LeituraIA({ leitura }: { leitura: Leitura }) {
  return (
    <section className="flex flex-col gap-2 border-b border-borda p-3.5" aria-label="A favor e contra" data-testid="leitura-ia">
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="rounded-full bg-painel-2 px-2.5 py-[3px] text-[11px] font-semibold text-texto" data-testid="leitura-vies">
          {ROTULO_VIES[leitura.vies]}
          {leitura.vies !== "neutro" ? ` ${leitura.forca}` : ""}
        </span>
        <span className="rounded-full bg-acento-fundo px-2.5 py-[3px] text-[11px] font-semibold text-acento" data-testid="leitura-contexto">
          {ROTULO_CONTEXTO[leitura.contexto]}
        </span>
      </div>
      {leitura.alinhamento && (
        <p className="text-[11px] text-apagado" data-testid="leitura-alinhamento">
          Tendência maior (4h/1D): {ROTULO_ALINHAMENTO[leitura.alinhamento]}
          {leitura.contra_tendencia_maior ? " — leitura contra a tendência maior" : ""}
        </p>
      )}
      <p className="text-[11px] text-apagado" data-testid="leitura-confianca">
        Concordância dos sinais: <span className="font-semibold text-suave">{ROTULO_CONFIANCA[leitura.nivel_de_confianca_da_leitura]}</span> ({leitura.sinais_concordantes} de{" "}
        {leitura.sinais_considerados}). Não é probabilidade de acerto.
      </p>
      <div className="grid grid-cols-2 gap-2">
        <ColunaPontos titulo="A favor" pontos={leitura.pontos_a_favor} id="a-favor" />
        <ColunaPontos titulo="Contra" pontos={leitura.pontos_contra} id="contra" />
      </div>
    </section>
  );
}

/** Bloco trancado: o estado vem do backend (`Analise.sinal_validado`), nunca de um valor fixo. */
export function SinalValidadoBloco({ sinal }: { sinal: SinalValidado | null | undefined }) {
  const aprovada = sinal?.aprovada === true;
  const texto = !sinal
    ? SEM_DADOS
    : aprovada
      ? `${sinal.estrategias.length === 1 ? "1 estratégia aprovada" : `${sinal.estrategias.length} estratégias aprovadas`}: veja os sinais por expiração`
      : "Nenhuma estratégia aprovada ainda";
  return (
    <section className="border-b border-borda px-3.5 py-3" aria-label="Sinal validado" data-testid="sinal-validado" data-aprovada={sinal ? String(aprovada) : "sem-dados"}>
      <div className="flex items-center gap-2.5 rounded-lg border border-dashed border-borda-forte bg-fundo px-3 py-2.5">
        <span className="flex size-7 shrink-0 items-center justify-center rounded-md bg-painel-2 text-apagado">
          <Icone nome={aprovada ? "cadeadoAberto" : "cadeado"} tamanho={14} />
        </span>
        <div className="flex flex-col">
          <span className="text-[12px] font-bold text-suave">Sinal validado</span>
          <span className="text-[11px] text-apagado" data-testid="sinal-validado-texto">
            {texto}
          </span>
        </div>
      </div>
    </section>
  );
}

function LinhaDetalhe({ nome, texto }: { nome: string; texto: string }) {
  return (
    <p className="text-[11px] leading-normal text-suave">
      <b className="text-texto">{nome}:</b> {texto}
    </p>
  );
}

/** Conteúdo da seção "Detalhes" (recolhida): regiões, estrutura, volume e fluxo, pullback. */
export function DetalhesLeitura({ condicao }: { condicao: Condicao | null | undefined }) {
  if (!condicao) return <p className="text-[12px] text-apagado">Detalhes: {SEM_DADOS}</p>;
  const d = condicao.detalhes;
  return (
    <div className="flex flex-col gap-1.5" data-testid="detalhes-leitura">
      <LinhaDetalhe nome="Regiões" texto={d.regioes} />
      <LinhaDetalhe nome="Estrutura" texto={d.estrutura} />
      <LinhaDetalhe nome="Volume e fluxo" texto={d.volume_fluxo} />
      <LinhaDetalhe nome="Pullback" texto={d.pullback} />
    </div>
  );
}
