"""Plano de entrada de um sinal ao vivo com as regras **pré-registradas** do motor de situações
(design §9b.1, ``sinais.situacoes.simulacao``), as mesmas da simulação:

- vencimento alinhado ao relógio da corretora mirado na decisão (``janela_valida``); o sinal só
  vale se ``vencimento − decisão ≤ grade`` (15 min: entre 5 e 15 min até o vencimento);
- entrada simulada num segundo inteiro entre decisão + 2 s e + 10 s, sorteado por hash da própria
  decisão (``deslocamento_entrada``), e que precisa cair até o prazo de compra;
- ``janela_ate`` (para a tela) = prazo de compra − margem de latência.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from sinais.core.tempo import InstanteMs
from sinais.corretoras.regras import RegraVencimento
from sinais.situacoes.parametros import EXECUCAO, Execucao
from sinais.situacoes.simulacao import deslocamento_entrada, janela_valida

MARGEM_LATENCIA_MS = 2000


@dataclass(frozen=True, slots=True)
class PlanoEntrada:
    vencimento_t: InstanteMs
    janela_ate: InstanteMs
    entrada_t: InstanteMs
    valida: bool  # False → FORA_DA_JANELA


def plano_entrada(
    decisao_t: InstanteMs,
    regra: RegraVencimento,
    execucao: Execucao = EXECUCAO,
    margem_ms: int = MARGEM_LATENCIA_MS,
) -> PlanoEntrada:
    d = np.array([decisao_t], dtype="int64")
    alvo, valida = janela_valida(d, regra)
    desloc = deslocamento_entrada(
        d, execucao.semente, execucao.entrada_min_s, execucao.entrada_max_s
    )
    vencimento = int(alvo[0])
    entrada = decisao_t + 1000 * int(desloc[0])
    prazo = regra.prazo_compra(vencimento)
    return PlanoEntrada(
        vencimento_t=vencimento,
        janela_ate=max(decisao_t, prazo - margem_ms),
        entrada_t=entrada,
        valida=bool(valida[0]) and entrada <= prazo,
    )
