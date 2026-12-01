"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { ErroApi } from "@/lib/api/cliente";
import { negocio } from "@/lib/api/negocio";
import { useDados } from "@/lib/useDados";
import { botao, campo, rotulo } from "@/components/ui/estilos";

export function FormCadastro() {
  const config = useDados("config", (s) => negocio.config(s));
  const [nome, setNome] = useState("");
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [aceite, setAceite] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  const [enviado, setEnviado] = useState<string | null>(null);

  async function enviar(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setErro(null);
    if (senha.length < 10) {
      setErro("A senha precisa ter pelo menos 10 caracteres.");
      return;
    }
    if (!aceite) {
      setErro("Para criar a conta, aceite os Termos de Uso e a Política de Privacidade.");
      return;
    }
    setEnviando(true);
    try {
      const r = await negocio.cadastrar({ nome: nome.trim(), email: email.trim(), senha, aceite_termos: true });
      setEnviado(r.mensagem);
    } catch (err) {
      setErro(err instanceof ErroApi ? err.message : "Não foi possível criar a conta. Tente de novo.");
    } finally {
      setEnviando(false);
    }
  }

  if (config.dados && !config.dados.cadastro) {
    return (
      <p role="status" className="rounded-md border border-borda bg-painel p-4 text-sm text-suave">
        O cadastro pelo site está temporariamente indisponível. Fale com o suporte para criar sua conta.
      </p>
    );
  }

  if (enviado) {
    return (
      <div role="status" className="rounded-md border border-alta/30 bg-alta/5 p-5">
        <p className="font-semibold text-alta">Quase lá! Confira seu e-mail.</p>
        <p className="mt-2 text-sm text-suave">{enviado}</p>
        <p className="mt-4 text-sm text-suave">
          Depois de confirmar, <Link href="/login" className="text-ouro underline-offset-2 hover:underline">entre na sua conta</Link>{" "}
          e escolha o plano.
        </p>
      </div>
    );
  }

  return (
    <form onSubmit={enviar} noValidate className="space-y-4">
      <div>
        <label htmlFor="nome" className={rotulo}>Nome</label>
        <input id="nome" autoComplete="name" required maxLength={120} value={nome} onChange={(e) => setNome(e.target.value)} className={campo} />
      </div>
      <div>
        <label htmlFor="email" className={rotulo}>E-mail</label>
        <input id="email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} className={campo} />
      </div>
      <div>
        <label htmlFor="senha" className={rotulo}>Senha (mínimo de 10 caracteres)</label>
        <input id="senha" type="password" autoComplete="new-password" required minLength={10} value={senha} onChange={(e) => setSenha(e.target.value)} className={campo} />
      </div>
      <label className="flex items-start gap-2.5 text-sm text-suave">
        <input type="checkbox" checked={aceite} onChange={(e) => setAceite(e.target.checked)} className="mt-1 accent-[var(--color-ouro)]" />
        <span>
          Tenho 18 anos ou mais, li e aceito os <Link href="/termos" target="_blank" className="text-ouro">Termos de Uso</Link> e a{" "}
          <Link href="/privacidade" target="_blank" className="text-ouro">Política de Privacidade</Link>, e estou ciente do{" "}
          <Link href="/aviso-de-risco" target="_blank" className="text-ouro">Aviso de Risco</Link>.
        </span>
      </label>
      {erro && (
        <p role="alert" className="rounded-md border border-baixa/30 bg-baixa/5 px-3 py-2 text-sm text-baixa">{erro}</p>
      )}
      <button type="submit" disabled={enviando} className={`${botao.primario} w-full`}>
        {enviando ? "Criando…" : "Criar conta"}
      </button>
      <p className="text-center text-sm text-apagado">
        Já tem conta? <Link href="/login" className="text-ouro underline-offset-2 hover:underline">Entrar</Link>
      </p>
    </form>
  );
}
