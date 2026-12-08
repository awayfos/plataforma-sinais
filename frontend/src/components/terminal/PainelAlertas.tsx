"use client";

import { useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import { api } from "@/lib/api/endpoints";
import type { AlertaUsuario, Analise, SituacoesAgora, TipoAlerta } from "@/lib/api/tipos";
import { avaliarAlerta, type EstadoMercado } from "@/lib/alertas";
import { assinarAvisos, dispensarAviso, emitirAviso, lerAvisos, pedirPermissaoNotificacao, permissaoNotificacao } from "@/lib/notificar";
import { assinarPrecos, lerPreco } from "@/lib/precos";
import { useDados } from "@/lib/useDados";
import { useCanal } from "@/lib/ws/ProvedorTempoReal";
import { campoBase, tituloPainel } from "@/components/ui/estilos";

const ROTULO_TIPO: Record<TipoAlerta, string> = {
  preco: "Preço",
  situacao: "Situação detectada",
  regiao: "Preço chegando em região forte",
  rompimento: "Rompimento de estrutura",
};

/** Toasts dos alertas (região viva: leitores de tela anunciam). */
export function Avisos() {
  const avisos = useSyncExternalStore(assinarAvisos, lerAvisos, lerAvisos);
  if (avisos.length === 0) return null;
  return (
    <div className="pointer-events-none fixed right-3 bottom-16 z-50 flex max-w-sm flex-col gap-2" role="status" aria-live="polite">
      {avisos.map((a) => (
        <div key={a.id} className="pointer-events-auto flex items-start gap-2 rounded border border-ouro/40 bg-painel px-3 py-2 text-[13px] text-texto shadow-lg" data-testid="aviso-alerta">
          <span className="flex-1">{a.mensagem}</span>
          <button type="button" onClick={() => dispensarAviso(a.id)} className="text-apagado hover:text-texto" aria-label="Dispensar aviso">
            ×
          </button>
        </div>
      ))}
    </div>
  );
}

/** Avalia os alertas de UM ativo na aba aberta (preço, análise e situações ao vivo). */
function AvaliadorAtivo({ simbolo, alertas, aoDisparar }: { simbolo: string; alertas: AlertaUsuario[]; aoDisparar: (a: AlertaUsuario) => void }) {
  const analise = useRef<Analise | null>(null);
  const situacoes = useRef<SituacoesAgora | null>(null);
  const anterior = useRef<number | null>(null);
  const vistas = useRef(new Set<string>());
  const alertasRef = useRef(alertas);
  useEffect(() => {
    alertasRef.current = alertas;
  });
  const avaliar = (preco: number | null) => {
    const estado: EstadoMercado = { preco, precoAnterior: anterior.current, analise: analise.current, situacoes: situacoes.current };
    for (const a of alertasRef.current) {
      const msg = avaliarAlerta(a, estado, vistas.current);
      if (msg) {
        emitirAviso(msg);
        aoDisparar(a);
      }
    }
  };
  useCanal(`analise:${simbolo}` as const, (d) => {
    analise.current = d;
    avaliar(Number(lerPreco(simbolo)?.preco ?? NaN) || null);
  });
  useCanal(`situacoes:${simbolo}` as const, (d) => {
    situacoes.current = d;
    avaliar(Number(lerPreco(simbolo)?.preco ?? NaN) || null);
  });
  const p = useSyncExternalStore(assinarPrecos, () => lerPreco(simbolo), () => undefined);
  useEffect(() => {
    if (!p) return;
    const valor = Number(p.preco);
    if (!Number.isFinite(valor)) return;
    avaliar(valor);
    anterior.current = valor;
    // eslint-disable-next-line react-hooks/exhaustive-deps -- avalia a cada tick de preço
  }, [p?.seq]);
  return null;
}

export function PainelAlertas({ simbolo }: { simbolo: string }) {
  const [versao, setVersao] = useState(0);
  const q = useDados<AlertaUsuario[]>(`alertas:${versao}`, (s) => api.alertas.listar(s));
  const [erro, setErro] = useState<string | null>(null);
  const [tipo, setTipo] = useState<TipoAlerta>("preco");
  const [nivel, setNivel] = useState("");
  const [sentido, setSentido] = useState<"acima" | "abaixo">("acima");
  const [permissao, setPermissao] = useState(permissaoNotificacao());
  const alertas = useMemo(() => q.dados ?? [], [q.dados]);
  const porAtivo = useMemo(() => {
    const m = new Map<string, AlertaUsuario[]>();
    for (const a of alertas.filter((x) => x.ativo)) m.set(a.simbolo, [...(m.get(a.simbolo) ?? []), a]);
    return m;
  }, [alertas]);

  async function criar() {
    setErro(null);
    try {
      const parametros: Record<string, unknown> =
        tipo === "preco" ? { nivel: Number(nivel.replace(",", ".")), sentido } : tipo === "regiao" ? { margem_atr: 0.5 } : tipo === "situacao" ? { variacao: null } : {};
      await api.alertas.criar({ simbolo, tipo, parametros });
      setNivel("");
      setVersao((v) => v + 1);
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Não foi possível criar o alerta.");
    }
  }

  return (
    <section className="border-t border-borda px-4 py-3" aria-label="Alertas" data-testid="painel-alertas">
      <h3 className={`${tituloPainel} mb-2`}>Alertas</h3>
      {[...porAtivo.entries()].map(([s, lista]) => (
        <AvaliadorAtivo
          key={s}
          simbolo={s}
          alertas={lista}
          aoDisparar={(a) => {
            void api.alertas.disparado(a.id).then(() => setVersao((v) => v + 1)).catch(() => {});
          }}
        />
      ))}
      <div className="flex flex-wrap items-end gap-2 text-[12px]">
        <label className="flex flex-col gap-0.5 text-apagado">
          Tipo
          <select className={campoBase} value={tipo} onChange={(e) => setTipo(e.target.value as TipoAlerta)}>
            {(Object.keys(ROTULO_TIPO) as TipoAlerta[]).map((t) => (
              <option key={t} value={t}>
                {ROTULO_TIPO[t]}
              </option>
            ))}
          </select>
        </label>
        {tipo === "preco" && (
          <>
            <label className="flex flex-col gap-0.5 text-apagado">
              Nível
              <input className={`${campoBase} w-28`} inputMode="decimal" value={nivel} onChange={(e) => setNivel(e.target.value)} aria-label="Nível de preço" />
            </label>
            <label className="flex flex-col gap-0.5 text-apagado">
              Sentido
              <select className={campoBase} value={sentido} onChange={(e) => setSentido(e.target.value as "acima" | "abaixo")}>
                <option value="acima">Cruzar acima</option>
                <option value="abaixo">Cruzar abaixo</option>
              </select>
            </label>
          </>
        )}
        <button type="button" className="rounded border border-ouro/50 px-2 py-1 text-ouro hover:bg-ouro/10" onClick={() => void criar()}>
          Criar alerta em {simbolo}
        </button>
      </div>
      {erro && <p className="mt-1 text-[11px] text-baixa" role="alert">{erro}</p>}
      <ul className="mt-2 space-y-1 text-[12px]" data-testid="lista-alertas">
        {alertas.map((a) => (
          <li key={a.id} className="flex items-center justify-between gap-2">
            <span className={a.ativo ? "text-texto" : "text-apagado"}>
              {a.simbolo} · {ROTULO_TIPO[a.tipo]}
              {a.tipo === "preco" ? ` ${String(a.parametros.sentido)} de ${String(a.parametros.nivel)}` : ""}
              {!a.ativo && " (já disparou)"}
            </span>
            <button type="button" className="text-apagado hover:text-baixa" onClick={() => void api.alertas.remover(a.id).then(() => setVersao((v) => v + 1))} aria-label={`Remover alerta ${ROTULO_TIPO[a.tipo]}`}>
              remover
            </button>
          </li>
        ))}
        {alertas.length === 0 && <li className="text-apagado">Nenhum alerta. Eles avisam aqui (toast, som e notificação) enquanto esta aba estiver aberta.</li>}
      </ul>
      {permissao === "default" && (
        <button type="button" className="mt-2 text-[11px] text-info underline" onClick={() => void pedirPermissaoNotificacao().then(setPermissao)}>
          Permitir notificações do navegador
        </button>
      )}
      <p className="mt-1 text-[10px] text-apagado">Avisos só com a aba aberta; push com o navegador fechado ainda não existe.</p>
    </section>
  );
}
