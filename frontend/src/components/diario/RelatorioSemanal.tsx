import type { RelatorioSemanal as Relatorio } from "@/lib/api/tipos";
import { formatarData, formatarMoeda, formatarPercentual } from "@/lib/formato";
import { painel, tituloPainel } from "@/components/ui/estilos";
import { TaxaComIntervalo } from "./EstatisticasDiario";

/** "Seu acerto real nesta semana", montado automaticamente dos seus registros. */
export function RelatorioSemanal({ r }: { r: Relatorio }) {
  const n = r.resumo.win + r.resumo.loss;
  return (
    <section className={`${painel} p-4`} aria-labelledby="t-semana" data-testid="relatorio-semanal">
      <h2 id="t-semana" className={tituloPainel}>
        Seu acerto real nesta semana
      </h2>
      <p className="mt-0.5 text-[11px] text-apagado">
        {formatarData(r.inicio)} a {formatarData(r.fim - 1)} · a partir dos seus registros no diário
      </p>
      {n === 0 && r.resumo.pendentes === 0 ? (
        <p className="mt-2 text-sm text-apagado">Nenhuma operação liquidada nesta semana ainda.</p>
      ) : (
        <div className="mt-2 flex flex-wrap items-end gap-x-6 gap-y-1">
          <TaxaComIntervalo r={r.resumo} />
          <span className={`num text-sm ${r.resumo.lucro_centavos >= 0 ? "text-alta" : "text-baixa"}`}>{formatarMoeda(r.resumo.lucro_centavos)}</span>
          {r.resumo.equilibrio !== null && <span className="text-xs text-apagado">equilíbrio {formatarPercentual(r.resumo.equilibrio)}</span>}
          {r.anterior.win + r.anterior.loss > 0 && (
            <span className="text-xs text-apagado">
              semana anterior: {formatarPercentual(r.anterior.taxa)} (n = {r.anterior.win + r.anterior.loss})
            </span>
          )}
        </div>
      )}
    </section>
  );
}
