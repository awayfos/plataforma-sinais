"use client";

import { useState } from "react";
import { ErroApi } from "@/lib/api/cliente";
import { api } from "@/lib/api/endpoints";
import type { SituacaoAtiva, SituacoesAgora } from "@/lib/api/tipos";
import { formatarPercentual } from "@/lib/formato";
import { useDados } from "@/lib/useDados";
import { useCanal } from "@/lib/ws/ProvedorTempoReal";
import { Carregando } from "@/components/ui/Estado";
import { tituloPainel } from "@/components/ui/estilos";

function Historico({ s }: { s: SituacaoAtiva }) {
  const h = s.historico;
  if (!h) return <p className="mt-1 text-[11px] text-apagado">Sem histórico fora da amostra para este ativo.</p>;
  return (
    <p className="mt-1 text-[11px] text-apagado" data-testid="situacao-historico">
      <span className="font-medium text-suave">{h.rotulo}</span> ({h.expiracao}): n = {h.n}, acerto {formatarPercentual(h.taxa, 1)}, Wilson 95%{" "}
      {formatarPercentual(h.wilson_inf, 1)}–{formatarPercentual(h.wilson_sup, 1)}, equilíbrio {formatarPercentual(h.ponto_equilibrio, 1)}.
    </p>
  );
}

/** "Situação agora": situações S1–S8 ativas, descritivas. Sem botão de compra ou venda. */
export function SituacaoAgora({ simbolo, aberto }: { simbolo: string; aberto: boolean }) {
  const ativo = aberto ? simbolo : null;
  const q = useDados(ativo ? `situacoes:${ativo}` : null, (s) => api.situacoes(ativo!, s));
  const [vivo, setVivo] = useState<SituacoesAgora | null>(null);
  useCanal(ativo ? (`situacoes:${ativo}` as const) : null, setVivo);
  const semPlano = q.erro instanceof ErroApi && q.erro.codigo === "recurso_nao_incluido";
  const dados = vivo?.simbolo === simbolo ? vivo : (q.dados ?? null);
  // fora do plano (ou sem a rota): o painel nem aparece
  if (!ativo || semPlano || (q.erro && !dados)) return null;
  return (
    <section className="border-t border-borda bg-painel px-4 py-3" aria-labelledby="t-situacao" data-testid="situacao-agora">
      <h2 id="t-situacao" className={`${tituloPainel} mb-2`}>
        Situação agora
      </h2>
      {!dados ? (
        <Carregando rotulo="Carregando situações…" linhas={2} />
      ) : dados.itens.length === 0 ? (
        <p className="text-[13px] text-apagado">Nenhuma situação detectada nos últimos 15 minutos.</p>
      ) : (
        <ul className="space-y-3">
          {dados.itens.map((s) => (
            <li key={`${s.variacao}:${s.decisao_t}`} data-testid="situacao-item">
              <p className="text-[13px] font-semibold text-texto">
                {s.variacao} · {s.nome}{" "}
                <span className="font-normal text-suave">
                  — aponta para {s.aponta_para} {s.ha_min === 0 ? "(agora)" : `(há ${s.ha_min} min)`}
                </span>
              </p>
              <p className="text-[12px] text-suave">{s.fundamento}</p>
              {s.conflito && <p className="text-[11px] text-alerta">Em conflito com outra situação no mesmo minuto.</p>}
              <Historico s={s} />
            </li>
          ))}
        </ul>
      )}
      <p className="mt-2 text-[10px] text-apagado">{dados?.aviso ?? "Descritivo — não é sinal"}. Nenhuma situação foi validada.</p>
    </section>
  );
}
