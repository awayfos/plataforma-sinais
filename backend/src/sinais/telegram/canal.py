# ruff: noqa: E501
"""Publicações automáticas e agendadas do canal. Só conteúdo público e descritivo.

Resumo diário (Leitura da IA, "não é sinal"), resultados dos sinais públicos, estatísticas de
transparência e lições novas. Nada de sombra, Mente da IA ou sinal não validado.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import Any

from sinais.core.dominio import ROTULOS_EXPIRACAO, Direcao
from sinais.operacoes.liquidacao import ResultadoOperacao
from sinais.operacoes.modelos import PUBLICO
from sinais.operacoes.repositorio import RepositorioSinais
from sinais.telegram import textos as t
from sinais.telegram.fila import Fila, Item
from sinais.telegram.notificacoes import DECIDIDOS, LeitorMercado, somente_publicos
from sinais.telegram.repositorio import RepositorioTelegram

MAX_POST = 3500
NOMES = {"BTCUSDT": "Bitcoin (BTC)", "ETHUSDT": "Ethereum (ETH)"}
HORA_DIARIO, HORA_RESULTADOS, HORA_ESTATISTICAS = 8, 21, 10
type FonteLicoes = Callable[[], Awaitable[list[dict[str, Any]]]]


def formatar_post(texto: str) -> str:
    """O que será realmente publicado (a prévia do admin usa a mesma função)."""
    return f"{t.e(texto.strip())}\n\n<i>{t.e(t.RODAPE_CURTO)}</i>"


def texto_resumo_diario(leituras: dict[str, dict[str, Any] | None]) -> str | None:
    linhas = ["<b>Resumo do dia</b> - leitura descritiva, <b>não é sinal</b>"]
    n = 0
    for simbolo, analise in leituras.items():
        leitura = (analise or {}).get("leitura")
        if not leitura:
            continue
        n += 1
        linhas.append(
            f"\n<b>{t.e(NOMES.get(simbolo, simbolo))}</b>\n"
            f"Viés: {t.e(leitura['vies'])} ({t.e(leitura['forca'])}) · contexto: "
            f"{t.e(str(leitura['contexto']).replace('_', ' '))}\n{t.e(leitura['o_que_esperar'])}"
        )
    if n == 0:
        return None
    linhas.append("\nLeitura automática por regras, sem validação estatística como sinal.")
    linhas.append(f"<i>{t.e(t.AVISO_RISCO)}</i>")
    return "\n".join(linhas)


class Canal:
    def __init__(
        self,
        repo: RepositorioTelegram,
        fila: Fila,
        canal_id: str | int,
        sinais: RepositorioSinais,
        mercado: LeitorMercado,
        simbolos: tuple[str, ...],
        licoes: FonteLicoes | None = None,
        url_publica: str = "",
    ) -> None:
        self._repo, self._fila, self._canal, self._sinais = repo, fila, canal_id, sinais
        self._mercado, self._simbolos, self._licoes = mercado, simbolos, licoes
        self._url = url_publica

    async def _postar(self, texto: str, agora: int, chave: str | None) -> bool:
        if chave is not None and not await self._repo.registrar_envio(chave, agora):
            return False
        await self._fila.empurrar(Item(self._canal, texto[:4000]), agora)
        return True

    async def rodar(self, agora: int) -> int:
        n = await self.posts_agendados(agora)
        local = datetime.fromtimestamp(agora / 1000, t.FUSO)
        dia = local.strftime("%Y-%m-%d")
        if local.hour >= HORA_DIARIO:
            n += await self.resumo_diario(agora, dia)
        if local.hour >= HORA_RESULTADOS:
            n += await self.resultados(agora, dia)
        if local.weekday() == 0 and local.hour >= HORA_ESTATISTICAS:
            n += await self.estatisticas(agora, dia)
        return n + await self.licoes_novas(agora)

    async def posts_agendados(self, agora: int) -> int:
        n = 0
        for p in await self._repo.posts_devidos(agora):
            if await self._repo.marcar_post(p.id, "enviado", agora):  # reserva antes de enviar
                await self._postar(formatar_post(p.texto), agora, None)
                n += 1
        return n

    async def resumo_diario(self, agora: int, dia: str) -> int:
        if await self._repo.ja_enviado(f"canal:diario:{dia}"):
            return 0
        leituras = {s: (await self._mercado(s)).analise for s in self._simbolos}
        texto = texto_resumo_diario(leituras)
        if texto is None:
            return 0  # sem análise ainda: tenta de novo na próxima rodada
        return int(await self._postar(texto, agora, f"canal:diario:{dia}"))

    async def resultados(self, agora: int, dia: str) -> int:
        if await self._repo.ja_enviado(f"canal:resultados:{dia}"):
            return 0
        lista = somente_publicos(
            await self._sinais.listar(PUBLICO, list(self._simbolos), agora - 86_400_000, None, 200)
        )
        decididos = [s for s in lista if s.resultado in DECIDIDOS]
        if not decididos:
            return 0
        wins = sum(1 for s in decididos if s.resultado is ResultadoOperacao.WIN)
        linhas = [
            f"<b>Resultados dos sinais públicos (últimas 24 h)</b>\nWIN {wins} · LOSS {len(decididos) - wins}\n"
        ]
        for s in sorted(decididos, key=lambda x: x.decisao_t):
            d = "COMPRA" if s.direcao is Direcao.COMPRA else "VENDA"
            linhas.append(
                f"{t.hora(s.decisao_t)} {t.e(s.simbolo)} {ROTULOS_EXPIRACAO[s.expiracao]} {d}: {s.resultado.name if s.resultado else ''}"
            )
        linhas.append(
            "\nTodos os resultados são publicados, inclusive as perdas.\n"
            + f"<i>{t.e(t.RODAPE_CURTO)}</i>"
        )
        return int(await self._postar("\n".join(linhas), agora, f"canal:resultados:{dia}"))

    async def estatisticas(self, agora: int, dia: str) -> int:
        if await self._repo.ja_enviado(f"canal:stats:{dia}"):
            return 0
        est = await self._sinais.estatisticas_publicas()
        if not est:
            return 0
        linhas = ["<b>Transparência: estatísticas dos sinais públicos</b>"]
        for x in est:
            taxa = f"{100 * x.wins / x.n:.0f}%" if x.n else "-"
            linhas.append(
                f"{t.e(x.simbolo)} {ROTULOS_EXPIRACAO[x.expiracao]}: {x.n} sinais decididos, acerto {taxa}"
            )
        linhas.append(
            "\nAmostras pequenas variam muito; taxa passada não garante resultado futuro."
        )
        if self._url:
            linhas.append(f"Detalhes: {t.e(self._url)}/transparencia")
        linhas.append(f"<i>{t.e(t.AVISO_RISCO)}</i>")
        return int(await self._postar("\n".join(linhas), agora, f"canal:stats:{dia}"))

    async def licoes_novas(self, agora: int) -> int:
        if self._licoes is None:
            return 0
        n = 0
        for lic in await self._licoes():
            chave = f"canal:licao:{lic['id']}"
            if await self._repo.ja_enviado(chave):
                continue
            url = lic.get("url") or (f"{self._url}/educacao" if self._url else "")
            texto = f"<b>Nova lição na RAVORA</b>\n{t.e(lic.get('titulo', ''))}\n{t.e(lic.get('resumo', ''))}\n{t.e(url)}\n\n<i>{t.e(t.RODAPE_CURTO)}</i>"
            n += await self._postar(texto, agora, chave)
        return n
