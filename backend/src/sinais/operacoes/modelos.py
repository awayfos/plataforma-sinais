"""Tipos do motor de sinais ao vivo. Instantes em ms UTC; preços em ``Decimal``."""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from sinais.core.dominio import Direcao, Expiracao
from sinais.core.tempo import InstanteMs
from sinais.operacoes.liquidacao import ResultadoOperacao

type Modo = Literal["sombra", "publico"]
SOMBRA: Modo = "sombra"
PUBLICO: Modo = "publico"
type NivelAlerta = Literal["aviso", "desligamento"]


def novo_id(t_ms: int | None = None) -> str:
    """UUID v7 (RFC 9562): 48 bits de ms + 74 bits aleatórios; ordena pelo tempo."""
    ms = time.time_ns() // 1_000_000 if t_ms is None else t_ms
    aleatorio = int.from_bytes(os.urandom(10), "big")
    valor = (ms & ((1 << 48) - 1)) << 80
    valor |= 0x7 << 76
    valor |= ((aleatorio >> 62) & 0xFFF) << 64
    valor |= 0b10 << 62
    valor |= aleatorio & ((1 << 62) - 1)
    h = f"{valor:032x}"
    return f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:]}"


@dataclass(frozen=True, slots=True)
class NovoSinal:
    estrategia: str
    simbolo: str
    direcao: Direcao
    expiracao: Expiracao
    decisao_t: InstanteMs
    janela_ate: InstanteMs
    preco_referencia: Decimal
    tolerancia: Decimal | None
    vencimento_t: InstanteMs
    modo: Modo
    entrada_t: InstanteMs  # entrada simulada (decisão + 2..10 s, hash da decisão)
    # Já liquidado na gravação (FORA_DA_JANELA: fora das regras pré-registradas).
    resultado: ResultadoOperacao | None = None


@dataclass(frozen=True, slots=True)
class SinalRegistrado:
    id: str
    estrategia: str
    simbolo: str
    direcao: Direcao
    expiracao: Expiracao
    decisao_t: InstanteMs
    janela_ate: InstanteMs
    preco_referencia: Decimal
    tolerancia: Decimal | None
    vencimento_t: InstanteMs
    modo: Modo
    entrada_t: InstanteMs
    preco_entrada: Decimal | None = None
    preco_final: Decimal | None = None
    resultado: ResultadoOperacao | None = None
    liquidado_em: InstanteMs | None = None


def registrado(id_: str, n: NovoSinal) -> SinalRegistrado:
    return SinalRegistrado(
        id=id_, estrategia=n.estrategia, simbolo=n.simbolo, direcao=n.direcao,
        expiracao=n.expiracao, decisao_t=n.decisao_t, janela_ate=n.janela_ate,
        preco_referencia=n.preco_referencia, tolerancia=n.tolerancia,
        vencimento_t=n.vencimento_t, modo=n.modo, entrada_t=n.entrada_t,
        resultado=n.resultado, liquidado_em=None if n.resultado is None else n.decisao_t,
    )  # fmt: skip


@dataclass(frozen=True, slots=True)
class EstadoEstrategia:
    """Trava por estratégia × ativo × expiração. Sem linha: ligada (se aprovada)."""

    estrategia: str
    simbolo: str
    expiracao: Expiracao
    ligada: bool
    motivo: str
    alerta_ativo: bool
    atualizado_em: InstanteMs
    # Rearmada pelo admin: o monitor só conta sinais decididos a partir daqui (janela nova).
    rearmado_em: InstanteMs | None = None


@dataclass(frozen=True, slots=True)
class Contagem:
    """Agregado de uma estratégia × ativo × expiração × modo (calculado no banco)."""

    estrategia: str
    simbolo: str
    expiracao: Expiracao
    modo: Modo
    por_resultado: dict[str, int]  # WIN, LOSS, EMPATE, SEM_DADO, FORA_DA_*, PENDENTE
    n_100: int  # últimos 100 decididos (WIN/LOSS)
    win_100: int


@dataclass(frozen=True, slots=True)
class EstatisticaPublica:
    simbolo: str
    expiracao: Expiracao
    n: int  # WIN + LOSS
    wins: int
    inicio: InstanteMs
    fim: InstanteMs


@dataclass(frozen=True, slots=True)
class Alerta:
    id: int
    t: InstanteMs
    nivel: NivelAlerta
    estrategia: str
    simbolo: str
    expiracao: Expiracao
    mensagem: str
