"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ErroApi } from "@/lib/api/cliente";
import { descreverDuracao, negocio, ROTULO_STATUS_PAGAMENTO, type Pagamento } from "@/lib/api/negocio";
import { formatarData, formatarDuracao, formatarMoeda } from "@/lib/formato";
import { useAgora } from "@/lib/useAgora";
import { useConta } from "@/lib/useConta";
import { useDados } from "@/lib/useDados";
import { Carregando, ErroEstado } from "@/components/ui/Estado";
import { botao, painel } from "@/components/ui/estilos";
import { AvisoVerificacao } from "./AvisoVerificacao";

export const INTERVALO_CONSULTA_MS = 5_000;

function Pix({ pagamento, aoMudar }: { pagamento: Pagamento; aoMudar: (p: Pagamento) => void }) {
  const [copiado, setCopiado] = useState(false);
  const agora = useAgora(1000);

  useEffect(() => {
    const id = window.setInterval(() => {
      negocio.pagamento(pagamento.id).then(
        (p) => {
          if (p.status !== "pendente") aoMudar(p);
        },
        () => undefined,
      );
    }, INTERVALO_CONSULTA_MS);
    return () => window.clearInterval(id);
  }, [pagamento.id, aoMudar]);

  async function copiar() {
    try {
      await navigator.clipboard.writeText(pagamento.qr_code ?? "");
      setCopiado(true);
    } catch {
      setCopiado(false);
    }
  }

  const restante = pagamento.expira_em ? pagamento.expira_em - agora : null;
  return (
    <div className="grid gap-6 md:grid-cols-[auto_1fr]">
      {pagamento.qr_code_base64 && (
        // eslint-disable-next-line @next/next/no-img-element -- imagem em data: vinda do Mercado Pago
        <img
          src={`data:image/png;base64,${pagamento.qr_code_base64}`}
          alt="QR code do Pix"
          width={220}
          height={220}
          className="mx-auto rounded-lg bg-white p-2"
        />
      )}
      <div className="min-w-0">
        <p className="text-sm text-suave">
          Abra o app do seu banco, escolha <strong className="text-texto">Pix → Ler QR code</strong> ou{" "}
          <strong className="text-texto">Pix copia e cola</strong>, e confira o valor de{" "}
          <strong className="num text-texto">{formatarMoeda(pagamento.valor_centavos)}</strong>.
        </p>
        <label htmlFor="copia-e-cola" className="mt-4 mb-1 block text-xs font-medium text-suave">
          Pix copia e cola
        </label>
        <textarea
          id="copia-e-cola"
          readOnly
          rows={3}
          value={pagamento.qr_code ?? ""}
          className="num w-full resize-none rounded-md border border-borda-forte bg-fundo p-2 text-xs break-all text-texto"
          onFocus={(e) => e.currentTarget.select()}
        />
        <div className="mt-2 flex flex-wrap items-center gap-3">
          <button type="button" onClick={() => void copiar()} className={botao.primario}>
            {copiado ? "Copiado!" : "Copiar código"}
          </button>
          {restante !== null && (
            <span className="num text-xs text-apagado" role="timer">
              {restante > 0 ? `Expira em ${formatarDuracao(restante)}` : "Este Pix expirou"}
            </span>
          )}
        </div>
        <p className="mt-4 flex items-center gap-2 text-xs text-apagado" role="status" aria-live="polite">
          <span className="size-2 animate-pulse rounded-full bg-alerta" aria-hidden="true" />
          Aguardando a confirmação do pagamento. Esta página atualiza sozinha.
        </p>
      </div>
    </div>
  );
}

export function Checkout({ planoId }: { planoId: number }) {
  const conta = useConta(`/checkout/${planoId}`);
  const planos = useDados("planos", (s) => negocio.planos(s));
  // Se a config falhar, segue como se os pagamentos estivessem ligados: o servidor continua sendo a palavra final.
  const config = useDados("config:checkout", (s) => negocio.config(s));
  const [pagamento, setPagamento] = useState<Pagamento | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [gerando, setGerando] = useState(false);

  if (conta.carregando || planos.carregando || conta.semSessao) return <Carregando />;
  if (conta.erro) return <ErroEstado mensagem={conta.erro.message} aoTentarDeNovo={conta.recarregar} />;
  if (planos.erro) return <ErroEstado mensagem={planos.erro.message} aoTentarDeNovo={planos.recarregar} />;
  const plano = planos.dados?.find((p) => p.id === planoId);
  const usuario = conta.dados!.usuario;

  if (!plano) {
    return (
      <p className="text-sm text-suave">
        Este plano não está à venda. <Link href="/precos" className="text-ouro">Ver os planos disponíveis</Link>.
      </p>
    );
  }

  async function gerar() {
    setErro(null);
    setGerando(true);
    try {
      setPagamento(await negocio.criarPix(planoId));
    } catch (e) {
      setErro(e instanceof ErroApi ? e.message : "Não foi possível gerar o Pix. Tente de novo.");
    } finally {
      setGerando(false);
    }
  }

  const resumo = (
    <dl className="grid grid-cols-2 gap-2 text-sm">
      <dt className="text-apagado">Plano</dt>
      <dd className="text-right font-medium">{plano.nome}</dd>
      <dt className="text-apagado">Período</dt>
      <dd className="text-right">{plano.duracao_dias} dias ({descreverDuracao(plano.duracao_dias)})</dd>
      <dt className="text-apagado">Valor</dt>
      <dd className="num text-right text-lg font-semibold">{formatarMoeda(plano.preco_centavos)}</dd>
    </dl>
  );

  let corpo: React.ReactNode;
  if (usuario.papel === "admin") {
    corpo = <p className="text-sm text-suave">Contas de administrador já têm acesso completo e não precisam assinar.</p>;
  } else if (!conta.dados!.verificado) {
    corpo = <AvisoVerificacao email={usuario.email} />;
  } else if (pagamento?.status === "aprovado") {
    corpo = (
      <div role="status" className="rounded-md border border-alta/30 bg-alta/5 p-5">
        <p className="text-lg font-semibold text-alta">Pagamento aprovado!</p>
        <p className="mt-1 text-sm text-suave">Seu acesso já está liberado.</p>
        <div className="mt-5 flex gap-3">
          <Link href="/terminal" className={botao.primario}>Abrir o terminal</Link>
          <Link href="/minha-assinatura" className={botao.secundario}>Minha assinatura</Link>
        </div>
      </div>
    );
  } else if (pagamento && pagamento.status === "pendente") {
    corpo = <Pix pagamento={pagamento} aoMudar={setPagamento} />;
  } else if (config.dados && !config.dados.pagamentos) {
    corpo = (
      <p role="status" className="text-sm text-suave">
        Pagamentos indisponíveis no momento. Fale com o suporte para assinar ou renovar.
      </p>
    );
  } else {
    corpo = (
      <div>
        {pagamento && (
          <p role="alert" className="mb-4 rounded-md border border-baixa/30 bg-baixa/5 px-3 py-2 text-sm text-baixa">
            Pagamento {ROTULO_STATUS_PAGAMENTO[pagamento.status].toLowerCase()}. Gere um novo Pix para tentar de novo.
          </p>
        )}
        <p className="text-sm text-suave">
          {usuario.assinatura.status === "ativa" && usuario.assinatura.vence_em
            ? `Sua assinatura vale até ${formatarData(usuario.assinatura.vence_em)}. Os dias que faltam serão somados ao novo período.`
            : "O acesso é liberado assim que o Pix for aprovado (geralmente em segundos)."}
        </p>
        {erro && (
          <p role="alert" className="mt-4 rounded-md border border-baixa/30 bg-baixa/5 px-3 py-2 text-sm text-baixa">{erro}</p>
        )}
        <button type="button" onClick={() => void gerar()} disabled={gerando} className={`${botao.primario} mt-5 w-full sm:w-auto`}>
          {gerando ? "Gerando Pix…" : `Pagar ${formatarMoeda(plano.preco_centavos)} com Pix`}
        </button>
      </div>
    );
  }

  return (
    <div className="grid gap-4 md:grid-cols-[1fr_300px]">
      <section className={`${painel} p-6`} aria-label="Pagamento">{corpo}</section>
      <aside className={`${painel} h-fit p-5`} aria-label="Resumo">
        {resumo}
        <p className="mt-4 text-xs leading-relaxed text-apagado">
          Pagamento processado pelo Mercado Pago. Sem renovação automática. Direito de arrependimento em até 7 dias.
        </p>
      </aside>
    </div>
  );
}
