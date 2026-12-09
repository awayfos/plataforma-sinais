"use client";

import { useState } from "react";
import { Carregando, ErroEstado } from "@/components/ui/Estado";
import { botao, campo, painel, rotulo } from "@/components/ui/estilos";
import { ErroApi } from "@/lib/api/cliente";
import { telegram } from "@/lib/api/telegram";
import { formatarDataHora } from "@/lib/formato";
import { useDados } from "@/lib/useDados";

const ROTULO_STATUS = { agendado: "Agendado", enviado: "Enviado", cancelado: "Cancelado", falhou: "Falhou" } as const;

/** O backend devolve o HTML do Telegram (texto escapado + <i>); mostra só o texto, sem injetar HTML. */
function textoDaPrevia(html: string): string {
  return new DOMParser().parseFromString(html, "text/html").body.textContent ?? "";
}

function Compositor({ aoAgendar }: { aoAgendar: () => void }) {
  const [texto, setTexto] = useState("");
  const [quando, setQuando] = useState("");
  const [previa, setPrevia] = useState<string | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  async function ver() {
    setErro(null);
    try {
      setPrevia((await telegram.admin.previa(texto)).html);
    } catch (e) {
      setErro(e instanceof ErroApi ? e.message : "Não foi possível gerar a prévia.");
    }
  }

  async function agendar() {
    setErro(null);
    try {
      await telegram.admin.agendar(texto, quando ? new Date(quando).getTime() : null);
      setTexto("");
      setQuando("");
      setPrevia(null);
      aoAgendar();
    } catch (e) {
      setErro(e instanceof ErroApi ? e.message : "Não foi possível agendar.");
    }
  }

  return (
    <section className={`${painel} space-y-3 p-5`} aria-labelledby="t-compor">
      <h2 id="t-compor" className="text-sm font-semibold">
        Novo post no canal
      </h2>
      <div>
        <label htmlFor="post-texto" className={rotulo}>
          Texto (sem formatação; o aviso de risco é acrescentado)
        </label>
        <textarea id="post-texto" rows={5} maxLength={3500} value={texto} onChange={(e) => setTexto(e.target.value)} className={campo} />
      </div>
      <div>
        <label htmlFor="post-quando" className={rotulo}>
          Enviar em (vazio = agora)
        </label>
        <input id="post-quando" type="datetime-local" value={quando} onChange={(e) => setQuando(e.target.value)} className={campo} />
      </div>
      {erro && <p role="alert" className="text-xs text-baixa">{erro}</p>}
      <div className="flex gap-2">
        <button type="button" className={botao.secundario} disabled={!texto.trim()} onClick={() => void ver()}>
          Pré-visualizar
        </button>
        <button type="button" className={botao.primario} disabled={!texto.trim()} onClick={() => void agendar()}>
          {quando ? "Agendar" : "Publicar agora"}
        </button>
      </div>
      {previa && (
        <div aria-label="Prévia do post" className="rounded-md border border-borda-forte bg-fundo p-3 text-sm whitespace-pre-wrap">
          {textoDaPrevia(previa)}
        </div>
      )}
    </section>
  );
}

export function PainelTelegram() {
  const status = useDados("telegram-admin", (s) => telegram.admin.status(s));
  const posts = useDados("telegram-posts", (s) => telegram.admin.posts(s));
  if (status.carregando) return <Carregando />;
  if (status.erro) return <ErroEstado mensagem={status.erro.message} aoTentarDeNovo={status.recarregar} />;
  const s = status.dados!;

  return (
    <div className="space-y-4">
      <section className={`${painel} p-5 text-sm`} aria-labelledby="t-status">
        <h2 id="t-status" className="mb-2 text-sm font-semibold">
          Estado do serviço
        </h2>
        {s.ativo ? (
          <ul className="space-y-1 text-suave">
            <li>Ativo (modo {s.modo === "webhook" ? "webhook" : "long polling"}) como @{s.bot}</li>
            <li>Canal: {s.canal_configurado ? "configurado" : "não configurado (SINAIS_TELEGRAM_CANAL_ID)"}</li>
            <li>Avisos ao admin: {s.admin_configurado ? "configurados" : "não configurados (SINAIS_TELEGRAM_ADMIN_CHAT_ID)"}</li>
          </ul>
        ) : (
          <p role="status" className="rounded-md bg-fundo p-3 text-alerta">
            {s.aviso} O passo a passo está em docs/TELEGRAM.md.
          </p>
        )}
      </section>

      <Compositor aoAgendar={posts.recarregar} />

      <section className={`${painel} p-5`} aria-labelledby="t-posts">
        <h2 id="t-posts" className="mb-3 text-sm font-semibold">
          Posts compostos
        </h2>
        {posts.dados && posts.dados.length === 0 && <p className="text-sm text-apagado">Nenhum post ainda.</p>}
        <ul className="space-y-2 text-sm">
          {(posts.dados ?? []).map((p) => (
            <li key={p.id} className="flex items-start justify-between gap-3 rounded-md bg-fundo p-3">
              <div className="min-w-0">
                <p className="truncate">{p.texto}</p>
                <p className="text-xs text-apagado">
                  {ROTULO_STATUS[p.status]} · {formatarDataHora(p.agendado_para)}
                </p>
              </div>
              {p.status === "agendado" && (
                <button type="button" className={botao.perigo} onClick={() => void telegram.admin.cancelar(p.id).then(posts.recarregar)}>
                  Cancelar
                </button>
              )}
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
