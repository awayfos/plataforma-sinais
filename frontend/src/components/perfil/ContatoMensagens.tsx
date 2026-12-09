"use client";

import { useRef, useState, type FormEvent } from "react";
import { Carregando } from "@/components/ui/Estado";
import { botao, campo, rotulo } from "@/components/ui/estilos";
import { ErroApi } from "@/lib/api/cliente";
import { telegram, type Contato } from "@/lib/api/telegram";
import { formatarDataHora } from "@/lib/formato";
import { useDados } from "@/lib/useDados";

function Formulario({ inicial, aoSalvar }: { inicial: Contato; aoSalvar: (c: Contato) => void }) {
  const [telefone, setTelefone] = useState(inicial.telefone ?? "");
  const [aceite, setAceite] = useState(inicial.consentimento);
  const [erro, setErro] = useState<string | null>(null);
  const [ok, setOk] = useState<string | null>(null);

  async function enviar(ev: FormEvent<HTMLFormElement>) {
    ev.preventDefault();
    setErro(null);
    setOk(null);
    try {
      const c = await telegram.salvarContato({ telefone: aceite ? telefone : null, consentimento: aceite });
      aoSalvar(c);
      setOk(aceite ? "Contato salvo." : "Consentimento retirado e telefone apagado.");
      if (!aceite) setTelefone("");
    } catch (e) {
      setErro(e instanceof ErroApi ? e.message : "Não foi possível salvar.");
    }
  }

  return (
    <form onSubmit={enviar} className="max-w-sm space-y-3" noValidate>
      <div>
        <label htmlFor="contato-telefone" className={rotulo}>
          Telefone com DDD (opcional)
        </label>
        <input id="contato-telefone" type="tel" autoComplete="tel" value={telefone} onChange={(e) => setTelefone(e.target.value)} className={campo} />
      </div>
      <label className="flex items-start gap-2 text-sm text-suave">
        <input type="checkbox" checked={aceite} onChange={(e) => setAceite(e.target.checked)} className="mt-1" />
        <span>
          Autorizo a RAVORA a me enviar mensagens por WhatsApp e Telegram sobre minha conta e meus alertas. Posso retirar
          o consentimento a qualquer momento desmarcando e salvando; o telefone é apagado.
        </span>
      </label>
      {inicial.consentimento_em && inicial.consentimento && (
        <p className="text-xs text-apagado">Consentimento dado em {formatarDataHora(inicial.consentimento_em)}.</p>
      )}
      {erro && <p role="alert" className="text-xs text-baixa">{erro}</p>}
      {ok && <p role="status" className="text-xs text-alta">{ok}</p>}
      <button type="submit" className={botao.secundario}>
        Salvar contato
      </button>
    </form>
  );
}

export function ContatoMensagens() {
  const { dados, recarregar } = useDados("contato-mensagens", (s) => telegram.contato(s));
  // Guarda o último contato: ao recarregar depois de salvar o formulário não é desmontado.
  const ultimo = useRef(dados);
  if (dados) ultimo.current = dados;
  const atual = ultimo.current;
  if (!atual) return <Carregando linhas={2} />;
  return <Formulario key={`${atual.consentimento}-${atual.telefone}`} inicial={atual} aoSalvar={recarregar} />;
}
