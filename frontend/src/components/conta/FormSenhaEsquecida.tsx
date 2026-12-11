"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { ErroApi } from "@/lib/api/cliente";
import { negocio, tokenDoFragmento } from "@/lib/api/negocio";
import { useHash } from "@/lib/navegador";
import { botao, campo, rotulo } from "@/components/ui/estilos";

function Erro({ texto }: { texto: string }) {
  return <p role="alert" className="rounded-md border border-baixa/30 bg-baixa/5 px-3 py-2 text-sm text-baixa">{texto}</p>;
}

export function FormEsqueci() {
  const [email, setEmail] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  async function enviar(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setErro(null);
    const endereco = email.trim();
    if (!endereco) return setErro("Informe o e-mail da conta.");
    if (!/^\S+@\S+\.\S+$/.test(endereco)) return setErro("Esse e-mail não parece válido. Confira e tente de novo.");
    setEnviando(true);
    try {
      setMsg((await negocio.esqueciSenha(endereco)).mensagem);
    } catch (err) {
      setErro(err instanceof ErroApi ? err.message : "Não foi possível enviar. Tente de novo.");
    } finally {
      setEnviando(false);
    }
  }

  if (msg) return <p role="status" className="text-sm text-suave">{msg}</p>;
  return (
    <form onSubmit={enviar} className="space-y-4" noValidate>
      <div>
        <label htmlFor="email" className={rotulo}>E-mail da conta</label>
        <input id="email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} className={campo} />
      </div>
      {erro && <Erro texto={erro} />}
      <button type="submit" disabled={enviando} className={`${botao.primario} w-full`}>
        {enviando ? "Enviando…" : "Enviar link"}
      </button>
    </form>
  );
}

export function FormRedefinir() {
  const token = tokenDoFragmento(useHash());
  const [senha, setSenha] = useState("");
  const [repetida, setRepetida] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [pronto, setPronto] = useState(false);
  const [enviando, setEnviando] = useState(false);

  async function enviar(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setErro(null);
    if (senha.length < 10) return setErro("A senha precisa ter pelo menos 10 caracteres.");
    if (senha !== repetida) return setErro("As senhas não conferem.");
    setEnviando(true);
    try {
      await negocio.redefinirSenha(token!, senha);
      setPronto(true);
    } catch (err) {
      setErro(err instanceof ErroApi ? err.message : "Não foi possível redefinir. Tente de novo.");
    } finally {
      setEnviando(false);
    }
  }

  if (!token) return <p className="text-sm text-suave">Abra o link que enviamos para o seu e-mail.</p>;
  if (pronto) {
    return (
      <div role="status">
        <p className="font-semibold text-alta">Senha alterada.</p>
        <p className="mt-2 text-sm text-suave">Por segurança, as sessões abertas foram encerradas.</p>
        <Link href="/login" className={`${botao.primario} mt-6`}>Entrar</Link>
      </div>
    );
  }
  return (
    <form onSubmit={enviar} className="space-y-4" noValidate>
      <div>
        <label htmlFor="senha" className={rotulo}>Nova senha (mínimo de 10 caracteres)</label>
        <input id="senha" type="password" autoComplete="new-password" value={senha} onChange={(e) => setSenha(e.target.value)} className={campo} />
      </div>
      <div>
        <label htmlFor="repetida" className={rotulo}>Repita a nova senha</label>
        <input id="repetida" type="password" autoComplete="new-password" value={repetida} onChange={(e) => setRepetida(e.target.value)} className={campo} />
      </div>
      {erro && <Erro texto={erro} />}
      <button type="submit" disabled={enviando} className={`${botao.primario} w-full`}>
        {enviando ? "Salvando…" : "Salvar nova senha"}
      </button>
    </form>
  );
}
