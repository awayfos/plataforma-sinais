"use client";

import { useState } from "react";
import { api } from "@/lib/api/endpoints";
import type { LinhaResumoSombra } from "@/lib/api/tipos";
import { formatarDataHora, formatarPercentual } from "@/lib/formato";
import { agoraServidor } from "@/lib/relogio";
import { ROTULO_EXPIRACAO } from "@/lib/sinais";
import { useAgora } from "@/lib/useAgora";
import { useDados } from "@/lib/useDados";
import { AreaSinais } from "@/components/sinais/AreaSinais";
import { Carregando, ErroEstado, Vazio } from "@/components/ui/Estado";
import { campoBase, painel, tabela, tituloPainel } from "@/components/ui/estilos";

function Ic({ inf, sup }: { inf: number | null; sup: number | null }) {
  return inf === null || sup === null ? <>—</> : <span className="num">{formatarPercentual(inf)}–{formatarPercentual(sup)}</span>;
}

/** Situação contra o equilíbrio, pelo Wilson dos últimos 100 decididos (desligamento §12.9). */
export function situacaoLinha(l: LinhaResumoSombra): { texto: string; classe: string } {
  if (l.wilson_inf_100 === null || l.wilson_sup_100 === null || l.n_100 < 100)
    return { texto: `Coletando (${l.n_100}/100)`, classe: "text-apagado" };
  if (l.wilson_sup_100 < l.p_estrela) return { texto: "Abaixo do equilíbrio", classe: "text-baixa" };
  if (l.wilson_inf_100 > l.p_estrela) return { texto: "Acima do equilíbrio", classe: "text-alta" };
  return { texto: "Inconclusivo", classe: "text-alerta" };
}

export function ModoSombra() {
  const agora = agoraServidor(useAgora(1000));
  const ciclo = Math.floor(agora / 15_000);
  const [simbolo, setSimbolo] = useState("");
  const resumo = useDados("sombra:resumo", (s) => api.admin.sombraResumo(s), ciclo);
  const sinais = useDados(`sombra:sinais:${simbolo}`, (s) => api.admin.sombraSinais({ simbolo: simbolo || undefined, limite: 200 }, s), ciclo);
  const alertas = useDados("sombra:alertas", (s) => api.admin.alertas(s), ciclo);

  return (
    <div className="space-y-5">
      <p className="text-xs leading-relaxed text-apagado">
        Todos os sinais que o motor ao vivo gera, inclusive os de estratégias não aprovadas (modo sombra), liquidados automaticamente pela regra da
        Exnova. Nada daqui aparece para os clientes. Uma estratégia pública é desligada sozinha quando o Wilson superior dos últimos 100 fica abaixo do
        equilíbrio.
      </p>

      {/* Uma região viva só para os alertas (o leitor de tela não repete a lista inteira). */}
      <section aria-labelledby="t-alertas" aria-live="polite" className="space-y-1">
        {(alertas.dados ?? []).length > 0 && (
          <>
            <h2 id="t-alertas" className={tituloPainel}>Alertas do monitor</h2>
            {alertas.dados!.map((a) => (
              <p key={a.id} className={`text-xs ${a.nivel === "desligamento" ? "text-baixa" : "text-alerta"}`}>
                {formatarDataHora(a.t)} · {a.mensagem}
              </p>
            ))}
          </>
        )}
      </section>

      <section aria-labelledby="t-resumo" className={`${painel} p-3`}>
        <h2 id="t-resumo" className={`${tituloPainel} mb-2`}>Acerto por estratégia e expiração</h2>
        {resumo.erro ? (
          <ErroEstado mensagem={resumo.erro.message} aoTentarDeNovo={resumo.recarregar} />
        ) : !resumo.dados ? (
          <Carregando />
        ) : resumo.dados.length === 0 ? (
          <Vazio titulo="Nenhum sinal registrado ainda">O motor grava cada candidato no fechamento de cada minuto.</Vazio>
        ) : (
          <div className="overflow-x-auto">
            <table className={tabela.raiz}>
              <thead className={tabela.cabeca}>
                <tr>
                  <th className={tabela.th}>Estratégia</th>
                  <th className={tabela.th}>Ativo · exp.</th>
                  <th className={tabela.th}>Modo</th>
                  <th className={tabela.th}>n (W/L/E)</th>
                  <th className={tabela.th}>Acerto · IC 95%</th>
                  <th className={tabela.th}>Últimos 100 · IC 95%</th>
                  <th className={tabela.th}>Equilíbrio</th>
                  <th className={tabela.th}>Situação</th>
                </tr>
              </thead>
              <tbody>
                {resumo.dados.map((l) => {
                  const sit = situacaoLinha(l);
                  return (
                    <tr key={`${l.estrategia}:${l.simbolo}:${l.expiracao}:${l.modo}`} className={tabela.linha}>
                      <td className={tabela.td}>{l.estrategia}</td>
                      <td className={tabela.td}>
                        {l.simbolo} · {ROTULO_EXPIRACAO[l.expiracao]}
                      </td>
                      <td className={tabela.td}>
                        {l.modo === "publico" ? "Público" : "Sombra"}
                        {!l.ligada && <span className="ml-1 text-baixa">(desligada)</span>}
                      </td>
                      <td className={`${tabela.td} num`}>
                        <span>{`${l.win + l.loss} (${l.win}/${l.loss}/${l.empate})`}</span>
                        {l.pendentes > 0 && <span className="block text-[11px] text-apagado">{l.pendentes} em andamento</span>}
                        {l.fora_da_janela + l.fora_da_tolerancia > 0 && (
                          <span className="block text-[11px] text-apagado">
                            {l.fora_da_janela} fora da janela · {l.fora_da_tolerancia} fora da tolerância
                          </span>
                        )}
                        {l.sem_dado > 0 && <span className="block text-[11px] text-apagado">{l.sem_dado} sem dado</span>}
                      </td>
                      <td className={`${tabela.td} num`}>
                        {formatarPercentual(l.taxa)} · <Ic inf={l.wilson_inf} sup={l.wilson_sup} />
                      </td>
                      <td className={`${tabela.td} num`}>
                        {formatarPercentual(l.taxa_100)} · <Ic inf={l.wilson_inf_100} sup={l.wilson_sup_100} />
                      </td>
                      <td className={`${tabela.td} num`}>{formatarPercentual(l.p_estrela, 2)}</td>
                      <td className={`${tabela.td} text-xs ${sit.classe}`}>
                        {sit.texto}
                        {!l.ligada && (
                          <button
                            type="button"
                            className="ml-2 underline underline-offset-2"
                            aria-label={`Rearmar ${l.estrategia} ${l.simbolo} ${l.expiracao}`}
                            onClick={async () => {
                              if (!window.confirm("Rearmar a estratégia? A janela do monitor recomeça do zero.")) return;
                              await api.admin.rearmar({ estrategia: l.estrategia, simbolo: l.simbolo, expiracao: l.expiracao });
                              resumo.recarregar();
                            }}
                          >
                            Rearmar
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section aria-labelledby="t-ao-vivo" className="space-y-2">
        <div className="flex items-center justify-between">
          <h2 id="t-ao-vivo" className={tituloPainel}>Sinais ao vivo (sombra e públicos)</h2>
          <select aria-label="Filtrar ativo" className={`${campoBase} py-1`} value={simbolo} onChange={(e) => setSimbolo(e.target.value)}>
            <option value="">Todos</option>
            <option value="BTCUSDT">BTCUSDT</option>
            <option value="ETHUSDT">ETHUSDT</option>
          </select>
        </div>
        {sinais.erro ? <ErroEstado mensagem={sinais.erro.message} /> : !sinais.dados ? <Carregando /> : <AreaSinais sinais={sinais.dados} agora={agora} />}
      </section>
    </div>
  );
}
