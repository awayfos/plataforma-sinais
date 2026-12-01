"use client";

import type { ReactNode } from "react";
import type { SinalAoVivo } from "@/lib/api/tipos";
import { formatarHora, formatarPercentual, formatarPreco } from "@/lib/formato";
import { wilson } from "@/lib/risco";
import { ROTULO_EXPIRACAO } from "@/lib/sinais";
import { tabela } from "@/components/ui/estilos";
import { Vazio } from "@/components/ui/Estado";
import { CartaoSinalAoVivo } from "./CartaoSinalAoVivo";
import { SeloResultado } from "./SeloResultado";

export function resumoSinais(sinais: SinalAoVivo[]) {
  const win = sinais.filter((s) => s.resultado === "WIN").length;
  const loss = sinais.filter((s) => s.resultado === "LOSS").length;
  const empate = sinais.filter((s) => s.resultado === "EMPATE").length;
  const recusados = sinais.filter((s) => s.resultado === "FORA_DA_JANELA" || s.resultado === "FORA_DA_TOLERANCIA").length;
  const n = win + loss;
  return { win, loss, empate, recusados, n, taxa: n ? win / n : null, intervalo: wilson(win, n) };
}

/** Área de sinais: ativos (cartões com janela e contagem) + histórico com taxa de acerto e n. */
export function AreaSinais({
  sinais,
  agora,
  acao,
  vazio = "Nenhum sinal ainda.",
}: {
  sinais: SinalAoVivo[];
  agora: number;
  /** Ex.: botão "Entrei" em cada cartão ativo. */
  acao?: (s: SinalAoVivo) => ReactNode;
  vazio?: string;
}) {
  const ativos = sinais.filter((s) => s.resultado === null);
  const liquidados = sinais.filter((s) => s.resultado !== null);
  const r = resumoSinais(liquidados);
  if (sinais.length === 0) return <Vazio titulo={vazio} />;
  return (
    <div className="space-y-3">
      {ativos.map((s) => (
        <CartaoSinalAoVivo key={s.id} sinal={s} agora={agora}>
          {acao?.(s)}
        </CartaoSinalAoVivo>
      ))}
      <p data-testid="resumo-area" className="text-xs text-suave">
        Taxa de acerto (n = {r.n}): <span className="num text-texto">{formatarPercentual(r.taxa)}</span>
        {r.intervalo && (
          <span className="num text-apagado">
            {" "}
            (IC 95%: {formatarPercentual(r.intervalo[0])}–{formatarPercentual(r.intervalo[1])})
          </span>
        )}{" "}
        · <span className="num">{r.empate}</span> empates
        {r.recusados > 0 && <> · <span className="num">{r.recusados}</span> fora das regras pré-registradas (fora da taxa)</>}
      </p>
      {liquidados.length > 0 && (
        <div className="overflow-x-auto">
          <table className={tabela.raiz}>
            <caption className="sr-only">Sinais liquidados</caption>
            <thead className={tabela.cabeca}>
              <tr>
                <th className={tabela.th}>Sinal</th>
                <th className={tabela.th}>Entrada</th>
                <th className={tabela.th}>Vencimento</th>
                <th className={tabela.th}>Final</th>
                <th className={tabela.th}>Resultado</th>
              </tr>
            </thead>
            <tbody>
              {liquidados.map((s) => (
                <tr key={s.id} className={tabela.linha}>
                  <td className={tabela.td}>
                    <span className={s.direcao === "COMPRA" ? "text-alta" : "text-baixa"}>{s.direcao}</span> · {s.simbolo} · {ROTULO_EXPIRACAO[s.expiracao]}
                    {s.modo === "sombra" && <span className="ml-1 text-[10px] text-apagado uppercase">sombra</span>}
                    <span className="block text-[11px] text-apagado">{s.estrategia}</span>
                  </td>
                  <td className={`${tabela.td} num`}>
                    {formatarPreco(s.preco_referencia)}
                    <span className="block text-[11px] text-apagado">{formatarHora(s.decisao_t)}</span>
                  </td>
                  <td className={`${tabela.td} num`}>{formatarHora(s.vencimento_t)}</td>
                  <td className={`${tabela.td} num`}>{formatarPreco(s.preco_final)}</td>
                  <td className={tabela.td}>
                    <SeloResultado resultado={s.resultado} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
