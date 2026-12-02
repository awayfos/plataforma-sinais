"use client";

import { api } from "@/lib/api/endpoints";
import { formatarPercentual } from "@/lib/formato";
import { ROTULO_EXPIRACAO } from "@/lib/sinais";
import { useDados } from "@/lib/useDados";
import { Carregando, ErroEstado, Vazio } from "@/components/ui/Estado";
import { tabela } from "@/components/ui/estilos";

/** Só agregados de quem consentiu; nenhum usuário identificável; grupos pequenos ocultos. */
export function AgregadoDiario() {
  const { dados, erro } = useDados("admin:agregado", (s) => api.admin.agregadoDiario(s));
  if (erro) return <ErroEstado mensagem={erro.message} />;
  if (!dados) return <Carregando />;
  return (
    <div className="space-y-3">
      <p className="text-xs text-apagado">
        Estatísticas anonimizadas dos diários de {dados.usuarios_consentidos} usuário(s) que autorizaram. Grupos com menos de {dados.minimo_usuarios}{" "}
        usuários ficam ocultos ({dados.ocultos} oculto(s)). O admin não vê diários individuais, e o aprendizado da IA não usa diários.
      </p>
      {dados.grupos.length === 0 ? (
        <Vazio titulo="Nenhum grupo com usuários suficientes" />
      ) : (
        <table className={tabela.raiz}>
          <thead className={tabela.cabeca}>
            <tr>
              <th className={tabela.th}>Ativo · expiração</th>
              <th className={tabela.th}>Usuários</th>
              <th className={tabela.th}>n</th>
              <th className={tabela.th}>Acerto</th>
              <th className={tabela.th}>IC 95%</th>
            </tr>
          </thead>
          <tbody>
            {dados.grupos.map((g) => (
              <tr key={`${g.simbolo}:${g.expiracao}`} className={tabela.linha}>
                <td className={tabela.td}>
                  {g.simbolo} · {ROTULO_EXPIRACAO[g.expiracao]}
                </td>
                <td className={`${tabela.td} num`}>{g.usuarios}</td>
                <td className={`${tabela.td} num`}>{g.win + g.loss}</td>
                <td className={`${tabela.td} num`}>{formatarPercentual(g.taxa)}</td>
                <td className={`${tabela.td} num`}>
                  {g.wilson_inf === null ? "—" : `${formatarPercentual(g.wilson_inf)}–${formatarPercentual(g.wilson_sup)}`}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
