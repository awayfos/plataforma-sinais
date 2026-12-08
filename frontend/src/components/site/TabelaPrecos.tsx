"use client";

import Link from "next/link";
import { descreverDuracao, negocio, precoMensalCentavos, type PlanoPublico } from "@/lib/api/negocio";
import { formatarMoeda } from "@/lib/formato";
import { useDados } from "@/lib/useDados";
import { Carregando, ErroEstado } from "@/components/ui/Estado";
import { botao } from "@/components/ui/estilos";

const NOMES_ATIVOS: Record<string, string> = { BTCUSDT: "Bitcoin", ETHUSDT: "Ethereum" };

function itens(p: PlanoPublico): string[] {
  const r = p.recursos;
  const lista = [
    `Análise ao vivo de ${r.ativos.map((a) => NOMES_ATIVOS[a] ?? a).join(" e ")}`,
    "Gráfico tick a tick, igual ao da Binance",
    `Painel por expiração (${r.expiracoes.join(", ")})`,
    "Histórico completo, com acertos e erros",
  ];
  if (r.modo_avancado) lista.push("Modo avançado: todos os indicadores");
  if (r.cursos) lista.push("Área de cursos e treino");
  return lista;
}

export function TabelaPrecos() {
  const { dados, erro, carregando, recarregar } = useDados("precos", async (sinal) => {
    const [planos, config] = await Promise.all([negocio.planos(sinal), negocio.config(sinal)]);
    return { planos, config };
  });

  if (carregando) return <Carregando linhas={4} rotulo="Carregando planos…" />;
  if (erro) return <ErroEstado mensagem={erro.message} aoTentarDeNovo={recarregar} />;
  const planos = dados?.planos ?? [];
  const pagamentos = dados?.config.pagamentos ?? false;
  if (planos.length === 0) {
    return <p className="text-center text-sm text-apagado">Os planos serão publicados em breve.</p>;
  }
  const mais = planos.reduce((a, b) => (precoMensalCentavos(b) < precoMensalCentavos(a) ? b : a));

  return (
    <div>
      {dados?.config.pagamentos_teste && (
        <p className="mb-4 rounded-md border border-info/30 bg-info/10 px-3 py-2 text-center text-xs text-info">
          Pagamentos em modo de teste: nenhum Pix é cobrado de verdade.
        </p>
      )}
      <ul className="grid gap-4 md:grid-cols-2 lg:grid-cols-3" aria-label="Planos">
        {planos.map((p) => {
          const destaque = planos.length > 1 && p.id === mais.id;
          return (
            <li
              key={p.id}
              className={`flex flex-col rounded-xl border p-6 ${destaque ? "border-ouro/60 bg-painel-2" : "border-borda bg-painel"}`}
            >
              <div className="flex items-baseline justify-between gap-2">
                <h3 className="text-base font-semibold">{p.nome}</h3>
                {destaque && <span className="rounded-full bg-ouro/15 px-2 py-0.5 text-[11px] font-semibold text-ouro">Melhor custo</span>}
              </div>
              <p className="mt-4">
                <span className="num text-3xl font-semibold">{formatarMoeda(p.preco_centavos)}</span>
                <span className="ml-1 text-sm text-apagado">/ {descreverDuracao(p.duracao_dias)}</span>
              </p>
              {p.duracao_dias !== 30 && (
                <p className="num mt-1 text-xs text-apagado">equivale a {formatarMoeda(precoMensalCentavos(p))} por mês</p>
              )}
              <ul className="mt-5 flex-1 space-y-2 text-sm text-suave">
                {itens(p).map((i) => (
                  <li key={i} className="flex gap-2">
                    <span aria-hidden="true" className="mt-1.5 size-1.5 shrink-0 rounded-full bg-ouro" />
                    {i}
                  </li>
                ))}
              </ul>
              {pagamentos ? (
                <Link href={`/checkout/${p.id}`} className={`${botao.primario} mt-6 w-full`}>
                  Assinar com Pix
                </Link>
              ) : (
                <p className="mt-6 rounded-md border border-borda px-3 py-2 text-center text-xs text-apagado">
                  Pagamento online indisponível no momento. Fale com o suporte para assinar.
                </p>
              )}
            </li>
          );
        })}
      </ul>
      <p className="mt-4 text-center text-xs text-apagado">
        Pagamento único por período, via Pix. Sem renovação automática e sem fidelidade.
      </p>
    </div>
  );
}
