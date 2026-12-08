"use client";

import Link from "next/link";
import { descreverDuracao, negocio, precoMensalCentavos, type ConfigPublica, type PlanoPublico } from "@/lib/api/negocio";
import { formatarMoeda } from "@/lib/formato";
import { useDados } from "@/lib/useDados";

const NOMES_ATIVOS: Record<string, string> = { BTCUSDT: "Bitcoin", ETHUSDT: "Ethereum" };

/** Itens do plano, derivados dos recursos que a API informa (nada fixo no código). */
export function itensDoPlano(p: PlanoPublico): string[] {
  const r = p.recursos;
  const lista = [
    `Análise ao vivo de ${r.ativos.map((a) => NOMES_ATIVOS[a] ?? a).join(" e ")}`,
    "Gráfico tick a tick, igual ao da Binance",
    `Painel por expiração (${r.expiracoes.join(", ")})`,
    "Histórico completo, com acertos e erros",
  ];
  if (r.modo_avancado) lista.push("Modo avançado: todos os indicadores");
  if (r.cursos) lista.push("Cursos e modo treino");
  return lista;
}

/** Apresentação pura dos planos: preços só vêm da API; sem planos, "Em breve". */
export function CartoesPlanos({ planos, config }: { planos: PlanoPublico[]; config: Pick<ConfigPublica, "pagamentos" | "pagamentos_teste"> }) {
  if (planos.length === 0) {
    return (
      <div className="vazio" data-testid="planos-vazio">
        <strong>Em breve</strong>
        Os planos ainda não foram publicados. Você já pode criar sua conta e ser avisado quando abrirem.
        <div style={{ marginTop: 20 }}>
          <Link href="/cadastro" className="btn btn-ouro">
            Criar conta
          </Link>
        </div>
      </div>
    );
  }
  const mais = planos.reduce((a, b) => (precoMensalCentavos(b) < precoMensalCentavos(a) ? b : a));
  return (
    <div>
      {config.pagamentos_teste && (
        <p className="nota-pg" role="status">
          Pagamentos em modo de teste: nenhum Pix é cobrado de verdade.
        </p>
      )}
      <ul className="planos" aria-label="Planos">
        {planos.map((p) => {
          const destaque = planos.length > 1 && p.id === mais.id;
          return (
            <li key={p.id} className={`plano${destaque ? " plano-dest" : ""}`}>
              <h3>
                {p.nome}
                {destaque && " · melhor custo"}
              </h3>
              <p className="preco">
                {formatarMoeda(p.preco_centavos)} <small>/ {descreverDuracao(p.duracao_dias)}</small>
              </p>
              {p.duracao_dias !== 30 && (
                <p className="mono" style={{ margin: "-8px 0 0", color: "#9aa3b5" }}>
                  equivale a {formatarMoeda(precoMensalCentavos(p))} por mês
                </p>
              )}
              <ul>
                {itensDoPlano(p).map((i) => (
                  <li key={i}>{i}</li>
                ))}
              </ul>
              {config.pagamentos ? (
                <Link href={`/checkout/${p.id}`} className={`btn ${destaque ? "btn-ouro" : ""}`}>
                  Assinar com Pix
                </Link>
              ) : (
                <p style={{ margin: "auto 0 0", fontSize: 12, color: "#9aa3b5", textAlign: "center" }}>
                  Pagamento online indisponível no momento. Fale com o suporte para assinar.
                </p>
              )}
            </li>
          );
        })}
      </ul>
      <p className="nota-pg">Pagamento único por período, via Pix. Sem renovação automática e sem fidelidade.</p>
    </div>
  );
}

export function PlanosLanding() {
  const { dados, erro, carregando, recarregar } = useDados("planos-landing", async (sinal) => {
    const [planos, config] = await Promise.all([negocio.planos(sinal), negocio.config(sinal)]);
    return { planos, config };
  });
  return (
    <div className="planos-wrap" aria-live="polite">
      {carregando ? (
        <div className="esqueleto" role="status" aria-label="Carregando planos…" />
      ) : erro || !dados ? (
        <div className="vazio" role="alert">
          Não foi possível carregar os planos agora.
          <div style={{ marginTop: 16 }}>
            <button type="button" className="btn" onClick={recarregar}>
              Tentar de novo
            </button>
          </div>
        </div>
      ) : (
        <CartoesPlanos planos={dados.planos} config={dados.config} />
      )}
    </div>
  );
}
