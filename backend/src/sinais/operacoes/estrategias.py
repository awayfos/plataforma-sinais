"""Estratégias plugáveis do motor de sinais ao vivo.

Uma estratégia recebe as velas de 1m **fechadas** de um ativo (a decisão é o fechamento da
última) e devolve candidatos. Nenhum sinal é inventado: só emitem

- ``EstrategiaCampeaoV2``: o campeão aprovado do registro de modelos (ADR-09) **e** um preditor
  ao vivo para ele. Hoje não há campeão (Fase 6b: nenhuma combinação aprovada) nem preditor ao
  vivo, então não emite nada;
- ``EstrategiaSituacoes``: os detectores pré-registrados da Fase 6c (``sinais.situacoes``),
  **só em modo sombra** (nenhuma situação aprovada; design do motor de situações §7).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol

import pandas as pd

from sinais.analise.quadro import para_quadro
from sinais.core.dominio import ROTULOS_EXPIRACAO, Direcao, Expiracao
from sinais.dados.modelos import Candle

_M = 60_000


@dataclass(frozen=True, slots=True)
class Candidato:
    estrategia: str
    simbolo: str
    expiracao: Expiracao
    direcao: Direcao


class Estrategia(Protocol):
    nome: str
    so_sombra: bool

    def avaliar(self, simbolo: str, velas: Sequence[Candle]) -> list[Candidato]: ...


type BuscaCampeao = Callable[[str, str], str | None]
# (símbolo, rótulo da expiração, versão do campeão, velas de 1m) → direção ou None
type Preditor = Callable[[str, str, str, Sequence[Candle]], Direcao | None]


class EstrategiaCampeaoV2:
    """Campeão do modelo de direção v2. Nome por versão: ``modelo_v2:<versão>``."""

    nome = "modelo_v2"
    so_sombra = False

    def __init__(
        self,
        campeao: BuscaCampeao,
        preditor: Preditor | None = None,
        expiracoes: Sequence[Expiracao] = tuple(Expiracao),
    ) -> None:
        self._campeao = campeao
        self._preditor = preditor
        self._expiracoes = tuple(expiracoes)

    def avaliar(self, simbolo: str, velas: Sequence[Candle]) -> list[Candidato]:
        saida: list[Candidato] = []
        for e in self._expiracoes:
            rotulo = ROTULOS_EXPIRACAO[e]
            versao = self._campeao(simbolo, rotulo)
            if versao is None or self._preditor is None:
                continue
            direcao = self._preditor(simbolo, rotulo, versao, velas)
            if direcao in (Direcao.COMPRA, Direcao.VENDA):
                saida.append(Candidato(f"modelo_v2:{versao}", simbolo, e, direcao))
        return saida


def _detectar_padrao(df: pd.DataFrame) -> pd.DataFrame:
    from sinais.situacoes.motor import detectar_todas

    return detectar_todas(df)


class EstrategiaSituacoes:
    """Situações S1–S8 (todas as variações e espelhos), só sombra. Um candidato por evento da
    **última** decisão; eventos em conflito (direções opostas no mesmo minuto) ficam de fora
    (design §9b.6). 15 min é a expiração principal (design do motor de situações §9)."""

    nome = "situacoes"
    so_sombra = True

    def __init__(
        self,
        detectar: Callable[[pd.DataFrame], pd.DataFrame] = _detectar_padrao,
        janela_min: int = 1440,
        minimo: int = 240,
        expiracoes: Sequence[Expiracao] = (Expiracao.M15,),
    ) -> None:
        self._detectar = detectar
        self._janela = janela_min
        self._minimo = minimo
        self._expiracoes = tuple(expiracoes)

    def avaliar(self, simbolo: str, velas: Sequence[Candle]) -> list[Candidato]:
        janela = list(velas)[-self._janela :]
        if len(janela) < self._minimo:
            return []
        eventos = self._detectar(para_quadro(janela))
        if eventos.empty:
            return []
        decisao = janela[-1].abertura + _M
        ultimos = eventos[(eventos["decisao"] == decisao) & ~eventos["conflito"].astype(bool)]
        return [
            Candidato(
                f"situacao:{ev.variacao}:{ev.espelho}",
                simbolo,
                e,
                Direcao.COMPRA if int(ev.direcao) > 0 else Direcao.VENDA,
            )
            for ev in ultimos.itertuples(index=False)
            for e in self._expiracoes
        ]


def estrategias_padrao(
    campeao: BuscaCampeao,
    preditor: Preditor | None = None,
    extras: Sequence[Estrategia] = (),
) -> list[Estrategia]:
    """``extras``: estratégias só de sombra (ex.: ``vantagem.vivo.EstrategiaVantagem``)."""
    return [EstrategiaCampeaoV2(campeao, preditor), EstrategiaSituacoes(), *extras]
