"use client";

import { negocio, type ComponenteSaude } from "@/lib/api/negocio";
import { formatarDataHora } from "@/lib/formato";
import { useDados } from "@/lib/useDados";
import { Carregando, ErroEstado } from "@/components/ui/Estado";
import { botao, painel } from "@/components/ui/estilos";

const NOMES: Record<string, string> = {
  banco: "Banco de dados",
  redis: "Redis",
  candles: "Candles (coletor)",
  ticks: "Ticks ao vivo",
  analise: "Motor de análise",
  backup: "Backup",
};
const COR = { ok: "bg-alta", alerta: "bg-alerta", falha: "bg-baixa" } as const;

function estado(c: ComponenteSaude): keyof typeof COR {
  if (!c.ok) return "falha";
  return c.alerta ? "alerta" : "ok";
}

function Detalhes({ c }: { c: ComponenteSaude }) {
  const { ok: _ok, alerta, erro, ...resto } = c;
  void _ok;
  return (
    <div className="mt-2 space-y-1 text-xs text-apagado">
      {erro && <p className="text-baixa">Erro: {erro}</p>}
      {alerta && <p className="text-alerta">{alerta}</p>}
      <pre className="num overflow-x-auto whitespace-pre-wrap">{JSON.stringify(resto, null, 1).replace(/[{}"]/g, "").trim()}</pre>
    </div>
  );
}

export function PainelSaude() {
  const { dados, erro, carregando, recarregar } = useDados("saude-admin", (s) => negocio.admin.saude(s));
  if (carregando) return <Carregando />;
  if (erro) return <ErroEstado mensagem={erro.message} aoTentarDeNovo={recarregar} />;
  const s = dados!;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3 text-sm">
        <span className={`inline-flex items-center gap-2 rounded-full px-3 py-1 font-semibold ${s.status === "ok" ? "bg-alta/15 text-alta" : s.status === "alerta" ? "bg-alerta/15 text-alerta" : "bg-baixa/15 text-baixa"}`}>
          <span className={`size-2 rounded-full ${COR[s.status]}`} aria-hidden="true" />
          {s.status === "ok" ? "Tudo funcionando" : s.status === "alerta" ? "Atenção" : "Falha"}
        </span>
        <span className="text-apagado">Versão <span className="num">{s.versao}</span> · {formatarDataHora(s.t)}</span>
        <button type="button" onClick={recarregar} className={botao.secundario}>Atualizar</button>
      </div>
      <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {Object.entries(s.componentes).map(([nome, c]) => (
          <li key={nome} className={`${painel} p-4`}>
            <p className="flex items-center gap-2 font-medium">
              <span className={`size-2.5 rounded-full ${COR[estado(c)]}`} aria-hidden="true" />
              {NOMES[nome] ?? nome}
              <span className="sr-only">: {estado(c)}</span>
            </p>
            <Detalhes c={c} />
          </li>
        ))}
      </ul>
      <p className="text-xs text-apagado">
        Para monitorar de fora (ex.: UptimeRobot, grátis), use o endereço público <span className="num">/api/saude</span>.
      </p>
    </div>
  );
}
