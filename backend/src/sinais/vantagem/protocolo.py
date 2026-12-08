"""Protocolo confirmatório da Fase 6d: limiares registrados e potência sob a regra de aprovação.

``LIMIARES_REGISTRADOS``: limiares de |p − 0,5| do modelo congelado do mês-canário (2026-11: treino
2026-04..09, calibração 2026-10), calculados com o código da tag ``fase-06d-congelada`` e os dados
carregados desde ``INICIO_CONFIRMATORIA``. A rodada confirmatória recalcula o mesmo modelo e
**para** se algum valor diferir mais que ``TOLERANCIA`` (``verificar_limiares``).
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from scipy.stats import binom

from sinais.backtest.metricas import benjamini_hochberg, wilson

INICIO_CONFIRMATORIA = "2026-01"
MES_CANARIO = "2026-11"
TOLERANCIA = 1e-6
# (ativo, expiração, configuração, nível) → limiar; vem da rodada-canário (ver o pré-registro)
# (runs 46669846088 e 46726563986: três rodadas com início 2026-01, valores idênticos bit a bit)
LIMIARES_REGISTRADOS: dict[tuple[str, str, str, str], float] = {
    ("ETHUSDT", "15m", "B", "5%"): 0.15062910043843114,
    ("ETHUSDT", "15m", "B", "10%"): 0.12467596911801172,
    ("ETHUSDT", "30m", "B", "2%"): 0.22954276644966662,
}


def verificar_limiares(
    congelados: Sequence[Mapping[str, Any]],
    registrados: Mapping[tuple[str, str, str, str], float],
    tolerancia: float = TOLERANCIA,
) -> list[str]:
    """Problemas encontrados (lista vazia = reprodução exata)."""
    if not registrados:
        return ["nenhum limiar registrado"]
    por_chave = {(c["ativo"], c["exp"]): c for c in congelados}
    problemas = []
    for (ativo, exp, cfg, nivel), valor in registrados.items():
        c = por_chave.get((ativo, exp))
        if c is None:
            problemas.append(f"{ativo} {exp}: modelo congelado ausente")
            continue
        obtido = float(c["limiares"][cfg][nivel])
        if not math.isfinite(obtido) or abs(obtido - valor) > tolerancia:
            problemas.append(f"{ativo} {exp} {cfg} {nivel}: registrado {valor}, obtido {obtido}")
    return problemas


@dataclass(frozen=True)
class Teste:
    nome: str
    p: float  # taxa real suposta
    ops_dia: float


def poder(
    testes: Sequence[Teste],
    meses: int,
    p_eq: float,
    margem: float = 0.01,
    frac_meses: float = 0.7,
    n_min: int = 300,
    q: float = 0.05,
    simulacoes: int = 20_000,
    semente: int = 0,
    dias_mes: float = 30.4,
) -> dict[str, float]:
    """Probabilidade de cada teste passar na regra completa (n, Wilson > p* + margem, fração de
    meses acima de p*, BH sobre a família). Meses com número fixo de operações; testes independentes
    (os aninhados, como 5% ⊂ 10%, são positivamente correlacionados: a chance de "pelo menos um" é
    um teto)."""
    rng = np.random.default_rng(semente)
    k = len(testes)
    passa = np.zeros((simulacoes, k), dtype=bool)
    for s in range(simulacoes):
        pv = []
        ok_crit = []
        for t in testes:
            n_mes = int(round(t.ops_dia * dias_mes))
            w_mes = rng.binomial(n_mes, t.p, size=meses)
            n, w = n_mes * meses, int(w_mes.sum())
            acima = (w_mes / n_mes > p_eq).mean() if n_mes >= 10 else 0.0
            ok_crit.append(n >= n_min and wilson(w, n)[0] > p_eq + margem and acima >= frac_meses)
            pv.append(float(binom.sf(w - 1, n, p_eq)))
        bh = benjamini_hochberg(pv, q)
        passa[s] = np.array(ok_crit) & np.array(bh)
    saida = {t.nome: float(passa[:, i].mean()) for i, t in enumerate(testes)}
    saida["pelo menos um"] = float(passa.any(axis=1).mean())
    return saida
