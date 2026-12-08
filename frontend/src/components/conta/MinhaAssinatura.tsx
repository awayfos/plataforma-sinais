"use client";

import Link from "next/link";
import { useState } from "react";
import { api } from "@/lib/api/endpoints";
import { negocio, ROTULO_STATUS_PAGAMENTO } from "@/lib/api/negocio";
import { diasAte, formatarData, formatarDataHora, formatarMoeda } from "@/lib/formato";
import { useConta } from "@/lib/useConta";
import { useDados } from "@/lib/useDados";
import { Carregando, ErroEstado, Vazio } from "@/components/ui/Estado";
import { botao, painel, tabela, tituloPainel } from "@/components/ui/estilos";
import { AvisoVerificacao } from "./AvisoVerificacao";

const COR = { ativa: "text-alta", vencida: "text-alerta", bloqueada: "text-baixa" } as const;
const COR_PAGAMENTO: Record<string, string> = {
  aprovado: "text-alta",
  pendente: "text-alerta",
  estornado: "text-baixa",
  contestado: "text-baixa",
};

/** Baixa um JSON como arquivo (exportação LGPD). */
export function baixarJson(nome: string, dados: unknown) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(dados, null, 2)], { type: "application/json" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = nome;
  a.click();
  URL.revokeObjectURL(url);
}

export function MinhaAssinatura() {
  const conta = useConta("/minha-assinatura");
  const pagamentos = useDados(conta.dados ? "meus-pagamentos" : null, (s) => negocio.pagamentos(s));
  const [baixando, setBaixando] = useState(false);

  if (conta.carregando || conta.semSessao) return <Carregando />;
  if (conta.erro) return <ErroEstado mensagem={conta.erro.message} aoTentarDeNovo={conta.recarregar} />;
  const { usuario, verificado } = conta.dados!;
  const a = usuario.assinatura;

  async function meusDados() {
    setBaixando(true);
    try {
      const dados = await fetch("/api/eu/dados", { credentials: "same-origin" }).then((r) => r.json());
      baixarJson("meus-dados-plataforma-sinais.json", dados);
    } finally {
      setBaixando(false);
    }
  }

  return (
    <div className="space-y-4">
      {!verificado && <AvisoVerificacao email={usuario.email} />}
      <section className={`${painel} p-5`} aria-labelledby="t-situacao">
        <h2 id="t-situacao" className={tituloPainel}>Situação</h2>
        <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-3">
          <div>
            <dt className="text-apagado">Plano</dt>
            <dd className="mt-1 font-medium" data-testid="assinatura-plano">{a.plano ?? "Sem plano"}</dd>
          </div>
          <div>
            <dt className="text-apagado">Situação</dt>
            <dd className={`mt-1 font-medium capitalize ${COR[a.status]}`}>{a.status}</dd>
          </div>
          <div>
            <dt className="text-apagado">Vale até</dt>
            <dd className="num mt-1">
              {formatarData(a.vence_em)}
              {a.vence_em !== null && a.status === "ativa" && (
                <span className="ml-2 text-xs text-apagado">({Math.max(0, diasAte(a.vence_em))} dias)</span>
              )}
            </dd>
          </div>
        </dl>
        <div className="mt-5 flex flex-wrap gap-3">
          {usuario.papel !== "admin" && (
            <Link href="/precos" className={botao.primario}>{a.status === "ativa" ? "Renovar ou trocar de plano" : "Assinar"}</Link>
          )}
          {a.status === "ativa" && <Link href="/terminal" className={botao.secundario}>Abrir o terminal</Link>}
        </div>
      </section>

      <section className={`${painel} p-5`} aria-labelledby="t-pagamentos">
        <h2 id="t-pagamentos" className={`${tituloPainel} mb-4`}>Pagamentos</h2>
        {pagamentos.carregando && <Carregando linhas={2} />}
        {pagamentos.erro && <ErroEstado mensagem={pagamentos.erro.message} aoTentarDeNovo={pagamentos.recarregar} />}
        {pagamentos.dados && pagamentos.dados.length === 0 && <Vazio titulo="Nenhum pagamento ainda." />}
        {pagamentos.dados && pagamentos.dados.length > 0 && (
          <div className="overflow-x-auto">
            <table className={tabela.raiz}>
              <thead className={tabela.cabeca}>
                <tr>
                  <th className={tabela.th}>Data</th>
                  <th className={tabela.th}>Plano</th>
                  <th className={`${tabela.th} text-right`}>Valor</th>
                  <th className={tabela.th}>Situação</th>
                </tr>
              </thead>
              <tbody>
                {pagamentos.dados.map((p) => (
                  <tr key={p.id} className={tabela.linha}>
                    <td className={`${tabela.td} num`}>{formatarDataHora(p.criado_em)}</td>
                    <td className={tabela.td}>{p.plano ?? `#${p.plano_id}`}</td>
                    <td className={`${tabela.td} num text-right`}>{formatarMoeda(p.valor_centavos)}</td>
                    <td className={`${tabela.td} ${COR_PAGAMENTO[p.status] ?? "text-suave"}`}>
                      {ROTULO_STATUS_PAGAMENTO[p.status]}
                      {p.status === "pendente" && (
                        <Link href={`/checkout/${p.plano_id}`} className="ml-2 text-xs text-ouro underline-offset-2 hover:underline">
                          pagar
                        </Link>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className={`${painel} p-5`} aria-labelledby="t-dados">
        <h2 id="t-dados" className={tituloPainel}>Seus dados (LGPD)</h2>
        <p className="mt-3 text-sm text-suave">
          Baixe uma cópia de tudo o que guardamos sobre você. Para pedir a exclusão da conta, escreva para o encarregado
          indicado na <Link href="/privacidade" className="text-ouro">Política de Privacidade</Link>.
        </p>
        <div className="mt-4 flex flex-wrap gap-3">
          <button type="button" onClick={() => void meusDados()} disabled={baixando} className={botao.secundario}>
            {baixando ? "Preparando…" : "Baixar meus dados"}
          </button>
          <button
            type="button"
            onClick={() => void api.logout().finally(() => window.location.assign("/"))}
            className={botao.fantasma}
          >
            Sair
          </button>
        </div>
      </section>
    </div>
  );
}
