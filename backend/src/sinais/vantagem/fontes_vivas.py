"""Fonte ao vivo do 1 s e dos derivativos para as estratégias T1/T2/T3 (Fase 18).

Lê do banco o que o coletor spot (1 s) e o coletor de futuros gravaram e entrega à
``EstrategiaVantagem`` no formato da pesquisa. Causalidade:

- só entram segundos **fechados** e dados com tempo < decisão (``D = última vela + 60 s``);
- os lags de cada fonte são os da pesquisa porque ``vetor_vivo`` passa tudo por
  ``fs3.disponibilidade`` (velas ≤ ``D − 60 s``, funding ≤ ``D``, métricas ≤ ``D − 5 min − 1 s``);
- a leitura é feita no instante da decisão: nada que chegue depois dela é visto;
- ``None`` (e, portanto, nenhum sinal) se faltar qualquer fonte exigida: 1 s recente, a vela de
  futuros e do prêmio do minuto decidido, funding e métricas. A vela dos futuros do minuto que
  acabou de fechar chega ~3 s depois do spot: ``preparar`` espera até ``espera_max_s`` (poucos
  segundos) e roda FORA do caminho do sinal público (ver ``ConsumidorSinais``);
- o último 1 s tem de ser o do fim do minuto (abertura = D − 1 s), senão as ``*_ult10`` seriam
  de outro trecho: fonte incompleta;
- a janela de 1m é a de ``JANELA_AO_VIVO_1M`` (18 000 min), com cache rolante: o ``fs-1`` precisa
  desse aquecimento para igualar a pesquisa (``montar_snapshot_em_blocos``).
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Sequence

import pandas as pd

from sinais.analise.quadro import para_quadro
from sinais.core.tempo import Relogio
from sinais.dados.futuros import montar_fontes
from sinais.dados.modelos import Candle, IntervaloColeta
from sinais.features.fs3 import FontesDerivativos
from sinais.features.microestrutura import JANELA_AO_VIVO_MICRO_MIN
from sinais.features.snapshot import JANELA_AO_VIVO_1M
from sinais.logs import obter_logger
from sinais.persistencia.repositorio import RepositorioCandles
from sinais.persistencia.repositorio_futuros import RepositorioFuturos

_log = obter_logger(__name__)
M = 60_000
# O fs-3 olha no máximo 1440 min para trás (z do prêmio, z de 12 h do OI): 3000 min dão folga.
JANELA_DERIVATIVOS_MS = 3000 * M
ULTIMO_SEGUNDO_MS = 1_000  # o último 1 s tem de ser o do fim do minuto decidido (abertura D − 1 s)


def _quadro_1s(s1: Sequence[Candle]) -> pd.DataFrame:
    """Segundos fechados no formato da microestrutura: ``o h l c v vb`` e ``n`` (negócios)."""
    if not s1:
        return pd.DataFrame()
    df = para_quadro(s1)
    df["n"] = [float(c.negocios) for c in s1]
    return df


class ProvedorFontesBanco:
    def __init__(
        self,
        candles: RepositorioCandles,
        futuros: RepositorioFuturos,
        relogio: Relogio,
        espera_max_s: float = 5.0,
        dormir: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._candles = candles
        self._futuros = futuros
        self._relogio = relogio
        self._espera_max_s = espera_max_s
        self._dormir = dormir
        self._prontas: dict[str, tuple[int, pd.DataFrame, FontesDerivativos, pd.DataFrame]] = {}
        self._longas: dict[str, list[Candle]] = {}

    async def _ler(
        self, simbolo: str, decisao: int, inicio: int
    ) -> tuple[pd.DataFrame, FontesDerivativos]:
        s1 = await self._candles.listar(
            simbolo, IntervaloColeta.S1, decisao - JANELA_AO_VIVO_MICRO_MIN * M, decisao
        )
        fim = decisao  # nada com tempo ≥ decisão (a vela em formação nem existe como linha)
        lido = {
            tipo: await self._futuros.listar(tipo, simbolo, inicio, fim)
            for tipo in ("klines", "premio", "metricas")
        }
        funding = await self._futuros.listar(
            "funding", simbolo, inicio - 24 * 3_600_000, decisao + 1
        )
        fontes = montar_fontes(lido["klines"], lido["premio"], funding, lido["metricas"])
        return _quadro_1s(s1), fontes

    def _completo(self, decisao: int, df_1s: pd.DataFrame, f: FontesDerivativos) -> bool:
        # Sem o segundo final do minuto, as ``*_ult10`` seriam de outro trecho: 1 s ausente.
        if df_1s.empty or int(df_1s.index[-1]) != decisao - ULTIMO_SEGUNDO_MS:
            return False
        if f.futuros is None or f.premio is None or f.funding is None or f.metrics is None:
            return False
        ultima = decisao - M
        return int(f.futuros.index[-1]) == ultima and int(f.premio.index[-1]) == ultima

    async def _janela_longa(self, simbolo: str, decisao: int) -> pd.DataFrame | None:
        """Janela de 1m com o aquecimento do ``fs-1`` (``JANELA_AO_VIVO_1M``): lida do banco só na
        primeira vez; depois só as velas novas (cache rolante). ``None`` se incompleta."""
        lista = self._longas.get(simbolo, [])
        inicio = lista[-1].abertura + M if lista else decisao - JANELA_AO_VIVO_1M * M
        novos = await self._candles.listar(simbolo, IntervaloColeta.M1, inicio, decisao)
        lista = [*lista, *novos][-JANELA_AO_VIVO_1M:]
        self._longas[simbolo] = lista
        if len(lista) < JANELA_AO_VIVO_1M or lista[-1].abertura != decisao - M:
            return None
        return para_quadro(lista)

    async def preparar(self, simbolo: str, velas: Sequence[Candle]) -> None:
        """Lê as fontes para a decisão da última vela de ``velas`` (espera os futuros do minuto)."""
        if not velas:
            return
        decisao = velas[-1].abertura + M
        inicio = decisao - JANELA_DERIVATIVOS_MS
        espera = 0.0
        while True:
            df_1s, fontes = await self._ler(simbolo, decisao, inicio)
            if self._completo(decisao, df_1s, fontes):
                longa = await self._janela_longa(simbolo, decisao)
                if longa is None:
                    self._prontas.pop(simbolo, None)
                    _log.warning(
                        "vantagem.janela_1m_incompleta", extra={"campos": {"simbolo": simbolo}}
                    )
                    return
                self._prontas[simbolo] = (decisao, df_1s, fontes, longa)
                return
            if espera >= self._espera_max_s:
                self._prontas.pop(simbolo, None)
                _log.warning("vantagem.fontes_incompletas", extra={"campos": {"simbolo": simbolo}})
                return
            await self._dormir(1.0)
            espera += 1.0

    def obter(
        self, simbolo: str, velas: Sequence[Candle]
    ) -> tuple[pd.DataFrame, FontesDerivativos, pd.DataFrame] | None:
        pronta = self._prontas.get(simbolo)
        if pronta is None or not velas or pronta[0] != velas[-1].abertura + M:
            return None  # preparada para outra decisão: não reaproveita
        return pronta[1], pronta[2], pronta[3]
