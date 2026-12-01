"use client";

import { useState } from "react";
import { api } from "@/lib/api/endpoints";
import { paraErroApi } from "@/lib/api/cliente";
import {
  CAMPOS_IMPORTACAO,
  CORRETORAS,
  EXPIRACOES,
  type CampoImportacao,
  type Corretora,
  type Expiracao,
  type MapeamentoColunas,
  type PreferenciasDiario,
  type PreviaImportacao,
} from "@/lib/api/tipos";
import { dividirLinha } from "@/lib/dinheiro";
import { formatarDataHora, formatarMoeda } from "@/lib/formato";
import { ROTULO_EXPIRACAO } from "@/lib/sinais";
import { botao, campo, campoBase, rotulo, tabela } from "@/components/ui/estilos";
import { validarPrint } from "./FormOperacao";

const NOMES: Record<CampoImportacao, string> = {
  horario: "Horário da entrada *",
  ativo: "Ativo *",
  direcao: "Direção *",
  valor: "Valor *",
  expiracao: "Expiração",
  resultado: "Resultado ou lucro",
  payout: "Payout",
  preco_entrada: "Preço de entrada",
};

const MAPA_INICIAL: MapeamentoColunas = {
  colunas: { horario: 0, ativo: 1, direcao: 2, valor: 3 },
  cabecalho: true,
  expiracao_padrao: "5m",
};

/**
 * Importar histórico sem credenciais: cole a tabela copiada do histórico da corretora, mapeie as
 * colunas uma vez (fica salvo por corretora), veja a prévia linha a linha e confirme.
 */
export function Importar({ prefs, aoImportar }: { prefs: PreferenciasDiario | undefined; aoImportar: () => void }) {
  const [corretora, setCorretora] = useState<Corretora>(prefs?.corretora ?? "exnova");
  const [texto, setTexto] = useState("");
  const [mapas, setMapas] = useState<Record<string, MapeamentoColunas>>({});
  const mapa = mapas[corretora] ?? prefs?.mapeamentos?.[corretora] ?? MAPA_INICIAL;
  const [previa, setPrevia] = useState<PreviaImportacao | null>(null);
  const [printId, setPrintId] = useState<number | null>(null);
  const [mensagem, setMensagem] = useState<string | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  const primeira = texto.split(/\r?\n/).find((l) => l.trim()) ?? "";
  const colunas = primeira ? dividirLinha(primeira) : [];

  function mudarMapa(m: Partial<MapeamentoColunas>) {
    setMapas({ ...mapas, [corretora]: { ...mapa, ...m } });
    setPrevia(null);
  }

  async function chamar<T>(f: () => Promise<T>): Promise<T | null> {
    setErro(null);
    try {
      return await f();
    } catch (e) {
      setErro(paraErroApi(e).message);
      return null;
    }
  }

  async function enviarPrint(arquivo: File | undefined) {
    if (!arquivo) return;
    const problema = validarPrint(arquivo);
    if (problema) return setErro(problema);
    const p = await chamar(() => api.diario.enviarPrint(arquivo, arquivo.type));
    if (p) {
      setPrintId(p.id);
      setMensagem("Print guardado com as operações importadas. Leitura automática do print em breve: por enquanto, cole o texto da tabela.");
    }
  }

  return (
    <div className="space-y-4">
      <p className="text-xs leading-relaxed text-apagado">
        Abra o histórico de operações na corretora, selecione a tabela, copie (Ctrl+C) e cole abaixo. Nunca pedimos login, senha ou token da corretora.
        Uma extensão do navegador para importar com um clique está nos próximos passos.
      </p>
      <div className="grid gap-3 sm:grid-cols-3">
        <label>
          <span className={rotulo}>Corretora</span>
          <select className={campo} value={corretora} onChange={(e) => { setCorretora(e.target.value as Corretora); setPrevia(null); }}>
            {CORRETORAS.map((c) => (
              <option key={c.id} value={c.id}>{c.nome}</option>
            ))}
          </select>
        </label>
        <label className="sm:col-span-2">
          <span className={rotulo}>Print do histórico (PNG/JPEG, até 2 MB, opcional)</span>
          <input type="file" accept="image/png,image/jpeg" aria-label="Print do histórico" className="text-xs" onChange={(e) => void enviarPrint(e.target.files?.[0])} />
        </label>
      </div>
      <label className="block">
        <span className={rotulo}>Tabela copiada da corretora</span>
        <textarea
          aria-label="Tabela copiada da corretora"
          className={`${campo} h-36 font-mono text-xs`}
          value={texto}
          onChange={(e) => { setTexto(e.target.value); setPrevia(null); }}
          placeholder={"30/11/2026 12:00:05\tBTC/USD\tCompra\tR$ 10,00\t5 min\t+8,60"}
        />
      </label>
      {colunas.length > 0 && (
        <fieldset className="space-y-2">
          <legend className={rotulo}>Qual coluna é cada campo? (salvo para a {CORRETORAS.find((c) => c.id === corretora)?.nome})</legend>
          <div className="grid gap-2 sm:grid-cols-4">
            {CAMPOS_IMPORTACAO.map((c) => (
              <label key={c} className="text-xs">
                <span className="text-apagado">{NOMES[c]}</span>
                <select
                  aria-label={`Coluna de ${NOMES[c].replace(" *", "")}`}
                  className={`${campoBase} w-full py-1`}
                  value={mapa.colunas[c] ?? ""}
                  onChange={(e) => {
                    const novo = { ...mapa.colunas };
                    if (e.target.value === "") delete novo[c];
                    else novo[c] = Number(e.target.value);
                    mudarMapa({ colunas: novo });
                  }}
                >
                  <option value="">—</option>
                  {colunas.map((v, i) => (
                    <option key={i} value={i}>
                      {i + 1}: {v.slice(0, 24)}
                    </option>
                  ))}
                </select>
              </label>
            ))}
          </div>
          <div className="flex flex-wrap items-center gap-4 text-xs">
            <label className="flex items-center gap-1.5">
              <input type="checkbox" checked={mapa.cabecalho} onChange={(e) => mudarMapa({ cabecalho: e.target.checked })} />
              A primeira linha é o cabeçalho
            </label>
            <label className="flex items-center gap-1.5">
              Expiração quando não houver coluna
              <select aria-label="Expiração padrão" className={`${campoBase} py-1`} value={mapa.expiracao_padrao ?? ""} onChange={(e) => mudarMapa({ expiracao_padrao: (e.target.value || null) as Expiracao | null })}>
                <option value="">—</option>
                {EXPIRACOES.map((x) => (
                  <option key={x} value={x}>{ROTULO_EXPIRACAO[x]}</option>
                ))}
              </select>
            </label>
          </div>
        </fieldset>
      )}
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          className={botao.secundario}
          disabled={!texto.trim()}
          onClick={async () => setPrevia(await chamar(() => api.diario.previa({ corretora, texto, mapeamento: mapa })))}
        >
          Pré-visualizar
        </button>
        {previa && previa.validas > 0 && (
          <button
            type="button"
            className={botao.primario}
            onClick={async () => {
              const r = await chamar(() => api.diario.importar({ corretora, texto, mapeamento: mapa, print_id: printId }));
              if (r) {
                setMensagem(`${r.importadas} operação(ões) importada(s); ${r.ignoradas} ignorada(s).`);
                setPrevia(null);
                setTexto("");
                aoImportar();
              }
            }}
          >
            Confirmar importação de {previa.validas}
          </button>
        )}
      </div>
      {mensagem && <p role="status" className="text-xs text-alta">{mensagem}</p>}
      {erro && <p role="alert" className="text-xs text-baixa">{erro}</p>}
      {previa && (
        <div className="space-y-1">
          <p className="text-xs text-suave" data-testid="resumo-previa">
            {previa.validas} válida(s) · {previa.invalidas} com erro · {previa.duplicadas} duplicada(s)
          </p>
          <div className="overflow-x-auto">
            <table className={tabela.raiz}>
              <caption className="sr-only">Prévia da importação</caption>
              <thead className={tabela.cabeca}>
                <tr>
                  <th className={tabela.th}>Linha</th>
                  <th className={tabela.th}>Operação</th>
                  <th className={tabela.th}>Situação</th>
                </tr>
              </thead>
              <tbody>
                {previa.linhas.map((l) => (
                  <tr key={l.numero} className={tabela.linha}>
                    <td className={`${tabela.td} num`}>{l.numero}</td>
                    <td className={tabela.td}>
                      {l.dados ? (
                        <span className="num">
                          {formatarDataHora(l.dados.entrada_t)} · {l.dados.direcao} · {l.dados.simbolo} · {ROTULO_EXPIRACAO[l.dados.expiracao]} · {formatarMoeda(l.dados.valor_centavos)}
                          {l.dados.resultado ? ` · ${l.dados.resultado}` : ""}
                        </span>
                      ) : (
                        <span className="text-apagado">{l.colunas.join(" | ")}</span>
                      )}
                    </td>
                    <td className={`${tabela.td} text-xs ${l.valida ? "text-alta" : "text-baixa"}`}>{l.valida ? "OK" : l.erros.join("; ")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
