"use client";

import { useState } from "react";
import { ErroApi } from "@/lib/api/cliente";
import { negocio } from "@/lib/api/negocio";
import { botao } from "@/components/ui/estilos";

export function AvisoVerificacao({ email }: { email: string }) {
  const [msg, setMsg] = useState<string | null>(null);
  async function reenviar() {
    try {
      await negocio.reenviarVerificacao();
      setMsg("Enviamos um novo link. Confira a caixa de entrada e o spam.");
    } catch (e) {
      setMsg(e instanceof ErroApi ? e.message : "Não foi possível reenviar agora.");
    }
  }
  return (
    <div role="status" className="rounded-md border border-alerta/40 bg-alerta/10 p-4 text-sm">
      <p className="font-semibold text-alerta">Confirme seu e-mail para assinar</p>
      <p className="mt-1 text-suave">Enviamos um link de confirmação para <strong className="text-texto">{email}</strong>.</p>
      <button type="button" onClick={() => void reenviar()} className={`${botao.secundario} mt-3`}>
        Reenviar e-mail
      </button>
      {msg && <p className="mt-2 text-xs text-suave">{msg}</p>}
    </div>
  );
}
