"use client";

import { useState } from "react";
import { api } from "@/lib/api/endpoints";
import { paraErroApi } from "@/lib/api/cliente";
import { CORRETORAS, type Corretora, type PreferenciasDiario as Prefs } from "@/lib/api/tipos";
import { lerReais, reaisTexto } from "@/lib/dinheiro";
import { formatarMoeda } from "@/lib/formato";
import { tamanhoPosicao } from "@/lib/risco";
import { botao, campo, rotulo } from "@/components/ui/estilos";

export const TEXTO_LGPD =
  "Autorizo o uso das minhas operações do diário, sem nome, e-mail ou qualquer identificação, em estatísticas agregadas da plataforma (só grupos com pelo menos 5 usuários). Posso retirar a autorização quando quiser; o aprendizado da IA não depende do meu diário (usa o modo sombra).";

function dinheiroOuNulo(texto: string): number | null | "erro" {
  if (!texto.trim()) return null;
  const v = lerReais(texto);
  return v === null ? "erro" : v;
}

/** Padrões do "Entrei" (corretora, payout, valor) e limites da gestão de risco. Sem credenciais. */
export function PreferenciasDiario({ prefs, aoSalvar }: { prefs: Prefs; aoSalvar: (p: Prefs) => void }) {
  const [erro, setErro] = useState<string | null>(null);
  const [ok, setOk] = useState(false);
  const [banca, setBanca] = useState(reaisTexto(prefs.banca_centavos));
  const [risco, setRisco] = useState(String(prefs.risco_pct).replace(".", ","));
  const sugerido = tamanhoPosicao(lerReais(banca) ?? 0, Number(risco.replace(",", ".")));

  async function salvar(form: HTMLFormElement) {
    const f = new FormData(form);
    const campos = {
      valor_centavos: dinheiroOuNulo(String(f.get("valor"))),
      banca_centavos: dinheiroOuNulo(banca),
      stop_perda_centavos: dinheiroOuNulo(String(f.get("stop_perda"))),
      stop_ganho_centavos: dinheiroOuNulo(String(f.get("stop_ganho"))),
    };
    if (Object.values(campos).includes("erro")) return setErro("Confira os valores em reais.");
    const payoutTexto = String(f.get("payout")).trim();
    const payout = payoutTexto ? Number(payoutTexto.replace(",", ".")) / 100 : null;
    const riscoPct = Number(risco.replace(",", "."));
    if (payout !== null && !(payout > 0 && payout <= 1)) return setErro("Payout deve estar entre 1% e 100%.");
    if (!(riscoPct > 0 && riscoPct <= 10)) return setErro("O risco por operação deve ficar entre 0,1% e 10% da banca.");
    setErro(null);
    try {
      const p = await api.diario.salvarPreferencias({
        corretora: String(f.get("corretora")) as Corretora,
        payout,
        valor_centavos: campos.valor_centavos as number | null,
        banca_centavos: campos.banca_centavos as number | null,
        risco_pct: riscoPct,
        stop_perda_centavos: campos.stop_perda_centavos as number | null,
        stop_ganho_centavos: campos.stop_ganho_centavos as number | null,
        max_perdas_seguidas: Number(f.get("max_perdas")),
        consentimento_dados: f.get("consentimento") === "on",
      });
      setOk(true);
      aoSalvar(p);
    } catch (e) {
      setErro(paraErroApi(e).message);
    }
  }

  return (
    <form
      aria-label="Preferências do diário"
      className="grid gap-3 sm:grid-cols-3"
      onSubmit={(e) => {
        e.preventDefault();
        void salvar(e.currentTarget);
      }}
    >
      <p className="text-xs text-apagado sm:col-span-3">
        Nunca pedimos login, senha ou token da corretora. Os padrões abaixo só preenchem o registro do “Entrei”.
      </p>
      <label>
        <span className={rotulo}>Corretora padrão</span>
        <select name="corretora" defaultValue={prefs.corretora} className={campo}>
          {CORRETORAS.map((c) => (
            <option key={c.id} value={c.id}>
              {c.nome}
              {c.hipotese ? " (regras supostas iguais à Exnova)" : ""}
            </option>
          ))}
        </select>
      </label>
      <label>
        <span className={rotulo}>Payout padrão (%) — vazio: o cadastrado</span>
        <input name="payout" inputMode="decimal" className={campo} defaultValue={prefs.payout === null ? "" : String(Math.round(prefs.payout * 1000) / 10)} />
      </label>
      <label>
        <span className={rotulo}>Valor por operação (R$) — vazio: banca × risco</span>
        <input name="valor" inputMode="decimal" className={campo} defaultValue={reaisTexto(prefs.valor_centavos)} />
      </label>
      <label>
        <span className={rotulo}>Banca salva (R$)</span>
        <input name="banca" inputMode="decimal" className={campo} value={banca} onChange={(e) => setBanca(e.target.value)} />
      </label>
      <label>
        <span className={rotulo}>Risco por operação (% da banca)</span>
        <input name="risco" inputMode="decimal" className={campo} value={risco} onChange={(e) => setRisco(e.target.value)} />
      </label>
      <p className="self-end text-xs text-suave" data-testid="valor-sugerido">
        Valor sugerido: <span className="num text-texto">{formatarMoeda(sugerido)}</span> (fixo; não aumente depois de perder)
      </p>
      <label>
        <span className={rotulo}>Stop de perda do dia (R$)</span>
        <input name="stop_perda" inputMode="decimal" className={campo} defaultValue={reaisTexto(prefs.stop_perda_centavos)} />
      </label>
      <label>
        <span className={rotulo}>Stop de ganho do dia (R$)</span>
        <input name="stop_ganho" inputMode="decimal" className={campo} defaultValue={reaisTexto(prefs.stop_ganho_centavos)} />
      </label>
      <label>
        <span className={rotulo}>Parar após quantas perdas seguidas</span>
        <input name="max_perdas" type="number" min={0} max={20} className={campo} defaultValue={prefs.max_perdas_seguidas} />
      </label>
      <label className="flex items-start gap-2 text-xs text-suave sm:col-span-3">
        <input name="consentimento" type="checkbox" defaultChecked={prefs.consentimento_dados} className="mt-0.5" />
        <span>{TEXTO_LGPD}</span>
      </label>
      <div className="flex items-center gap-3 sm:col-span-3">
        <button type="submit" className={botao.primario}>
          Salvar preferências
        </button>
        {ok && !erro && (
          <span role="status" className="text-xs text-alta">
            Salvo.
          </span>
        )}
        {erro && (
          <span role="alert" className="text-xs text-baixa">
            {erro}
          </span>
        )}
      </div>
    </form>
  );
}
