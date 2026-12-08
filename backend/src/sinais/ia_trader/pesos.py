"""Pesos das razões, aprendizado online e limiar do trader mental.

**Modelo.** ``S = Σ pesoᵣ · ladoᵣ · forçaᵣ``; o trader opera para o lado de ``sinal(S)`` quando
``|S| ≥ limiar``. A previsão registrada **antes** de cada operação é
``p̂ = σ(β·(|S| − limiar))`` (``β`` = 0,5): 0,5 exatamente no limiar. Ela é guardada com a operação.

**Aprendizado (só depois da liquidação, WIN/LOSS; empate e dado ausente não ensinam).** Para cada
razão ``r`` da operação, com ``xᵣ = ladoᵣ · direção · forçaᵣ`` (positivo = apoiou a operação)::

    n_r ← n_r + 1;  η_r = η0 · n_r / (n_r + N_MIN)
    peso_r ← clip( peso_r + η_r · (y − p̂) · β · xᵣ − η_r · λ · (peso_r − 1), 0, 3 )

``y`` = 1 se ganhou. Regressão logística online com encolhimento em direção ao prior 1 (λ = 0,1)
e taxa que só cresce com o número de observações da razão (N_MIN = 30): com poucos casos o peso
quase não se mexe. Pesos nunca ficam negativos (o lado de uma razão é semântico, não aprendido).
Cada atualização gera uma **versão nova e imutável** com data, motivo e contagens.

**Limiar.** Regra de frequência, nunca de acerto: o quantil dos ``|S|`` recentes que deixa passar
~``alvo_por_dia`` operações. Os resultados passados não entram.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

import numpy as np

from sinais.ia_trader.razoes import Razao

PRIOR = 1.0
BETA = 0.5
ETA0 = 0.05
LAMBDA = 0.1
N_MIN = 30
PESO_MIN, PESO_MAX = 0.0, 3.0
LIMIAR_INICIAL = 2.0
LIMIAR_MIN, LIMIAR_MAX = 1.0, 5.0
MINUTOS_DIA = 1440


@dataclass(frozen=True, slots=True)
class Contribuicao:
    razao: Razao
    peso: float
    contribuicao: float  # peso · lado · força


@dataclass(frozen=True, slots=True)
class Pesos:
    versao: int
    valores: Mapping[str, float]
    n: Mapping[str, int]
    limiar: float
    criado_em: int
    motivo: str

    @classmethod
    def inicial(cls) -> Pesos:
        return cls(0, {}, {}, LIMIAR_INICIAL, 0, "prior")

    def peso(self, razao_id: str) -> float:
        return self.valores.get(razao_id, PRIOR)

    def com_limiar(self, limiar: float, agora: int, motivo: str) -> Pesos:
        return replace(self, versao=self.versao + 1, limiar=limiar, criado_em=agora, motivo=motivo)


def pontuar(razoes: Sequence[Razao], pesos: Pesos) -> tuple[float, list[Contribuicao]]:
    cs = [Contribuicao(r, pesos.peso(r.id), pesos.peso(r.id) * r.sinal * r.forca) for r in razoes]
    return sum(c.contribuicao for c in cs), cs


def prob_prevista(modulo: float, limiar: float) -> float:
    return 1.0 / (1.0 + math.exp(-BETA * (modulo - limiar)))


def atualizar(
    pesos: Pesos,
    razoes: Sequence[tuple[str, int, float]],
    direcao: int,
    ganhou: bool,
    p_prevista: float,
    agora: int,
    motivo: str,
) -> Pesos:
    """Nova versão dos pesos. ``razoes``: (id, lado, força) da operação, como foram registradas."""
    y = 1.0 if ganhou else 0.0
    valores, n = dict(pesos.valores), dict(pesos.n)
    for id_, lado, forca in razoes:
        n[id_] = n.get(id_, 0) + 1
        eta = ETA0 * n[id_] / (n[id_] + N_MIN)
        w = valores.get(id_, PRIOR)
        x = lado * direcao * forca
        w = w + eta * (y - p_prevista) * BETA * x - eta * LAMBDA * (w - PRIOR)
        valores[id_] = min(PESO_MAX, max(PESO_MIN, w))
    return Pesos(pesos.versao + 1, valores, n, pesos.limiar, agora, motivo)


def limiar_por_frequencia(modulos: Sequence[float], alvo_por_dia: float) -> float:
    """Quantil de ``|S|`` que deixa passar ``alvo_por_dia`` avaliações por dia (1 por minuto)."""
    if len(modulos) < 60:
        return LIMIAR_INICIAL
    q = 1.0 - min(1.0, alvo_por_dia / MINUTOS_DIA)
    return float(min(LIMIAR_MAX, max(LIMIAR_MIN, np.quantile(np.asarray(modulos), q))))
