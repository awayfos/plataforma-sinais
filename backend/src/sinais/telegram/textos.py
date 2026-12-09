# ruff: noqa: E501
"""Textos do bot e do canal (português do Brasil). Descritivos: nada aqui promete resultado."""

from __future__ import annotations

from html import escape
from zoneinfo import ZoneInfo

from sinais.telegram.modelos import ROTULOS_TIPOS, TIPOS

FUSO = ZoneInfo("America/Sao_Paulo")

AVISO_RISCO = (
    "Aviso de risco: operar opções binárias e outros derivativos envolve risco de perder todo o "
    "capital investido. Resultados passados não garantem resultados futuros. A RAVORA é uma "
    "ferramenta de análise, não promete ganhos e não é recomendação de investimento."
)
RODAPE_CURTO = "Conteúdo informativo. Operar envolve risco de perda. Não é recomendação."
DESCRICAO_CANAL = (
    "Canal oficial da RAVORA: leituras descritivas do mercado, resultados dos sinais públicos "
    "aprovados e estatísticas de transparência. Leituras não são sinais. " + AVISO_RISCO
)


def e(valor: object) -> str:
    return escape(str(valor), quote=False)


def hora(ms: int) -> str:
    from datetime import datetime

    return datetime.fromtimestamp(ms / 1000, FUSO).strftime("%H:%M:%S")


def data(ms: int) -> str:
    from datetime import datetime

    return datetime.fromtimestamp(ms / 1000, FUSO).strftime("%d/%m/%Y")


def boas_vindas(vinculado: bool) -> str:
    base = (
        "<b>RAVORA</b>\n"
        "Notificações da sua conta: seus alertas, sinais públicos aprovados, resultados e o "
        "relatório semanal.\n\n"
    )
    if vinculado:
        return (
            base
            + "Sua conta já está conectada. Use /status, /alertas, /sinais ou /ajuda.\n\n"
            + e(AVISO_RISCO)
        )
    return (
        base
        + "Para conectar: entre na RAVORA, abra <b>Perfil</b> e toque em <b>Conectar Telegram</b>. "
        "O link abre este bot já com seu código (vale 10 minutos, uso único).\n"
        "O bot <b>nunca</b> pede senha, código de verificação ou dados de pagamento.\n\n"
        + e(AVISO_RISCO)
    )


AJUDA = (
    "<b>Comandos</b>\n"
    "/status - plano, validade e alertas\n"
    "/alertas - listar e ligar/desligar alertas\n"
    "/sinais - estado atual por expiração\n"
    "/relatorio - resumo semanal do seu diário\n"
    "/preferencias - tipos de aviso e horário de silêncio\n"
    "/parar - pausar todas as notificações\n"
    "/desvincular - desconectar esta conta\n"
    "/ajuda - esta lista\n\n"
    "Os sinais mostrados vêm apenas de estratégias públicas aprovadas. " + e(RODAPE_CURTO)
)
NAO_CONECTADO = (
    "Esta conversa ainda não está conectada a uma conta. Na RAVORA, abra <b>Perfil</b> e toque "
    "em <b>Conectar Telegram</b>."
)
LIGACAO_INVALIDA = "Esse link expirou ou já foi usado. Gere um novo em <b>Perfil → Conectar Telegram</b> na RAVORA."
LIGADO = "Conta conectada, {nome}. Você receberá os avisos que escolher em /preferencias."
DESVINCULADO = "Conta desconectada. Você não receberá mais mensagens. Para voltar, gere um novo link no Perfil."
PAUSADO = "Notificações pausadas. Toque em Retomar quando quiser."
RETOMADO = "Notificações retomadas."
LIMITE_COMANDOS = "Muitos comandos em pouco tempo. Aguarde um minuto."
ASSINATURA_INATIVA = "Assinatura inativa. Renove na RAVORA para usar este comando e receber avisos."


def status(
    plano: str | None, fim: int | None, dias: int | None, n_alertas: int, pausado: bool
) -> str:
    linhas = ["<b>Status da conta</b>", f"Plano: {e(plano or 'sem plano')}"]
    if fim is not None:
        linhas.append(f"Vence em: {data(fim)} ({max(0, dias or 0)} dias)")
    else:
        linhas.append("Assinatura: inativa")
    linhas.append(f"Alertas ativos: {n_alertas}")
    linhas.append("Notificações: " + ("pausadas" if pausado else "ligadas"))
    return "\n".join(linhas)


def sinal_publico(
    simbolo: str, expiracao: str, direcao: str, estrategia: str, janela_ate: int, vence: int
) -> str:
    return (
        f"<b>Sinal público aprovado</b>\n{e(simbolo)} · {e(expiracao)} · <b>{e(direcao)}</b>\n"
        f"Janela de entrada até {hora(janela_ate)} · vence às {hora(vence)} (Brasília)\n"
        f"Estratégia: {e(estrategia)}\n\n{e(RODAPE_CURTO)}"
    )


def resultado_sinal(simbolo: str, expiracao: str, direcao: str, resultado: str) -> str:
    return (
        f"<b>Resultado do sinal</b>\n{e(simbolo)} · {e(expiracao)} · {e(direcao)}: "
        f"<b>{e(resultado)}</b>\n\n{e(RODAPE_CURTO)}"
    )


def preferencias(tipos: dict[str, bool], silencio: tuple[int, int] | None, pausado: bool) -> str:
    linhas = ["<b>Preferências</b>"]
    for t in TIPOS:
        linhas.append(f"{'Ligado' if tipos.get(t, True) else 'Desligado'} - {ROTULOS_TIPOS[t]}")
    linhas.append(
        f"Silêncio: {silencio[0]:02d}h às {silencio[1]:02d}h (Brasília)"
        if silencio
        else "Silêncio: desligado"
    )
    if pausado:
        linhas.append("Todas as notificações estão pausadas (/parar).")
    return "\n".join(linhas)
