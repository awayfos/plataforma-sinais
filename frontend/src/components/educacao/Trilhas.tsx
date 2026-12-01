"use client";

import Link from "next/link";
import { apiEducacao } from "@/lib/api/educacao";
import { formatarData } from "@/lib/formato";
import { useDados } from "@/lib/useDados";
import { Carregando } from "@/components/ui/Estado";
import { BarraProgresso, ErroEducacao, NOMES_NIVEL } from "./comum";

export function Trilhas() {
  const { dados, erro, carregando, recarregar } = useDados("trilhas", (s) => apiEducacao.trilhas(s));

  return (
    <main className="mx-auto w-full max-w-5xl px-4 py-6 sm:px-6">
      <header className="mb-6 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-texto">Aprender</h1>
          <p className="mt-1 max-w-2xl text-sm text-suave">
            Três trilhas escritas a partir de pesquisa, com fontes citadas no fim de cada aula. Cada aula termina com um teste
            corrigido no servidor; com {dados ? Math.round(dados.nota_minima * 100) : 70}% de acerto ela fica concluída.
          </p>
        </div>
        <Link href="/treino" className="rounded-md border border-ouro/50 px-3 py-1.5 text-sm font-medium text-ouro hover:bg-ouro/10">
          Praticar no modo treino →
        </Link>
      </header>

      {erro && <ErroEducacao erro={erro} aoTentarDeNovo={recarregar} />}
      {carregando && !dados && <Carregando rotulo="Carregando trilhas…" linhas={6} />}

      {dados && (
        <div className="grid gap-5 lg:grid-cols-3">
          {dados.trilhas.map((t) => (
            <section key={t.id} aria-labelledby={`trilha-${t.id}`} className="flex flex-col rounded-lg border border-borda bg-painel">
              <div className="border-b border-borda p-4">
                <p className="text-[11px] font-semibold tracking-[0.12em] text-apagado uppercase">Trilha</p>
                <h2 id={`trilha-${t.id}`} className="text-base font-semibold text-texto">
                  {NOMES_NIVEL[t.id]}
                </h2>
                <p className="mt-1 text-xs leading-relaxed text-suave">{t.descricao}</p>
                <div className="mt-3 flex items-center gap-2">
                  <div className="flex-1">
                    <BarraProgresso fracao={t.concluidas / t.aulas.length} rotulo={`Progresso da trilha ${NOMES_NIVEL[t.id]}`} />
                  </div>
                  <span className="num text-[11px] text-apagado">
                    {t.concluidas}/{t.aulas.length}
                  </span>
                </div>
                {t.certificado && (
                  <p className="mt-3 rounded border border-alta/40 bg-alta/10 px-2 py-1 text-xs text-alta" data-testid={`certificado-${t.id}`}>
                    Certificado emitido em {formatarData(t.certificado.emitido_em)} · código <span className="num">{t.certificado.codigo}</span>
                  </p>
                )}
              </div>
              <ol className="flex-1 divide-y divide-borda/60">
                {t.aulas.map((a, i) => (
                  <li key={a.id}>
                    <Link href={`/aprender/${a.id}`} className="flex items-start gap-3 px-4 py-3 transition-colors hover:bg-painel-2">
                      <span
                        className={`num mt-0.5 inline-flex size-5 shrink-0 items-center justify-center rounded-full border text-[10px] ${
                          a.concluida ? "border-alta bg-alta/15 text-alta" : "border-borda-forte text-apagado"
                        }`}
                        aria-hidden="true"
                      >
                        {a.concluida ? "✓" : i + 1}
                      </span>
                      <span className="min-w-0">
                        <span className="block text-sm font-medium text-texto">{a.titulo}</span>
                        <span className="block text-[11px] text-apagado">
                          {a.minutos} min{a.concluida ? " · concluída" : ""}
                          {a.melhor_nota !== null ? ` · melhor nota ${Math.round(a.melhor_nota * 100)}%` : ""}
                        </span>
                      </span>
                    </Link>
                  </li>
                ))}
              </ol>
            </section>
          ))}
        </div>
      )}
    </main>
  );
}
