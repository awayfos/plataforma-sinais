"use client";

import { useState } from "react";
import { api } from "@/lib/api/endpoints";
import { paraErroApi } from "@/lib/api/cliente";
import type { Operacao, ResultadoOperacao } from "@/lib/api/tipos";
import { formatarDataHora, formatarMoeda, formatarPercentual, formatarPreco } from "@/lib/formato";
import { ROTULO_EXPIRACAO } from "@/lib/sinais";
import { SeloResultado } from "@/components/sinais/SeloResultado";
import { botao, tabela } from "@/components/ui/estilos";
import { Vazio } from "@/components/ui/Estado";

export const AVISO_BINANCE = "resultado pela Binance; a corretora pode diferir";

const ORIGEM: Record<Operacao["origem"], string> = { toque: "Entrei", manual: "Manual", importado: "Importada" };

export function podeEditar(o: Operacao, agora: number): boolean {
  return o.editavel_ate === null || agora <= o.editavel_ate;
}

/** Lista do diário: editar dentro da janela, marcar resultado manual, apagar e abrir o print. */
export function ListaOperacoes({
  operacoes,
  agora,
  aoMudar,
}: {
  operacoes: Operacao[];
  agora: number;
  aoMudar: () => void;
}) {
  const [erro, setErro] = useState<string | null>(null);

  async function executar(f: () => Promise<unknown>) {
    setErro(null);
    try {
      await f();
      aoMudar();
    } catch (e) {
      setErro(paraErroApi(e).message);
    }
  }

  if (operacoes.length === 0)
    return (
      <Vazio titulo="Nenhuma operação registrada">
        Toque em “Entrei” no terminal quando operar: o horário e o preço ficam registrados e o resultado sai sozinho no vencimento.
      </Vazio>
    );

  return (
    <div className="space-y-2">
      {erro && (
        <p role="alert" className="text-xs text-baixa">
          {erro}
        </p>
      )}
      <div className="overflow-x-auto">
        <table className={tabela.raiz}>
          <caption className="sr-only">Minhas operações</caption>
          <thead className={tabela.cabeca}>
            <tr>
              <th className={tabela.th}>Entrada</th>
              <th className={tabela.th}>Operação</th>
              <th className={tabela.th}>Valor / payout</th>
              <th className={tabela.th}>Preços</th>
              <th className={tabela.th}>Resultado</th>
              <th className={tabela.th}>Ações</th>
            </tr>
          </thead>
          <tbody>
            {operacoes.map((o) => {
              const editavel = podeEditar(o, agora);
              const marcar = (r: ResultadoOperacao | null) => executar(() => api.diario.editar(o.id, { resultado: r }));
              return (
                <tr key={o.id} className={tabela.linha} data-testid={`operacao-${o.id}`}>
                  <td className={`${tabela.td} num`}>
                    {formatarDataHora(o.entrada_t)}
                    <span className="block text-[11px] text-apagado">
                      {ORIGEM[o.origem]} · {o.corretora === "exnova" ? "Exnova" : "Polarium"}
                    </span>
                  </td>
                  <td className={tabela.td}>
                    <span className={o.direcao === "COMPRA" ? "text-alta" : "text-baixa"}>{o.direcao}</span> · {o.simbolo} · {ROTULO_EXPIRACAO[o.expiracao]}
                    {o.setup && <span className="block text-[11px] text-apagado">Setup: {o.setup}</span>}
                    {o.nota && <span className="block text-[11px] text-apagado">{o.nota}</span>}
                  </td>
                  <td className={`${tabela.td} num`}>
                    {formatarMoeda(o.valor_centavos)}
                    <span className="block text-[11px] text-apagado">{formatarPercentual(o.payout, 0)}</span>
                  </td>
                  <td className={`${tabela.td} num text-[12px]`}>
                    {formatarPreco(o.preco_entrada)} → {formatarPreco(o.preco_final)}
                  </td>
                  <td className={tabela.td}>
                    <SeloResultado resultado={o.resultado} />
                    {o.resultado !== null && (
                      <span className={`num ml-1 text-[12px] ${o.lucro_centavos >= 0 ? "text-alta" : "text-baixa"}`}>{formatarMoeda(o.lucro_centavos)}</span>
                    )}
                    {o.resultado_fonte === "binance" && <span className="block text-[11px] text-apagado">{AVISO_BINANCE}</span>}
                    {o.resultado_fonte === "manual" && <span className="block text-[11px] text-apagado">informado por você</span>}
                  </td>
                  <td className={tabela.td}>
                    <div className="flex flex-wrap gap-1">
                      {editavel ? (
                        <>
                          <button type="button" className={botao.fantasma} onClick={() => void marcar("WIN")} aria-label={`Marcar WIN na operação ${o.id}`}>
                            WIN
                          </button>
                          <button type="button" className={botao.fantasma} onClick={() => void marcar("LOSS")} aria-label={`Marcar LOSS na operação ${o.id}`}>
                            LOSS
                          </button>
                          <button type="button" className={botao.fantasma} onClick={() => void marcar("EMPATE")}>
                            Empate
                          </button>
                          {o.resultado_fonte === "manual" && (
                            <button type="button" className={botao.fantasma} onClick={() => void marcar(null)}>
                              Automático
                            </button>
                          )}
                        </>
                      ) : (
                        <span className="text-[11px] text-apagado">Registro fechado (5 min)</span>
                      )}
                      {o.print_id !== null && (
                        <a className={botao.fantasma} href={api.diario.urlPrint(o.print_id)}>
                          Print
                        </a>
                      )}
                      <button
                        type="button"
                        className={botao.fantasma}
                        aria-label={`Apagar operação ${o.id}`}
                        onClick={() => {
                          if (window.confirm("Apagar esta operação do diário?")) void executar(() => api.diario.apagar(o.id));
                        }}
                      >
                        Apagar
                      </button>
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
