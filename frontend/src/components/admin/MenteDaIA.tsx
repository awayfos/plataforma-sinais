"use client";

import { useSyncExternalStore } from "react";
import { api } from "@/lib/api/endpoints";
import type { OperacaoIA, PensamentoIA } from "@/lib/api/tipos";
import { formatarHora, formatarPercentual, formatarPreco } from "@/lib/formato";
import { assinarPrecos, lerPreco } from "@/lib/precos";
import { agoraServidor } from "@/lib/relogio";
import { useAgora } from "@/lib/useAgora";
import { useDados } from "@/lib/useDados";
import { CanalPreco } from "@/components/terminal/PrecoAoVivo";
import { Carregando, ErroEstado, Vazio } from "@/components/ui/Estado";
import { painel, tabela, tituloPainel } from "@/components/ui/estilos";

const nenhum = () => undefined;

/** Distância (em preço, no sentido da operação) do preço ao vivo ao de entrada: + a favor, − contra. */
export function distanciaAEntrada(op: Pick<OperacaoIA, "direcao" | "preco_entrada_tick" | "preco_referencia">, atual: number | null): number | null {
  const entrada = Number(op.preco_entrada_tick ?? op.preco_referencia);
  if (atual === null || !Number.isFinite(entrada)) return null;
  return (atual - entrada) * op.direcao;
}

function contagem(ms: number): string {
  if (ms <= 0) return "vencida";
  const s = Math.ceil(ms / 1000);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

function LinhaOperacao({ op, agora }: { op: OperacaoIA; agora: number }) {
  const p = useSyncExternalStore(assinarPrecos, () => lerPreco(op.simbolo), nenhum);
  const dist = op.resultado ? null : distanciaAEntrada(op, p ? Number(p.preco) : null);
  return (
    <tr data-testid="ia-operacao" className={tabela.linha}>
      <td className={tabela.td}>{formatarHora(op.decisao_t).slice(0, 5)}</td>
      <td className={tabela.td}>{op.simbolo}</td>
      <td className={tabela.td}>{op.direcao > 0 ? "compra (papel)" : "venda (papel)"}</td>
      <td className={tabela.td}>{op.expiracao}</td>
      <td className={`${tabela.td} num`}>{op.preco_entrada_tick ? formatarPreco(op.preco_entrada_tick) : "aguardando tick"}</td>
      <td className={`${tabela.td} num`}>{op.resultado ? "—" : contagem(op.vencimento_t - agora)}</td>
      <td className={`${tabela.td} num`} data-testid="ia-distancia">
        {dist === null ? "—" : `${dist >= 0 ? "+" : ""}${formatarPreco(dist)}`}
      </td>
      <td className={`${tabela.td} num`}>{formatarPercentual(op.p_prevista, 0)}</td>
      <td className={tabela.td}>{op.resultado ?? "aberta"}</td>
    </tr>
  );
}

function Pensamento({ p }: { p: PensamentoIA }) {
  const cor = p.decisao === "opera" ? "text-ouro" : "text-suave";
  return (
    <li className={`py-1.5 text-[13px] ${cor}`} data-testid="ia-pensamento">
      <span className="text-apagado">{p.simbolo} · </span>
      {p.texto}
      <span className="ml-2 text-[10px] text-apagado">
        pontuação {p.pontuacao.toFixed(2)} / limiar {p.limiar.toFixed(2)} · pesos v{p.pesos_versao}
      </span>
    </li>
  );
}

export function MenteDaIA() {
  const agoraMs = agoraServidor(useAgora(1000));
  const ciclo = Math.floor(agoraMs / 5000); // revalida a cada 5 s
  const feed = useDados("ia:feed", (s) => api.admin.ia.feed({ limite: 60 }, s), ciclo);
  const ops = useDados("ia:ops", (s) => api.admin.ia.operacoes({ limite: 100 }, s), ciclo);
  const est = useDados("ia:est", (s) => api.admin.ia.estatisticas(s), ciclo);
  const pesos = useDados("ia:pesos", (s) => api.admin.ia.pesos({ limite: 30 }, s), ciclo);
  const simbolos = [...new Set((ops.dados ?? []).filter((o) => !o.resultado).map((o) => o.simbolo))];
  const e = est.dados;
  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-lg font-semibold">Mente da IA</h1>
        <p className="text-[12px] text-alerta">
          Paper trading não validado: nada aqui é sinal e nada disto aparece para clientes. Horários em UTC.
        </p>
      </header>
      {simbolos.map((s) => (
        <CanalPreco key={s} simbolo={s} />
      ))}

      <section className={painel} aria-labelledby="ia-est">
        <h2 id="ia-est" className={`${tituloPainel} p-3`}>Acerto prequencial (fora da amostra)</h2>
        {est.erro && !e ? <ErroEstado mensagem={est.erro.message} /> : !e ? <Carregando linhas={2} /> : (
          <div className="space-y-2 px-3 pb-3 text-[13px]" data-testid="ia-estatisticas">
            <p>
              n = {e.n} decididas ({e.abertas} abertas, {e.empates} empates) · acerto{" "}
              <b>{e.taxa === null ? "—" : formatarPercentual(e.taxa, 1)}</b> · Wilson 95%{" "}
              {e.wilson_inf === null || e.wilson_sup === null ? "—" : `${formatarPercentual(e.wilson_inf, 1)}–${formatarPercentual(e.wilson_sup, 1)}`} ·
              equilíbrio {formatarPercentual(e.equilibrio, 2)} · Brier {e.brier === null ? "—" : e.brier.toFixed(3)}
            </p>
            <p className="text-[11px] text-apagado">{e.aviso}</p>
            <table className={tabela.raiz}>
              <thead className={tabela.cabeca}><tr><th className={tabela.th}>Razão</th><th className={tabela.th}>n</th><th className={tabela.th}>Acertos</th><th className={tabela.th}>Taxa</th></tr></thead>
              <tbody>
                {e.por_razao.map((r) => (
                  <tr key={r.razao} className={tabela.linha}><td className={tabela.td}>{r.razao}</td><td className={`${tabela.td} num`}>{r.n}</td><td className={`${tabela.td} num`}>{r.wins}</td><td className={`${tabela.td} num`}>{r.taxa === null ? "—" : formatarPercentual(r.taxa, 1)}</td></tr>
                ))}
              </tbody>
            </table>
            {e.por_combinacao.length > 0 && (
              <p className="text-[11px] text-apagado">
                Combinações (n ≥ 5): {e.por_combinacao.slice(0, 6).map((c) => `${c.razoes.join(" + ")}: ${c.wins}/${c.n}`).join(" · ")}
              </p>
            )}
          </div>
        )}
      </section>

      <section className={painel} aria-labelledby="ia-ops">
        <h2 id="ia-ops" className={`${tituloPainel} p-3`}>Operações de papel</h2>
        {ops.erro && !ops.dados ? <ErroEstado mensagem={ops.erro.message} /> : !ops.dados ? <Carregando linhas={3} /> : ops.dados.length === 0 ? <Vazio titulo="Nenhuma operação ainda" /> : (
          <table className={tabela.raiz}>
            <thead className={tabela.cabeca}><tr><th className={tabela.th}>Hora</th><th className={tabela.th}>Ativo</th><th className={tabela.th}>Lado</th><th className={tabela.th}>Exp.</th><th className={tabela.th}>Entrada (tick)</th><th className={tabela.th}>Vence em</th><th className={tabela.th}>Distância</th><th className={tabela.th}>p̂ antes</th><th className={tabela.th}>Resultado</th></tr></thead>
            <tbody>{ops.dados.map((o) => <LinhaOperacao key={o.id} op={o} agora={agoraMs} />)}</tbody>
          </table>
        )}
      </section>

      <section className={painel} aria-labelledby="ia-feed">
        <h2 id="ia-feed" className={`${tituloPainel} p-3`}>Pensamentos ao vivo</h2>
        {feed.erro && !feed.dados ? <ErroEstado mensagem={feed.erro.message} /> : !feed.dados ? <Carregando linhas={3} /> : feed.dados.length === 0 ? <Vazio titulo="A IA ainda não pensou" /> : (
          <ul className="divide-y divide-borda px-3 pb-3">{feed.dados.map((p) => <Pensamento key={`${p.simbolo}:${p.t}`} p={p} />)}</ul>
        )}
      </section>

      <section className={painel} aria-labelledby="ia-pesos">
        <h2 id="ia-pesos" className={`${tituloPainel} p-3`}>Histórico de pesos (versionado)</h2>
        {!pesos.dados ? <Carregando linhas={2} /> : (
          <ul className="space-y-1 px-3 pb-3 text-[12px]" data-testid="ia-pesos">
            {pesos.dados.map((p) => (
              <li key={p.versao}>
                <b>v{p.versao}</b> · {formatarHora(p.criado_em)} · limiar {p.limiar.toFixed(2)} · {p.motivo}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
