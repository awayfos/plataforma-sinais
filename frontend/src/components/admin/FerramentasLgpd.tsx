"use client";

import { useState, type FormEvent } from "react";
import { ErroApi } from "@/lib/api/cliente";
import { api } from "@/lib/api/endpoints";
import { negocio } from "@/lib/api/negocio";
import type { UsuarioAdmin } from "@/lib/api/tipos";
import { baixarJson } from "@/components/conta/MinhaAssinatura";
import { botao, campo, campoBase, painel, rotulo } from "@/components/ui/estilos";

export function FerramentasLgpd() {
  const [busca, setBusca] = useState("");
  const [lista, setLista] = useState<UsuarioAdmin[] | null>(null);
  const [alvo, setAlvo] = useState<UsuarioAdmin | null>(null);
  const [confirmacao, setConfirmacao] = useState("");
  const [msg, setMsg] = useState<{ tipo: "ok" | "erro"; texto: string } | null>(null);

  async function buscar(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setMsg(null);
    setAlvo(null);
    setLista(await api.admin.usuarios({ busca: busca.trim() }));
  }

  async function exportar(u: UsuarioAdmin) {
    try {
      baixarJson(`lgpd-usuario-${u.id}.json`, await negocio.admin.exportar(u.id));
      setMsg({ tipo: "ok", texto: `Dados de ${u.email} exportados (registrado na auditoria).` });
    } catch (e) {
      setMsg({ tipo: "erro", texto: e instanceof ErroApi ? e.message : "Falha ao exportar." });
    }
  }

  async function anonimizar(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!alvo) return;
    try {
      await negocio.admin.anonimizar(alvo.id, confirmacao.trim());
      setMsg({ tipo: "ok", texto: "Conta anonimizada (registrado na auditoria). Pagamentos foram mantidos sem dados pessoais." });
      setAlvo(null);
      setLista(null);
      setConfirmacao("");
    } catch (err) {
      setMsg({ tipo: "erro", texto: err instanceof ErroApi ? err.message : "Falha ao anonimizar." });
    }
  }

  return (
    <div className="space-y-4">
      <p className="max-w-2xl text-sm text-suave">
        Atenda pedidos de titulares (LGPD, art. 18): exporte os dados de uma pessoa em JSON ou anonimize a conta quando
        ela pedir a exclusão. Toda ação fica na auditoria (sem o e-mail, para não desfazer a anonimização).
      </p>
      <form onSubmit={(e) => void buscar(e)} className="flex flex-wrap items-end gap-2">
        <div>
          <label htmlFor="busca-lgpd" className={rotulo}>E-mail ou nome</label>
          <input id="busca-lgpd" value={busca} onChange={(e) => setBusca(e.target.value)} className={`${campoBase} w-72 py-1.5`} />
        </div>
        <button type="submit" className={botao.secundario}>Buscar</button>
      </form>
      {msg && (
        <p role={msg.tipo === "erro" ? "alert" : "status"} className={`rounded-md px-3 py-2 text-sm ${msg.tipo === "erro" ? "bg-baixa/10 text-baixa" : "bg-alta/10 text-alta"}`}>
          {msg.texto}
        </p>
      )}
      {lista && (
        <ul className={`${painel} divide-y divide-borda`}>
          {lista.length === 0 && <li className="p-3 text-sm text-apagado">Ninguém encontrado.</li>}
          {lista.map((u) => (
            <li key={u.id} className="flex flex-wrap items-center gap-3 p-3 text-sm">
              <span className="min-w-0 flex-1 truncate">
                {u.nome} · <span className="text-apagado">{u.email}</span>
                {u.papel === "admin" && <span className="ml-2 text-xs text-ouro">admin</span>}
              </span>
              <button type="button" onClick={() => void exportar(u)} className={botao.secundario}>Exportar dados</button>
              {u.papel !== "admin" && (
                <button type="button" onClick={() => { setAlvo(u); setConfirmacao(""); }} className={botao.perigo}>
                  Anonimizar…
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      {alvo && (
        <form onSubmit={(e) => void anonimizar(e)} className={`${painel} max-w-lg space-y-3 border-baixa/40 p-4`}>
          <p className="text-sm">
            Anonimizar <strong>{alvo.email}</strong>? A conta é desativada, nome e e-mail são apagados, sessões encerradas e
            IPs removidos. <strong className="text-baixa">Não dá para desfazer.</strong>
          </p>
          <div>
            <label htmlFor="confirma-lgpd" className={rotulo}>Digite o e-mail da conta para confirmar</label>
            <input id="confirma-lgpd" value={confirmacao} onChange={(e) => setConfirmacao(e.target.value)} className={campo} />
          </div>
          <div className="flex gap-2">
            <button type="submit" className={botao.perigo}>Anonimizar definitivamente</button>
            <button type="button" onClick={() => setAlvo(null)} className={botao.fantasma}>Cancelar</button>
          </div>
        </form>
      )}
    </div>
  );
}
