"use client";

import { useState } from "react";
import { reaisTexto } from "@/lib/dinheiro";
import { api } from "@/lib/api/endpoints";
import { lerReais } from "@/lib/dinheiro";
import { formatarMoeda, formatarPercentual } from "@/lib/formato";
import { AVISO_MARTINGALE, equilibrio, tamanhoPosicao, valorEsperado } from "@/lib/risco";
import { useDados } from "@/lib/useDados";
import { PreferenciasDiario } from "@/components/diario/PreferenciasDiario";
import { Carregando } from "@/components/ui/Estado";
import { campo, painel, rotulo, tituloPainel } from "@/components/ui/estilos";

function numeroPct(texto: string): number | null {
  const n = Number(texto.replace(",", "."));
  return texto.trim() && Number.isFinite(n) ? n / 100 : null;
}

export function GestaoRisco() {
  // Campos começam pelo seu diário (payout médio, taxa real, banca e risco salvos) ou vazios:
  // nunca um número de exemplo que pareça seu.
  const [editados, setEditados] = useState<Partial<Record<"payout" | "taxa" | "banca" | "risco", string>>>({});
  const [versao, setVersao] = useState(0);
  const prefs = useDados("diario:prefs", (s) => api.diario.preferencias(s), versao);
  const estado = useDados("risco", (s) => api.diario.risco(s), versao);
  const est = useDados("diario:estatisticas", (s) => api.diario.estatisticas({}, s));
  const doDiario = {
    payout: est.dados?.payout_medio != null ? String(Math.round(est.dados.payout_medio * 1000) / 10).replace(".", ",") : "",
    taxa: est.dados?.taxa != null ? String(Math.round(est.dados.taxa * 1000) / 10).replace(".", ",") : "",
    banca: reaisTexto(prefs.dados?.banca_centavos ?? null),
    risco: prefs.dados ? String(prefs.dados.risco_pct).replace(".", ",") : "",
  };
  const payout = editados.payout ?? doDiario.payout;
  const taxa = editados.taxa ?? doDiario.taxa;
  const banca = editados.banca ?? doDiario.banca;
  const risco = editados.risco ?? doDiario.risco;
  const setPayout = (v: string) => setEditados({ ...editados, payout: v });
  const setTaxa = (v: string) => setEditados({ ...editados, taxa: v });
  const setBanca = (v: string) => setEditados({ ...editados, banca: v });
  const setRisco = (v: string) => setEditados({ ...editados, risco: v });
  const riscoNum = Number(risco.replace(",", "."));

  const p = numeroPct(payout);
  const eq = p === null ? null : equilibrio(p);
  const t = numeroPct(taxa);
  const ev = p !== null && t !== null && eq !== null ? valorEsperado(t, p) : null;
  const sugerido = tamanhoPosicao(lerReais(banca) ?? 0, riscoNum);

  return (
    <main className="mx-auto w-full max-w-5xl space-y-4 px-4 py-6">
      <h1 className="text-lg font-semibold tracking-tight">Gestão de risco</h1>
      <p role="note" className="rounded-md border border-baixa/40 bg-baixa/10 px-3 py-2 text-sm text-baixa" data-testid="aviso-martingale">
        {AVISO_MARTINGALE}
      </p>

      <div className="grid gap-3 md:grid-cols-2">
        <section className={`${painel} space-y-2 p-4`} aria-labelledby="t-equilibrio">
          <h2 id="t-equilibrio" className={tituloPainel}>Equilíbrio por payout</h2>
          <div className="grid grid-cols-2 gap-2">
            <label>
              <span className={rotulo}>Payout (%)</span>
              <input aria-label="Payout (%)" className={campo} inputMode="decimal" value={payout} onChange={(e) => setPayout(e.target.value)} />
            </label>
            <label>
              <span className={rotulo}>Sua taxa de acerto (%)</span>
              <input aria-label="Sua taxa de acerto (%)" className={campo} inputMode="decimal" value={taxa} onChange={(e) => setTaxa(e.target.value)} />
            </label>
          </div>
          <p className="text-sm" data-testid="equilibrio">
            Precisa acertar mais de <span className="num font-semibold text-texto">{formatarPercentual(eq, 2)}</span> só para empatar.
          </p>
          {ev !== null && (
            <p className={`text-sm ${ev >= 0 ? "text-alta" : "text-baixa"}`} data-testid="valor-esperado">
              Resultado médio por operação: <span className="num">{formatarPercentual(ev, 1)}</span> do valor.
            </p>
          )}
        </section>

        <section className={`${painel} space-y-2 p-4`} aria-labelledby="t-posicao">
          <h2 id="t-posicao" className={tituloPainel}>Tamanho da posição</h2>
          <div className="grid grid-cols-2 gap-2">
            <label>
              <span className={rotulo}>Banca (R$)</span>
              <input aria-label="Banca (R$)" className={campo} inputMode="decimal" value={banca} onChange={(e) => setBanca(e.target.value)} />
            </label>
            <label>
              <span className={rotulo}>Risco por operação (%)</span>
              <input aria-label="Risco por operação (%)" className={campo} inputMode="decimal" value={risco} onChange={(e) => setRisco(e.target.value)} />
            </label>
          </div>
          <p className="text-sm" data-testid="posicao">
            Valor por operação: <span className="num font-semibold text-texto">{formatarMoeda(sugerido)}</span>. Fixo: não aumente depois de perder.
          </p>
          {riscoNum > 5 && (
            <p role="alert" data-testid="aviso-risco-alto" className="text-xs font-semibold text-baixa">
              Risco acima de 5% por operação: poucas perdas seguidas comprometem a banca.
            </p>
          )}
          <p className="text-[11px] text-apagado">Sugestão: entre 1% e 2% da banca. Recalcule só quando a banca mudar, nunca para “recuperar”.</p>
        </section>
      </div>

      <section className={`${painel} space-y-2 p-4`} aria-labelledby="t-dia">
        <h2 id="t-dia" className={tituloPainel}>Hoje (pelo seu diário)</h2>
        {!estado.dados ? (
          <Carregando linhas={1} />
        ) : (
          <>
            <p className="text-sm">
              {estado.dados.operacoes_dia} operação(ões) ·{" "}
              <span className={`num ${estado.dados.resultado_dia_centavos >= 0 ? "text-alta" : "text-baixa"}`}>{formatarMoeda(estado.dados.resultado_dia_centavos)}</span>{" "}
              · {estado.dados.perdas_seguidas} perda(s) seguida(s)
            </p>
            {estado.dados.mensagens.map((m) => (
              <p key={m} role="alert" className="text-sm font-semibold text-baixa">
                {m}
              </p>
            ))}
          </>
        )}
      </section>

      <section className={`${painel} p-4`} aria-labelledby="t-limites">
        <h2 id="t-limites" className={`${tituloPainel} mb-2`}>Seus limites e padrões</h2>
        {prefs.dados ? <PreferenciasDiario prefs={prefs.dados} aoSalvar={() => setVersao((v) => v + 1)} /> : <Carregando />}
      </section>
    </main>
  );
}
