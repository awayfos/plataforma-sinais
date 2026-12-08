"use client";

import { useState } from "react";
import { api } from "@/lib/api/endpoints";
import { paraErroApi } from "@/lib/api/cliente";
import { CORRETORAS, EXPIRACOES, type Corretora, type DirecaoOperacao, type Expiracao, type ResultadoOperacao } from "@/lib/api/tipos";
import { lerReais } from "@/lib/dinheiro";
import { PAYOUT_PADRAO } from "@/lib/risco";
import { ROTULO_EXPIRACAO } from "@/lib/sinais";
import { botao, campo, rotulo } from "@/components/ui/estilos";

const LIMITE_PRINT = 2 * 1024 * 1024;

/** Converte "AAAA-MM-DDTHH:MM" (horário de Brasília) em ms UTC. */
export function horarioBrasiliaParaMs(valor: string): number | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})(?::(\d{2}))?$/.exec(valor);
  if (!m) return null;
  const [, a, mes, d, h, min, s = "0"] = m;
  return Date.UTC(Number(a), Number(mes) - 1, Number(d), Number(h) + 3, Number(min), Number(s));
}

export function validarPrint(arquivo: File): string | null {
  if (!["image/png", "image/jpeg"].includes(arquivo.type)) return "Envie uma imagem PNG ou JPEG.";
  if (arquivo.size > LIMITE_PRINT) return "O print deve ter no máximo 2 MB.";
  return null;
}

/** Lançamento manual (secundário: o principal é o "Entrei" no terminal). */
export function FormOperacao({ aoSalvar, corretoraPadrao }: { aoSalvar: () => void; corretoraPadrao: Corretora }) {
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  async function enviar(form: HTMLFormElement) {
    const f = new FormData(form);
    const entrada = horarioBrasiliaParaMs(String(f.get("entrada")));
    const valor = lerReais(String(f.get("valor")));
    const payout = Number(String(f.get("payout")).replace(",", ".")) / 100;
    if (entrada === null) return setErro("Informe a data e a hora da entrada.");
    if (valor === null) return setErro("Valor inválido.");
    if (!(payout > 0 && payout <= 1)) return setErro("Payout deve estar entre 1% e 100%.");
    const arquivo = f.get("print");
    let printId: number | null = null;
    setEnviando(true);
    setErro(null);
    try {
      if (arquivo instanceof File && arquivo.size > 0) {
        const problema = validarPrint(arquivo);
        if (problema) throw new Error(problema);
        printId = (await api.diario.enviarPrint(arquivo, arquivo.type)).id;
      }
      const resultado = String(f.get("resultado") || "");
      await api.diario.criar({
        simbolo: String(f.get("simbolo")),
        direcao: String(f.get("direcao")) as DirecaoOperacao,
        expiracao: String(f.get("expiracao")) as Expiracao,
        corretora: String(f.get("corretora")) as Corretora,
        entrada_t: entrada,
        valor_centavos: valor,
        payout,
        resultado: resultado ? (resultado as ResultadoOperacao) : null,
        nota: String(f.get("nota") ?? ""),
        setup: String(f.get("setup") ?? ""),
        print_id: printId,
      });
      form.reset();
      aoSalvar();
    } catch (e) {
      setErro(e instanceof Error && !("status" in e) ? e.message : paraErroApi(e).message);
    } finally {
      setEnviando(false);
    }
  }

  return (
    <form
      aria-label="Nova operação manual"
      className="grid gap-3 sm:grid-cols-3"
      onSubmit={(e) => {
        e.preventDefault();
        void enviar(e.currentTarget);
      }}
    >
      <label>
        <span className={rotulo}>Ativo</span>
        <select name="simbolo" className={campo} defaultValue="BTCUSDT">
          <option value="BTCUSDT">BTCUSDT</option>
          <option value="ETHUSDT">ETHUSDT</option>
        </select>
      </label>
      <label>
        <span className={rotulo}>Direção</span>
        <select name="direcao" className={campo}>
          <option value="COMPRA">Compra</option>
          <option value="VENDA">Venda</option>
        </select>
      </label>
      <label>
        <span className={rotulo}>Expiração</span>
        <select name="expiracao" className={campo} defaultValue="5m">
          {EXPIRACOES.map((e) => (
            <option key={e} value={e}>
              {ROTULO_EXPIRACAO[e]}
            </option>
          ))}
        </select>
      </label>
      <label>
        <span className={rotulo}>Corretora</span>
        <select name="corretora" className={campo} defaultValue={corretoraPadrao}>
          {CORRETORAS.map((c) => (
            <option key={c.id} value={c.id}>
              {c.nome}
            </option>
          ))}
        </select>
      </label>
      <label>
        <span className={rotulo}>Entrada (horário de Brasília)</span>
        <input name="entrada" type="datetime-local" step={1} required className={campo} />
      </label>
      <label>
        <span className={rotulo}>Valor (R$)</span>
        <input name="valor" inputMode="decimal" required className={campo} placeholder="10,00" />
      </label>
      <label>
        <span className={rotulo}>Payout (%)</span>
        <input name="payout" inputMode="decimal" required className={campo} defaultValue={String(Math.round(PAYOUT_PADRAO * 100))} />
      </label>
      <label>
        <span className={rotulo}>Resultado (opcional)</span>
        <select name="resultado" className={campo} defaultValue="">
          <option value="">Automático pela Binance</option>
          <option value="WIN">WIN</option>
          <option value="LOSS">LOSS</option>
          <option value="EMPATE">Empate</option>
        </select>
      </label>
      <label>
        <span className={rotulo}>Setup (opcional)</span>
        <input name="setup" maxLength={60} className={campo} placeholder="ex.: rompimento" />
      </label>
      <label className="sm:col-span-2">
        <span className={rotulo}>Nota (opcional)</span>
        <input name="nota" maxLength={500} className={campo} />
      </label>
      <label>
        <span className={rotulo}>Print (PNG/JPEG, até 2 MB)</span>
        <input name="print" type="file" accept="image/png,image/jpeg" className="text-xs" />
      </label>
      <div className="flex items-end gap-3 sm:col-span-3">
        <button type="submit" className={botao.primario} disabled={enviando}>
          Salvar operação
        </button>
        {erro && (
          <p role="alert" className="text-xs text-baixa">
            {erro}
          </p>
        )}
      </div>
    </form>
  );
}
