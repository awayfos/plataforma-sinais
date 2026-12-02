"use client";

import { negocio } from "@/lib/api/negocio";
import { formatarData, formatarPercentual } from "@/lib/formato";
import { useDados } from "@/lib/useDados";
import { Carregando, ErroEstado } from "@/components/ui/Estado";
import { tabela } from "@/components/ui/estilos";

export function Transparencia() {
  const { dados, erro, carregando, recarregar } = useDados("transparencia", (s) => negocio.estatisticas(s));
  if (carregando) return <Carregando rotulo="Carregando estatísticas…" />;
  if (erro) return <ErroEstado mensagem={erro.message} aoTentarDeNovo={recarregar} />;
  const linhas = (dados ?? []).filter((e) => e.n > 0);
  if (linhas.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-borda-forte bg-painel p-8 text-center">
        <p className="text-lg font-semibold">Ainda sem sinais públicos</p>
        <p className="mx-auto mt-3 max-w-xl text-sm leading-relaxed text-suave">
          Nenhuma combinação de ativo e expiração passou na validação estatística até agora. Por isso a plataforma ainda
          não emitiu nenhum sinal — e por isso esta tabela está vazia. Quando o primeiro sinal for liquidado, ele aparece
          aqui, com a taxa de acerto real e o tamanho da amostra.
        </p>
      </div>
    );
  }
  return (
    <div className="overflow-x-auto rounded-xl border border-borda bg-painel">
      <table className={tabela.raiz}>
        <thead className={tabela.cabeca}>
          <tr>
            <th className={tabela.th}>Ativo</th>
            <th className={tabela.th}>Expiração</th>
            <th className={`${tabela.th} text-right`}>Sinais (n)</th>
            <th className={`${tabela.th} text-right`}>Taxa de acerto</th>
            <th className={tabela.th}>Período</th>
          </tr>
        </thead>
        <tbody>
          {linhas.map((e) => (
            <tr key={`${e.simbolo}-${e.expiracao}`} className={tabela.linha}>
              <td className={tabela.td}>{e.simbolo}</td>
              <td className={tabela.td}>{e.expiracao}</td>
              <td className={`${tabela.td} num text-right`}>{e.n}</td>
              <td className={`${tabela.td} num text-right`}>{formatarPercentual(e.taxa)}</td>
              <td className={`${tabela.td} num`}>
                {formatarData(e.inicio)} – {formatarData(e.fim)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
