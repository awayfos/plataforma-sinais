"""Montagem comum dos testes do Telegram (tudo em memória; nenhuma rede)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from sinais.alertas.repositorio import RepositorioAlertasMemoria
from sinais.core.dominio import Direcao, Expiracao
from sinais.diario.estatisticas import relatorio_semanal
from sinais.operacoes.modelos import Modo, NovoSinal
from sinais.operacoes.repositorio import RepositorioSinaisMemoria
from sinais.telegram.comandos import Bot, Dependencias
from sinais.telegram.fila import FilaMemoria
from sinais.telegram.ligacao import ServicoLigacao
from sinais.telegram.notificacoes import Mercado, Notificador
from sinais.telegram.repositorio import RepositorioTelegramMemoria

from ..contas.dubles import SO_BTC, T0, Ambiente, ambiente, cliente

GRAVADOS = Path(__file__).parent / "gravados"
BRT = ZoneInfo("America/Sao_Paulo")
SIMBOLOS = ("BTCUSDT", "ETHUSDT")


def gravado(nome: str) -> Any:
    return json.loads((GRAVADOS / f"{nome}.json").read_text())


def ms_brt(ano: int, mes: int, dia: int, h: int, m: int = 0) -> int:
    return int(datetime(ano, mes, dia, h, m, tzinfo=BRT).timestamp() * 1000)


@dataclass
class Cena:
    amb: Ambiente
    repo: RepositorioTelegramMemoria
    fila: FilaMemoria
    alertas: RepositorioAlertasMemoria
    sinais: RepositorioSinaisMemoria
    rel: list[int]
    mercado: dict[str, Mercado]
    bot: Bot
    notificador: Notificador

    @property
    def agora(self) -> int:
        return self.rel[0]

    @agora.setter
    def agora(self, v: int) -> None:
        self.rel[0] = v

    def textos(self, chat_id: int | str) -> list[str]:
        return [i.texto for _, i in self.fila.itens if i.chat_id == chat_id]

    def limpar(self) -> None:
        self.fila.itens.clear()

    async def vincular(self, usuario_id: int, chat_id: int) -> None:
        await self.repo.vincular(usuario_id, chat_id, self.agora)


async def cena(agora: int = T0, fim_ms: int | None = None) -> Cena:
    amb = ambiente()
    amb.relogio.definir(agora)
    repo, fila = RepositorioTelegramMemoria(), FilaMemoria()
    alertas, sinais = RepositorioAlertasMemoria(), RepositorioSinaisMemoria()
    mercado: dict[str, Mercado] = {s: Mercado() for s in SIMBOLOS}

    async def ler(simbolo: str) -> Mercado:
        return mercado[simbolo]

    async def relatorio(uid: int) -> Any:
        return relatorio_semanal([], agora)

    rel = [agora]
    dep = Dependencias(
        repo, ServicoLigacao(repo), amb.repo, alertas, sinais, lambda s, e: None, relatorio,
        fila, lambda: rel[0], SIMBOLOS,
    )  # fmt: skip
    bot = Bot(dep)
    n = Notificador(repo, amb.repo, alertas, sinais, fila, ler, relatorio, SIMBOLOS)
    c = Cena(amb, repo, fila, alertas, sinais, rel, mercado, bot, n)
    return c


async def usuarios(c: Cena, fim: int | None = None) -> tuple[int, int]:
    """Ana (plano completo) e Bia (só BTC, 1m/5m, sem avançado)."""
    ana = await cliente(
        c.amb, "ana@exemplo.com", fim=fim if fim is not None else T0 + 300 * 86_400_000
    )
    bia = await cliente(
        c.amb,
        "bia@exemplo.com",
        recursos=SO_BTC,
        fim=fim if fim is not None else T0 + 300 * 86_400_000,
    )
    return ana.id, bia.id


async def inserir_sinal(
    c: Cena,
    modo: Modo,
    simbolo: str = "BTCUSDT",
    exp: Expiracao = Expiracao.M5,
    decisao: int | None = None,
) -> str:
    d = decisao if decisao is not None else c.agora
    s = await c.sinais.inserir(
        NovoSinal(
            "estrategia-teste",
            simbolo,
            Direcao.COMPRA,
            exp,
            d,
            d + 60_000,
            Decimal("43000"),
            Decimal("10"),
            d + 10 * 60_000,
            modo,
            d + 5000,
        )  # fmt: skip
    )
    assert s is not None
    return s.id
