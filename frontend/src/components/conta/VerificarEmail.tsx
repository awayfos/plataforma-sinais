"use client";

import Link from "next/link";
import { negocio, tokenDoFragmento } from "@/lib/api/negocio";
import { useHash } from "@/lib/navegador";
import { useDados } from "@/lib/useDados";
import { botao } from "@/components/ui/estilos";

export function VerificarEmail() {
  const token = tokenDoFragmento(useHash());
  const r = useDados(token ? `verificar:${token}` : null, () => negocio.verificarEmail(token!).then(() => true));
  if (!token) {
    return <p className="text-sm text-suave">Abra o link que enviamos para o seu e-mail (ele contém o código de confirmação).</p>;
  }
  if (r.carregando) return <p role="status" className="text-sm text-apagado">Confirmando…</p>;
  if (r.erro) {
    return (
      <p role="alert" className="rounded-md border border-baixa/30 bg-baixa/5 px-3 py-2 text-sm text-baixa">
        {r.erro.message}
      </p>
    );
  }
  return (
    <div role="status">
      <p className="font-semibold text-alta">E-mail confirmado.</p>
      <p className="mt-2 text-sm text-suave">Agora é só entrar e escolher o seu plano.</p>
      <div className="mt-6 flex gap-3">
        <Link href="/login?proximo=%2Fminha-assinatura" className={botao.primario}>Entrar</Link>
        <Link href="/precos" className={botao.secundario}>Ver planos</Link>
      </div>
    </div>
  );
}
