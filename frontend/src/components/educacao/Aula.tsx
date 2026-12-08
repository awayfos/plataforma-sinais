"use client";

import Link from "next/link";
import { useState } from "react";
import { apiEducacao, type Figura, type ProgressoAula } from "@/lib/api/educacao";
import { Markdown } from "@/lib/markdown";
import { useDados } from "@/lib/useDados";
import { Carregando } from "@/components/ui/Estado";
import { ErroEducacao, NOMES_NIVEL } from "./comum";
import { GraficoDidatico } from "./GraficoDidatico";
import { Quiz } from "./Quiz";

export function FiguraAula({ figura }: { figura: Figura | undefined }) {
  if (!figura) return null;
  return (
    <figure className="my-2 space-y-2">
      <GraficoDidatico figura={figura} />
      <figcaption className="text-xs leading-relaxed text-apagado">
        <span className="font-medium text-suave">{figura.titulo}.</span> {figura.legenda}
      </figcaption>
    </figure>
  );
}

export function Aula({ id }: { id: string }) {
  const { dados: aula, erro, carregando, recarregar } = useDados(`aula:${id}`, (s) => apiEducacao.aula(id, s));
  const [progresso, setProgresso] = useState<{ id: string; p: ProgressoAula } | null>(null);

  if (erro) {
    return (
      <main className="mx-auto w-full max-w-3xl px-4 py-6">
        <ErroEducacao erro={erro} aoTentarDeNovo={recarregar} />
      </main>
    );
  }
  if (!aula || carregando) {
    return (
      <main className="mx-auto w-full max-w-3xl px-4 py-6">
        <Carregando rotulo="Carregando aula…" linhas={8} />
      </main>
    );
  }
  const atual = progresso?.id === aula.id ? progresso.p : aula.progresso;

  return (
    <main className="mx-auto w-full max-w-3xl px-4 py-6 sm:px-6">
      <nav aria-label="Trilha" className="mb-4 text-xs text-apagado">
        <Link href="/aprender" className="hover:text-texto">
          Aprender
        </Link>{" "}
        / {NOMES_NIVEL[aula.trilha]} / aula {aula.ordem}
      </nav>
      <header className="mb-6 border-b border-borda pb-5">
        <h1 className="text-2xl font-semibold text-texto">{aula.titulo}</h1>
        <p className="mt-2 text-sm text-suave">{aula.descricao}</p>
        <p className="mt-2 text-[11px] text-apagado">
          {aula.minutos} min de leitura · versão {aula.versao} · atualizada em {aula.atualizado_em.split("-").reverse().join("/")}
          {atual?.concluida_em ? <span className="ml-2 text-alta">· concluída (melhor nota {Math.round(atual.melhor_nota * 100)}%)</span> : null}
        </p>
        <div className="mt-4 rounded-md border border-borda bg-painel p-4">
          <p className="text-[11px] font-semibold tracking-[0.12em] text-apagado uppercase">Nesta aula você vai</p>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-suave marker:text-ouro">
            {aula.objetivos.map((o) => (
              <li key={o}>{o}</li>
            ))}
          </ul>
        </div>
      </header>

      <article>
        <Markdown texto={aula.corpo} figura={(fid) => <FiguraAula figura={aula.figuras[fid]} />} />
      </article>

      <aside aria-labelledby="titulo-resumo" className="my-8 rounded-lg border border-ouro/40 bg-ouro/5 p-5" data-testid="cartao-resumo">
        <h2 id="titulo-resumo" className="text-[11px] font-semibold tracking-[0.12em] text-ouro uppercase">
          Cartão de resumo
        </h2>
        <ul className="mt-3 space-y-2">
          {aula.resumo.map((r) => (
            <li key={r} className="flex gap-2 text-sm text-texto">
              <span className="mt-[7px] size-1.5 shrink-0 rounded-full bg-ouro" aria-hidden="true" />
              {r}
            </li>
          ))}
        </ul>
      </aside>

      <Quiz key={aula.id} aula={aula} aoCorrigir={(r) => setProgresso({ id: aula.id, p: r.progresso })} />

      <section aria-labelledby="titulo-fontes" className="mt-8">
        <h2 id="titulo-fontes" className="text-sm font-semibold text-texto">
          Fontes consultadas
        </h2>
        <p className="mt-1 text-xs text-apagado">Texto escrito do zero, com as ideias destas fontes parafraseadas.</p>
        <ol className="mt-3 list-decimal space-y-1.5 pl-5 text-xs text-suave">
          {aula.fontes.map((f) => (
            <li key={f.url}>
              <a href={f.url} target="_blank" rel="noopener noreferrer" className="text-info underline-offset-2 hover:underline">
                {f.titulo}
              </a>{" "}
              — {f.editora}
            </li>
          ))}
        </ol>
      </section>

      <nav aria-label="Navegação entre aulas" className="mt-10 flex justify-between gap-3 border-t border-borda pt-4 text-sm">
        {aula.anterior ? (
          <Link href={`/aprender/${aula.anterior}`} className="text-suave hover:text-texto">
            ← Aula anterior
          </Link>
        ) : (
          <span />
        )}
        {aula.proxima ? (
          <Link href={`/aprender/${aula.proxima}`} className="text-ouro hover:text-ouro-claro">
            Próxima aula →
          </Link>
        ) : (
          <Link href="/treino" className="text-ouro hover:text-ouro-claro">
            Praticar no modo treino →
          </Link>
        )}
      </nav>
    </main>
  );
}
