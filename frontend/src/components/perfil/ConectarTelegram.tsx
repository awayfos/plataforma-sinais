"use client";

import { useState } from "react";
import { Carregando, ErroEstado } from "@/components/ui/Estado";
import { botao } from "@/components/ui/estilos";
import { ErroApi } from "@/lib/api/cliente";
import { ROTULOS_AVISO, TIPOS_AVISO, telegram } from "@/lib/api/telegram";
import { formatarDataHora } from "@/lib/formato";
import { useDados } from "@/lib/useDados";

export function ConectarTelegram() {
  const { dados, erro, carregando, recarregar } = useDados("telegram-estado", (s) => telegram.estado(s));
  const [link, setLink] = useState<string | null>(null);
  const [falha, setFalha] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);

  async function agir(acao: () => Promise<unknown>) {
    setFalha(null);
    setOcupado(true);
    try {
      await acao();
      recarregar();
    } catch (e) {
      setFalha(e instanceof ErroApi ? e.message : "Não foi possível concluir. Tente de novo.");
    } finally {
      setOcupado(false);
    }
  }

  if (carregando) return <Carregando linhas={2} />;
  if (erro) return <ErroEstado mensagem={erro.message} aoTentarDeNovo={recarregar} />;
  const e = dados!;

  return (
    <div className="space-y-3 text-sm">
      <p className="leading-relaxed text-suave">
        Receba no Telegram seus alertas, os sinais públicos aprovados e o relatório semanal. O bot nunca pede senha.
        Operar envolve risco de perda; as mensagens não são promessa de resultado.
      </p>
      {!e.disponivel && <p className="rounded-md bg-fundo p-3 text-xs text-apagado">Telegram indisponível no momento. {e.aviso ?? ""}</p>}
      {falha && <p role="alert" className="text-xs text-baixa">{falha}</p>}

      {!e.vinculado && e.disponivel && (
        <div className="space-y-2">
          {link ? (
            <p>
              <a href={link} target="_blank" rel="noopener noreferrer" className="text-ouro underline-offset-2 hover:underline">
                Abrir o bot no Telegram
              </a>{" "}
              <span className="text-xs text-apagado">(o link vale 10 minutos e funciona uma vez)</span>
            </p>
          ) : null}
          <button
            type="button"
            className={botao.primario}
            disabled={ocupado}
            onClick={() => void agir(async () => setLink((await telegram.ligar()).url))}
          >
            Conectar Telegram
          </button>
          {link && (
            <button type="button" className={`${botao.fantasma} ml-2`} onClick={recarregar}>
              Já conectei
            </button>
          )}
        </div>
      )}

      {e.vinculado && (
        <div className="space-y-3">
          <p>
            Conectado desde <span className="num">{formatarDataHora(e.vinculado_em)}</span>
            {e.pausado && <span className="ml-2 text-alerta">(pausado)</span>}
          </p>
          <fieldset className="space-y-1">
            <legend className="mb-1 text-xs text-apagado">Avisos que você recebe</legend>
            {TIPOS_AVISO.map((t) => (
              <label key={t} className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={e.tipos[t] !== false}
                  disabled={ocupado}
                  onChange={(ev) => void agir(() => telegram.preferencias({ tipos: { [t]: ev.target.checked } }))}
                />
                {ROTULOS_AVISO[t]}
              </label>
            ))}
          </fieldset>
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={e.silencio_inicio !== null}
              disabled={ocupado}
              onChange={(ev) =>
                void agir(() =>
                  telegram.preferencias({
                    altera_silencio: true,
                    silencio_inicio: ev.target.checked ? 22 : null,
                    silencio_fim: ev.target.checked ? 7 : null,
                  }),
                )
              }
            />
            Silêncio das 22h às 7h (horário de Brasília)
          </label>
          <div className="flex gap-2">
            <button type="button" className={botao.secundario} disabled={ocupado} onClick={() => void agir(() => telegram.preferencias({ pausado: !e.pausado }))}>
              {e.pausado ? "Retomar avisos" : "Pausar avisos"}
            </button>
            <button type="button" className={botao.perigo} disabled={ocupado} onClick={() => void agir(() => telegram.desvincular())}>
              Desconectar
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
