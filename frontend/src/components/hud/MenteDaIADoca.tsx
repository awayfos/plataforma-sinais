"use client";

import Link from "next/link";
import { api } from "@/lib/api/endpoints";
import { formatarHora, formatarPercentual, formatarPreco } from "@/lib/formato";
import { agoraServidor } from "@/lib/relogio";
import { useAgora } from "@/lib/useAgora";
import { useDados } from "@/lib/useDados";
import { distanciaAEntrada } from "@/components/admin/MenteDaIA";
import { assinarPrecos, lerPreco } from "@/lib/precos";
import { useSyncExternalStore } from "react";
import type { OperacaoIA } from "@/lib/api/tipos";

const nenhum = () => undefined;

function Linha({ op }: { op: OperacaoIA }) {
  const p = useSyncExternalStore(assinarPrecos, () => lerPreco(op.simbolo), nenhum);
  const dist = op.resultado ? null : distanciaAEntrada(op, p ? Number(p.preco) : null);
  const lado = op.direcao > 0 ? "COMPRA" : "VENDA";
  const situacao = op.resultado ?? (dist === null ? "em andamento" : `em andamento · ${dist >= 0 ? "+" : "−"}${formatarPreco(Math.abs(dist))}`);
  return (
    <li className="flex gap-3 py-1 font-mono text-xs" data-testid="mente-operacao">
      <span className="text-apagado">{formatarHora(op.decisao_t)}</span>
      <span className={op.direcao > 0 ? "font-semibold text-alta" : "font-semibold text-baixa"}>
        {lado} {op.expiracao}
      </span>
      <span className="min-w-0 flex-1 truncate font-sans text-suave">{op.texto}</span>
      <span className="text-suave">{situacao}</span>
    </li>
  );
}

/** Aba "Mente da IA" (só admin): operações de papel e acerto prequencial, com os mesmos dados da página de admin. */
export function MenteDaIADoca() {
  const agora = agoraServidor(useAgora(1000));
  const ciclo = Math.floor(agora / 5000);
  const ops = useDados("ia:doca:ops", (s) => api.admin.ia.operacoes({ limite: 12 }, s), ciclo);
  const est = useDados("ia:doca:est", (s) => api.admin.ia.estatisticas(s), ciclo);
  const e = est.dados;
  return (
    <div>
      <p className="mb-1 text-[11px] text-apagado">
        Operações mentais (simulação, não validadas) · acerto{" "}
        <span className="font-mono text-texto">{e?.taxa == null ? "—" : formatarPercentual(e.taxa, 1)}</span> · n{" "}
        <span className="font-mono text-texto">{e?.n ?? "—"}</span>
        {e?.wilson_inf != null && e.wilson_sup != null && (
          <>
            {" "}
            · IC <span className="font-mono text-texto">{formatarPercentual(e.wilson_inf, 1)}–{formatarPercentual(e.wilson_sup, 1)}</span>
          </>
        )}{" "}
        · <Link href="/admin/mente-da-ia" className="text-acento underline underline-offset-2">ver tudo</Link>
      </p>
      {ops.erro && !ops.dados ? (
        <p className="text-baixa">{ops.erro.message}</p>
      ) : !ops.dados ? (
        <p className="text-apagado">Carregando…</p>
      ) : ops.dados.length === 0 ? (
        <p className="text-apagado">Nenhuma operação ainda.</p>
      ) : (
        <ul>{ops.dados.map((o) => <Linha key={o.id} op={o} />)}</ul>
      )}
    </div>
  );
}
