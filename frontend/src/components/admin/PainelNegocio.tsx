"use client";

import { useState } from "react";
import { negocio, ROTULO_STATUS_PAGAMENTO, type StatusPagamento } from "@/lib/api/negocio";
import { formatarDataHora, formatarMoeda, formatarPercentual } from "@/lib/formato";
import { useDados } from "@/lib/useDados";
import { Carregando, ErroEstado, Vazio } from "@/components/ui/Estado";
import { painel, tabela, tituloPainel } from "@/components/ui/estilos";

function Indicador({ rotulo, valor, detalhe }: { rotulo: string; valor: string; detalhe?: string }) {
  return (
    <div className={`${painel} p-4`}>
      <p className="text-[11px] font-semibold tracking-wider text-apagado uppercase">{rotulo}</p>
      <p className="num mt-2 text-2xl font-semibold">{valor}</p>
      {detalhe && <p className="mt-1 text-xs text-apagado">{detalhe}</p>}
    </div>
  );
}

export function PainelNegocio() {
  const [dias, setDias] = useState(30);
  const { dados: m, erro, carregando, recarregar } = useDados(`negocio:${dias}`, (s) => negocio.admin.metricas(dias, s));

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2 text-sm">
        <label htmlFor="janela" className="text-apagado">Período</label>
        <select id="janela" value={dias} onChange={(e) => setDias(Number(e.target.value))} className="rounded border border-borda-forte bg-fundo px-2 py-1">
          <option value={7}>7 dias</option>
          <option value={30}>30 dias</option>
          <option value={90}>90 dias</option>
          <option value={365}>1 ano</option>
        </select>
      </div>
      {carregando && <Carregando />}
      {erro && <ErroEstado mensagem={erro.message} aoTentarDeNovo={recarregar} />}
      {m && (
        <>
          {m.avisos.map((a) => (
            <p key={a} role="alert" className="rounded-md border border-alerta/40 bg-alerta/10 px-3 py-2 text-sm text-alerta">{a}</p>
          ))}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Indicador rotulo="Assinantes ativos" valor={String(m.assinantes_ativos)} />
            <Indicador rotulo="MRR" valor={formatarMoeda(m.mrr_centavos)} detalhe="receita mensal recorrente equivalente" />
            <Indicador rotulo={`Receita (${m.dias} dias)`} valor={formatarMoeda(m.receita_centavos)} />
            <Indicador rotulo="Novos cadastros" valor={String(m.novos_cadastros)} detalhe={`${m.novos_clientes} clientes novos no total`} />
            <Indicador rotulo="Churn" valor={formatarPercentual(m.churn)} detalhe={`${m.cancelados} de ${m.ativos_inicio} ativos no início`} />
            <Indicador rotulo="Conversão" valor={formatarPercentual(m.conversao)} detalhe="cadastros que pagaram" />
          </div>
          <section className={`${painel} p-4`} aria-labelledby="t-status">
            <h2 id="t-status" className={`${tituloPainel} mb-3`}>Pagamentos por situação ({m.dias} dias)</h2>
            {Object.keys(m.pagamentos_por_status).length === 0 ? (
              <Vazio titulo="Nenhum pagamento no período." />
            ) : (
              <ul className="flex flex-wrap gap-3 text-sm">
                {Object.entries(m.pagamentos_por_status).map(([s, v]) => (
                  <li key={s} className="rounded-md bg-fundo px-3 py-2">
                    <span className="text-apagado">{ROTULO_STATUS_PAGAMENTO[s as StatusPagamento] ?? s}:</span>{" "}
                    <span className="num">{v.n}</span> · <span className="num">{formatarMoeda(v.valor_centavos)}</span>
                  </li>
                ))}
              </ul>
            )}
          </section>
          <section className={`${painel} p-4`} aria-labelledby="t-ultimos">
            <h2 id="t-ultimos" className={`${tituloPainel} mb-3`}>Últimos pagamentos</h2>
            {m.ultimos_pagamentos.length === 0 ? (
              <Vazio titulo="Nenhum pagamento ainda." />
            ) : (
              <div className="overflow-x-auto">
                <table className={tabela.raiz}>
                  <thead className={tabela.cabeca}>
                    <tr>
                      <th className={tabela.th}>Data</th>
                      <th className={tabela.th}>Cliente</th>
                      <th className={tabela.th}>Plano</th>
                      <th className={`${tabela.th} text-right`}>Valor</th>
                      <th className={tabela.th}>Situação</th>
                      <th className={tabela.th}>Mercado Pago</th>
                    </tr>
                  </thead>
                  <tbody>
                    {m.ultimos_pagamentos.map((p) => (
                      <tr key={p.id} className={tabela.linha}>
                        <td className={`${tabela.td} num`}>{formatarDataHora(p.criado_em)}</td>
                        <td className={tabela.td}>{p.email ?? `#${p.usuario_id}`}</td>
                        <td className={tabela.td}>{p.plano ?? `#${p.plano_id}`}</td>
                        <td className={`${tabela.td} num text-right`}>{formatarMoeda(p.valor_centavos)}</td>
                        <td className={tabela.td}>{ROTULO_STATUS_PAGAMENTO[p.status]}</td>
                        <td className={`${tabela.td} num text-xs text-apagado`}>{p.provedor_id ?? "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}
