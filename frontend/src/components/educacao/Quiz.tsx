"use client";

import { useState } from "react";
import { paraErroApi } from "@/lib/api/cliente";
import { apiEducacao, type AulaPublica, type ResultadoQuiz } from "@/lib/api/educacao";
import { botao } from "@/components/ui/estilos";
import { ErroEstado } from "@/components/ui/Estado";
import { NOMES_NIVEL } from "./comum";

const LETRAS = ["A", "B", "C", "D", "E"];

/** Teste da aula. O gabarito não vem com a aula: a correção chega do servidor depois do envio. */
export function Quiz({ aula, aoCorrigir }: { aula: AulaPublica; aoCorrigir?: (r: ResultadoQuiz) => void }) {
  const [respostas, setRespostas] = useState<(number | null)[]>(() => aula.quiz.map(() => null));
  const [resultado, setResultado] = useState<ResultadoQuiz | null>(null);
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const completo = respostas.every((r) => r !== null);

  async function enviar() {
    if (!completo) return;
    setEnviando(true);
    setErro(null);
    try {
      const r = await apiEducacao.responderQuiz(aula.id, respostas as number[]);
      setResultado(r);
      aoCorrigir?.(r);
    } catch (e) {
      setErro(paraErroApi(e).mensagem);
    } finally {
      setEnviando(false);
    }
  }

  function refazer() {
    setResultado(null);
    setRespostas(aula.quiz.map(() => null));
  }

  return (
    <section aria-labelledby="titulo-quiz" className="rounded-lg border border-borda bg-painel p-5">
      <h2 id="titulo-quiz" className="text-base font-semibold text-texto">
        Teste da aula
      </h2>
      <p className="mt-1 text-xs text-apagado">Responda as {aula.quiz.length} perguntas. Com 70% de acerto a aula fica concluída.</p>

      <ol className="mt-4 space-y-5">
        {aula.quiz.map((p, i) => {
          const correcao = resultado?.correcao[i];
          return (
            <li key={i}>
              <fieldset>
                <legend className="text-sm font-medium text-texto">
                  {i + 1}. {p.pergunta}
                </legend>
                <div className="mt-2 space-y-1.5">
                  {p.alternativas.map((alt, j) => {
                    const marcada = respostas[i] === j;
                    const certa = correcao?.correta === j;
                    const errada = correcao && marcada && !correcao.acertou;
                    return (
                      <label
                        key={j}
                        className={`flex cursor-pointer items-start gap-2 rounded-md border px-3 py-2 text-sm transition-colors ${
                          certa
                            ? "border-alta/60 bg-alta/10 text-texto"
                            : errada
                              ? "border-baixa/60 bg-baixa/10 text-texto"
                              : marcada
                                ? "border-ouro/60 bg-ouro/5 text-texto"
                                : "border-borda text-suave hover:border-borda-forte"
                        }`}
                      >
                        <input
                          type="radio"
                          name={`pergunta-${i}`}
                          className="mt-1 accent-[#d6ad5c]"
                          checked={marcada}
                          disabled={!!resultado}
                          onChange={() => setRespostas((r) => r.map((v, k) => (k === i ? j : v)))}
                        />
                        <span>
                          <span className="num mr-1.5 text-apagado">{LETRAS[j]})</span>
                          {alt}
                        </span>
                      </label>
                    );
                  })}
                </div>
                {correcao && (
                  <p className={`mt-2 text-xs leading-relaxed ${correcao.acertou ? "text-alta" : "text-baixa"}`} data-testid={`explicacao-${i}`}>
                    {correcao.acertou ? "Correto. " : `Resposta certa: ${LETRAS[correcao.correta]}. `}
                    <span className="text-suave">{correcao.explicacao}</span>
                  </p>
                )}
              </fieldset>
            </li>
          );
        })}
      </ol>

      {erro && (
        <div className="mt-4">
          <ErroEstado mensagem={erro} />
        </div>
      )}

      {resultado ? (
        <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-borda pt-4" role="status">
          <p className="text-sm text-texto">
            <span className="num font-semibold">
              {resultado.acertos}/{resultado.total}
            </span>{" "}
            ({Math.round(resultado.nota * 100)}%) ·{" "}
            {resultado.aprovada ? <span className="text-alta">Aula concluída</span> : <span className="text-alerta">Abaixo de 70%: revise e tente de novo</span>}
            {resultado.certificado_novo && (
              <span className="ml-2 text-ouro">
                · Certificado da trilha {NOMES_NIVEL[resultado.certificado_novo.trilha]} emitido ({resultado.certificado_novo.codigo})
              </span>
            )}
          </p>
          <button type="button" onClick={refazer} className={botao.secundario}>
            Refazer o teste
          </button>
        </div>
      ) : (
        <div className="mt-5 border-t border-borda pt-4">
          <button type="button" onClick={() => void enviar()} disabled={!completo || enviando} className={botao.primario}>
            {enviando ? "Corrigindo…" : "Enviar respostas"}
          </button>
        </div>
      )}
    </section>
  );
}
