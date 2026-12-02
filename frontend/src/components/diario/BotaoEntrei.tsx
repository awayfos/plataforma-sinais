"use client";

import Link from "next/link";
import { useState } from "react";
import { api } from "@/lib/api/endpoints";
import { paraErroApi } from "@/lib/api/cliente";
import { EXPIRACOES, type DirecaoOperacao, type Expiracao, type Operacao } from "@/lib/api/tipos";
import { formatarHora, formatarPreco } from "@/lib/formato";
import { ROTULO_EXPIRACAO } from "@/lib/sinais";
import { botao, campoBase } from "@/components/ui/estilos";

/**
 * "Entrei" com um toque: registra no diário com o horário do servidor e o preço ao vivo.
 * Com `direcao` (cartão de sinal): um botão. Sem (painel de análise): Compra/Venda rápidos.
 */
export function BotaoEntrei({
  simbolo,
  expiracao,
  direcao,
  sinalId,
  ate,
  agora,
}: {
  simbolo: string;
  expiracao?: Expiracao;
  direcao?: DirecaoOperacao;
  sinalId?: string;
  /** Fim da janela de entrada do sinal: depois dele o botão fica desativado. */
  ate?: number | null;
  agora?: number;
}) {
  const encerrado = ate != null && agora !== undefined && agora > ate;
  const [exp, setExp] = useState<Expiracao>(expiracao ?? "5m");
  const [enviando, setEnviando] = useState(false);
  const [feito, setFeito] = useState<Operacao | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  async function entrar(d: DirecaoOperacao) {
    setEnviando(true);
    setErro(null);
    try {
      setFeito(await api.diario.entrei({ simbolo, direcao: d, expiracao: expiracao ?? exp, sinal_id: sinalId ?? null }));
    } catch (e) {
      setErro(paraErroApi(e).message);
    } finally {
      setEnviando(false);
    }
  }

  return (
    <div className="space-y-1.5">
      <div className="flex flex-wrap items-center gap-2">
        {direcao ? (
          <button
            type="button"
            className={botao.primario}
            disabled={enviando || encerrado}
            title={encerrado ? "Janela de entrada encerrada" : undefined}
            onClick={() => void entrar(direcao)}
          >
            Entrei
          </button>
        ) : (
          <>
            {!expiracao && (
              <label className="flex items-center gap-1 text-xs text-apagado">
                <span>Expiração</span>
                <select aria-label="Expiração do registro" className={`${campoBase} py-1`} value={exp} onChange={(e) => setExp(e.target.value as Expiracao)}>
                  {EXPIRACOES.map((x) => (
                    <option key={x} value={x}>
                      {ROTULO_EXPIRACAO[x]}
                    </option>
                  ))}
                </select>
              </label>
            )}
            <button type="button" className={`${botao.secundario} text-alta`} disabled={enviando} onClick={() => void entrar("COMPRA")}>
              Entrei: Compra
            </button>
            <button type="button" className={`${botao.secundario} text-baixa`} disabled={enviando} onClick={() => void entrar("VENDA")}>
              Entrei: Venda
            </button>
          </>
        )}
      </div>
      {feito && (
        <p role="status" className="text-[11px] text-suave">
          Registrado: {feito.direcao} {ROTULO_EXPIRACAO[feito.expiracao]} às <span className="num">{formatarHora(feito.entrada_t)}</span> a{" "}
          <span className="num">{formatarPreco(feito.preco_entrada)}</span>. Dá para corrigir por 5 min no{" "}
          <Link href="/diario" className="text-ouro underline underline-offset-2">
            Diário
          </Link>
          .
        </p>
      )}
      {erro && (
        <p role="alert" className="text-[11px] text-baixa">
          {erro}
        </p>
      )}
    </div>
  );
}
