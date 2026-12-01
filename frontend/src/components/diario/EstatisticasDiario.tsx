import type { GrupoEstatistica, ResumoDiario } from "@/lib/api/tipos";
import { formatarMoeda, formatarPercentual } from "@/lib/formato";
import { ROTULO_EXPIRACAO } from "@/lib/sinais";
import { painel, tabela, tituloPainel } from "@/components/ui/estilos";
import { Vazio } from "@/components/ui/Estado";

function Intervalo({ inf, sup }: { inf: number | null; sup: number | null }) {
  if (inf === null || sup === null) return <span className="text-apagado">—</span>;
  return (
    <span className="num text-apagado">
      {formatarPercentual(inf)}–{formatarPercentual(sup)}
    </span>
  );
}

export function TaxaComIntervalo({ r }: { r: Pick<ResumoDiario, "taxa" | "wilson_inf" | "wilson_sup" | "win" | "loss"> }) {
  return (
    <span>
      <span className="num text-xl font-semibold text-texto">{formatarPercentual(r.taxa)}</span>{" "}
      <span className="text-xs">
        (IC 95%: <Intervalo inf={r.wilson_inf} sup={r.wilson_sup} />) · <span className="num">n = {r.win + r.loss}</span>
      </span>
    </span>
  );
}

function TabelaGrupos({ titulo, grupos, rotular }: { titulo: string; grupos: GrupoEstatistica[]; rotular?: (c: string) => string }) {
  if (grupos.length === 0) return null;
  return (
    <section className={`${painel} p-3`} aria-label={titulo}>
      <h3 className={`${tituloPainel} mb-2`}>{titulo}</h3>
      <table className={tabela.raiz}>
        <thead className={tabela.cabeca}>
          <tr>
            <th className={tabela.th}>{titulo.replace("Por ", "")}</th>
            <th className={tabela.th}>Acerto</th>
            <th className={tabela.th}>IC 95%</th>
            <th className={tabela.th}>n</th>
            <th className={tabela.th}>Resultado</th>
          </tr>
        </thead>
        <tbody>
          {grupos.map((g) => (
            <tr key={g.chave} className={tabela.linha}>
              <td className={tabela.td}>{rotular ? rotular(g.chave) : g.chave}</td>
              <td className={`${tabela.td} num`}>{formatarPercentual(g.taxa)}</td>
              <td className={tabela.td}>
                <Intervalo inf={g.wilson_inf} sup={g.wilson_sup} />
              </td>
              <td className={`${tabela.td} num`}>{g.win + g.loss}</td>
              <td className={`${tabela.td} num ${g.lucro_centavos >= 0 ? "text-alta" : "text-baixa"}`}>{formatarMoeda(g.lucro_centavos)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

export function EstatisticasDiario({ r }: { r: ResumoDiario }) {
  if (r.win + r.loss + r.empate + r.sem_dado + r.pendentes === 0) return <Vazio titulo="Sem operações para calcular" />;
  // Conclusão só com o intervalo inteiro de um lado do equilíbrio; senão, inconclusivo.
  const comparacao =
    r.equilibrio === null || r.wilson_inf === null || r.wilson_sup === null
      ? null
      : r.wilson_inf > r.equilibrio
        ? "Acima do equilíbrio com 95% de confiança."
        : r.wilson_sup < r.equilibrio
          ? "Abaixo do equilíbrio com 95% de confiança: com esses payouts o resultado esperado é negativo."
          : "Inconclusivo: o intervalo de 95% ainda cruza o equilíbrio. Precisa de mais operações.";
  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-4">
        <div className={`${painel} p-3`}>
          <p className={tituloPainel}>Taxa de acerto</p>
          <TaxaComIntervalo r={r} />
        </div>
        <div className={`${painel} p-3`}>
          <p className={tituloPainel}>Equilíbrio</p>
          <p className="num text-xl font-semibold">{formatarPercentual(r.equilibrio)}</p>
          <p className="text-[11px] text-apagado">payout médio ponderado pelo valor {formatarPercentual(r.payout_medio, 0)}</p>
        </div>
        <div className={`${painel} p-3`}>
          <p className={tituloPainel}>Resultado nos payouts lançados</p>
          <p className={`num text-xl font-semibold ${r.lucro_centavos >= 0 ? "text-alta" : "text-baixa"}`}>{formatarMoeda(r.lucro_centavos)}</p>
          <p className="text-[11px] text-apagado">em {formatarMoeda(r.apostado_centavos)} operados</p>
        </div>
        <div className={`${painel} p-3`}>
          <p className={tituloPainel}>Sequências</p>
          <p className="num text-sm">
            maior de acertos {r.maior_seq_win} · de perdas {r.maior_seq_loss}
          </p>
          <p className="num text-[11px] text-apagado">
            agora: {r.seq_atual > 0 ? `${r.seq_atual} acerto(s)` : r.seq_atual < 0 ? `${-r.seq_atual} perda(s)` : "—"}
          </p>
        </div>
      </div>
      {comparacao && <p className="text-xs text-suave">{comparacao}</p>}
      <p className="text-[11px] text-apagado">
        {r.empate} empate(s) e {r.sem_dado} sem dado ficam fora da taxa; {r.pendentes} aguardando o vencimento.
      </p>
      <div className="grid gap-3 lg:grid-cols-2">
        <TabelaGrupos titulo="Por expiração" grupos={r.por_expiracao} rotular={(c) => ROTULO_EXPIRACAO[c as keyof typeof ROTULO_EXPIRACAO] ?? c} />
        <TabelaGrupos titulo="Por hora" grupos={r.por_hora} rotular={(c) => `${c}h`} />
        <TabelaGrupos titulo="Por dia da semana" grupos={r.por_dia_semana} />
        <TabelaGrupos titulo="Por setup" grupos={r.por_setup} />
      </div>
    </div>
  );
}
