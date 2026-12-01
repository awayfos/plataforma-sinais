"use client";

import { useState } from "react";
import { api } from "@/lib/api/endpoints";
import { paraErroApi } from "@/lib/api/cliente";
import { agoraServidor } from "@/lib/relogio";
import { useAgora } from "@/lib/useAgora";
import { useDados } from "@/lib/useDados";
import { AlertaRisco } from "@/components/risco/AlertaRisco";
import { Carregando, ErroEstado } from "@/components/ui/Estado";
import { botao, painel } from "@/components/ui/estilos";
import { EstatisticasDiario } from "./EstatisticasDiario";
import { FormOperacao } from "./FormOperacao";
import { Importar } from "./Importar";
import { ListaOperacoes } from "./ListaOperacoes";
import { PreferenciasDiario } from "./PreferenciasDiario";
import { RelatorioSemanal } from "./RelatorioSemanal";

const ABAS = [
  { id: "operacoes", rotulo: "Operações" },
  { id: "estatisticas", rotulo: "Estatísticas" },
  { id: "importar", rotulo: "Importar histórico" },
  { id: "preferencias", rotulo: "Preferências" },
] as const;
type Aba = (typeof ABAS)[number]["id"];

export function Diario() {
  const [aba, setAba] = useState<Aba>("operacoes");
  const [versao, setVersao] = useState(0);
  const [novo, setNovo] = useState(false);
  const [erroApagar, setErroApagar] = useState<string | null>(null);
  const agora = agoraServidor(useAgora(5_000));
  // Atualiza a cada 30 s para mostrar os resultados liquidados no vencimento.
  const ciclo = versao + Math.floor(agora / 30_000);
  const ops = useDados("diario:operacoes", (s) => api.diario.operacoes({}, s), ciclo);
  const est = useDados(aba === "estatisticas" ? "diario:estatisticas" : null, (s) => api.diario.estatisticas({}, s), ciclo);
  const semana = useDados("diario:semana", (s) => api.diario.relatorioSemanal(s), ciclo);
  const prefs = useDados("diario:prefs", (s) => api.diario.preferencias(s), versao);
  const mudou = () => setVersao((v) => v + 1);

  return (
    <main className="mx-auto w-full max-w-6xl space-y-4 px-4 py-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold tracking-tight">Diário de operações</h1>
          <p className="mt-1 max-w-2xl text-xs leading-relaxed text-apagado">
            Suas operações, registradas com um toque em “Entrei” no terminal. O resultado sai sozinho no vencimento pelo preço da Binance (a corretora pode
            diferir); você pode corrigir. Só você vê este diário.
          </p>
        </div>
        <a className={botao.secundario} href={api.diario.urlCsv} download>
          Exportar CSV
        </a>
      </div>
      <AlertaRisco revalidar={ciclo} />
      {semana.dados && <RelatorioSemanal r={semana.dados} />}
      <div role="tablist" aria-label="Seções do diário" className="flex gap-1 border-b border-borda">
        {ABAS.map((a) => (
          <button
            key={a.id}
            type="button"
            role="tab"
            id={`aba-${a.id}`}
            aria-selected={aba === a.id}
            aria-controls={`painel-${a.id}`}
            tabIndex={aba === a.id ? 0 : -1}
            onClick={() => setAba(a.id)}
            onKeyDown={(e) => {
              const i = ABAS.findIndex((x) => x.id === aba);
              if (e.key === "ArrowRight") setAba(ABAS[(i + 1) % ABAS.length]!.id);
              if (e.key === "ArrowLeft") setAba(ABAS[(i + ABAS.length - 1) % ABAS.length]!.id);
            }}
            className={`rounded-t px-3 py-1.5 text-[13px] font-medium ${aba === a.id ? "bg-painel-2 text-texto" : "text-apagado hover:text-suave"}`}
          >
            {a.rotulo}
          </button>
        ))}
      </div>
      <div role="tabpanel" id={`painel-${aba}`} aria-labelledby={`aba-${aba}`}>
      {aba === "operacoes" && (
        <section className="space-y-3">
          <button type="button" className={botao.fantasma} onClick={() => setNovo(!novo)} aria-expanded={novo}>
            {novo ? "Fechar lançamento manual" : "+ Lançar operação manualmente"}
          </button>
          {novo && (
            <div className={`${painel} p-3`}>
              <FormOperacao corretoraPadrao={prefs.dados?.corretora ?? "exnova"} aoSalvar={mudou} />
            </div>
          )}
          {ops.erro ? (
            <ErroEstado mensagem={ops.erro.message} aoTentarDeNovo={ops.recarregar} />
          ) : !ops.dados ? (
            <Carregando />
          ) : (
            <ListaOperacoes operacoes={ops.dados} agora={agora} aoMudar={mudou} />
          )}
        </section>
      )}
      {aba === "estatisticas" &&
        (est.erro ? <ErroEstado mensagem={est.erro.message} /> : est.dados ? <EstatisticasDiario r={est.dados} /> : <Carregando />)}
      {aba === "importar" && <Importar prefs={prefs.dados} aoImportar={mudou} />}
      {aba === "preferencias" && (
        <section className="space-y-6">
          {prefs.dados ? <PreferenciasDiario prefs={prefs.dados} aoSalvar={mudou} /> : <Carregando />}
          <div className="border-t border-borda pt-4">
            <button
              type="button"
              className={botao.perigo}
              onClick={async () => {
                if (!window.confirm("Apagar todo o seu diário (operações, prints e preferências)? Não dá para desfazer.")) return;
                try {
                  await api.diario.apagarTudo();
                  mudou();
                } catch (e) {
                  setErroApagar(paraErroApi(e).message);
                }
              }}
            >
              Apagar todo o meu diário
            </button>
            {erroApagar && <p role="alert" className="mt-1 text-xs text-baixa">{erroApagar}</p>}
          </div>
        </section>
      )}
      </div>
    </main>
  );
}
