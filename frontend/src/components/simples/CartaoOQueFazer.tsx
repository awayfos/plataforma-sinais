"use client";

import { BotaoEntrei } from "@/components/diario/BotaoEntrei";
import type { Sinal, SinalHistorico } from "@/lib/api/tipos";
import { formatarDuracao, formatarHora, formatarPercentual, formatarPreco } from "@/lib/formato";
import { agoraServidor } from "@/lib/relogio";
import { cartaoSimples } from "@/lib/simples";
import { estatisticas } from "@/lib/sinais";
import { useAgora } from "@/lib/useAgora";

const COR = { COMPRAR: "text-alta", VENDER: "text-baixa", ESPERAR: "text-suave" } as const;
const FUNDO = { COMPRAR: "border-alta/40 bg-alta/10", VENDER: "border-baixa/40 bg-baixa/10", ESPERAR: "border-borda bg-painel" } as const;

function Acerto({ historico, carregando, erro, expiracao }: { historico: SinalHistorico[] | undefined; carregando: boolean; erro: boolean; expiracao: Sinal["expiracao"] }) {
  if (carregando) return <span className="text-[11px] text-apagado">Carregando histórico…</span>;
  if (erro || !historico) return <span className="text-[11px] text-apagado">Histórico indisponível agora.</span>;
  const e = estatisticas(historico.filter((h) => h.expiracao === expiracao));
  const casos = e.win + e.loss;
  if (casos === 0 || e.taxa === null) return <span className="text-[11px] text-apagado">Ainda sem casos liquidados para esta expiração.</span>;
  return (
    <span data-testid="acerto-historico" className="num text-[11px] text-suave">
      Acerto histórico {formatarPercentual(e.taxa, 0)} · {casos.toLocaleString("pt-BR")} {casos === 1 ? "caso" : "casos"}
    </span>
  );
}

/**
 * Um cartão grande por expiração: COMPRAR / VENDER / ESPERAR. Usa só o sinal público de /api/sinais (ou do canal
 * `sinais:SIMB`) e o relógio do servidor; nenhuma leitura da IA nem situação aparece aqui.
 */
export function CartaoOQueFazer({
  sinal,
  simbolo,
  historico,
  carregandoHistorico,
  erroHistorico,
}: {
  sinal: Sinal;
  simbolo: string;
  historico: SinalHistorico[] | undefined;
  carregandoHistorico: boolean;
  erroHistorico: boolean;
}) {
  const agoraLocal = useAgora(250, sinal.janela_ate !== null);
  const agora = agoraServidor(agoraLocal);
  const c = cartaoSimples(sinal, agora);
  const ativo = c.acao !== "ESPERAR";
  const lado = c.acao === "COMPRAR" ? "compra" : "venda";
  return (
    <article aria-label={`${c.rotulo}: ${c.acao}`} data-acao={c.acao} className={`flex items-start gap-3 rounded-xl border p-3.5 ${FUNDO[c.acao]}`}>
      <div className="num w-14 shrink-0 pt-1 text-[13px] font-semibold text-apagado">{c.rotulo}</div>
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <span className={`text-xl font-extrabold tracking-wide ${COR[c.acao]}`}>{c.acao}</span>
        {!ativo ? (
          <span className="text-xs leading-snug text-apagado">{c.motivo}</span>
        ) : (
          <>
            <span className="text-xs leading-snug text-apagado">
              Entre até <b className="num text-texto">{formatarHora(c.entreAte!)}</b>
              {c.vencimento != null && (
                <>
                  {" "}
                  · vence <span className="num">{formatarHora(c.vencimento)}</span>
                </>
              )}{" "}
              · restam{" "}
              <b data-testid="contagem-simples" className="num text-texto">
                {formatarDuracao(c.entreAte! - agora)}
              </b>
            </span>
            {c.faixa && (
              <span className="num text-xs font-semibold text-texto">
                Faixa de {lado} {formatarPreco(c.faixa.de)}
                {c.faixa.ate !== c.faixa.de && <> – {formatarPreco(c.faixa.ate)}</>}
              </span>
            )}
            <Acerto historico={historico} carregando={carregandoHistorico} erro={erroHistorico} expiracao={sinal.expiracao} />
            <div className="pt-1.5">
              <BotaoEntrei simbolo={simbolo} expiracao={sinal.expiracao} direcao={sinal.direcao === "COMPRA" ? "COMPRA" : "VENDA"} ate={c.entreAte} agora={agora} />
            </div>
          </>
        )}
      </div>
    </article>
  );
}
