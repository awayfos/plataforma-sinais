"""Tipos do diário. Instantes em ms UTC; valores em centavos; payout em fração (0,86)."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Literal

from sinais.core.dominio import Direcao, Expiracao
from sinais.core.tempo import InstanteMs
from sinais.operacoes.liquidacao import ResultadoOperacao

type Origem = Literal["toque", "manual", "importado"]
type FonteResultado = Literal["binance", "manual"]
CORRETORAS = ("exnova", "polarium")
FUSO_BRASILIA_MS = -3 * 3_600_000  # sem horário de verão desde 2019
EDICAO_TOQUE_MS = 5 * 60_000


@dataclass(frozen=True, slots=True)
class NovaOperacao:
    usuario_id: int
    simbolo: str
    direcao: Direcao
    expiracao: Expiracao
    corretora: str
    entrada_t: InstanteMs
    vencimento_t: InstanteMs
    preco_entrada: Decimal | None
    valor_centavos: int
    payout: float
    origem: Origem
    criado_em: InstanteMs
    nota: str = ""
    setup: str = ""
    sinal_id: str | None = None
    print_id: int | None = None
    resultado: ResultadoOperacao | None = None
    resultado_fonte: FonteResultado | None = None


@dataclass(frozen=True, slots=True)
class Operacao:
    id: int
    usuario_id: int
    simbolo: str
    direcao: Direcao
    expiracao: Expiracao
    corretora: str
    entrada_t: InstanteMs
    vencimento_t: InstanteMs
    preco_entrada: Decimal | None
    valor_centavos: int
    payout: float
    origem: Origem
    criado_em: InstanteMs
    nota: str = ""
    setup: str = ""
    sinal_id: str | None = None
    print_id: int | None = None
    resultado: ResultadoOperacao | None = None
    resultado_fonte: FonteResultado | None = None
    preco_entrada_binance: Decimal | None = None
    preco_final: Decimal | None = None

    @property
    def lucro_centavos(self) -> int:
        if self.resultado is ResultadoOperacao.WIN:
            return round(self.valor_centavos * self.payout)
        if self.resultado is ResultadoOperacao.LOSS:
            return -self.valor_centavos
        return 0


def operacao_de(id_: int, n: NovaOperacao) -> Operacao:
    return Operacao(
        id=id_, usuario_id=n.usuario_id, simbolo=n.simbolo, direcao=n.direcao,
        expiracao=n.expiracao, corretora=n.corretora, entrada_t=n.entrada_t,
        vencimento_t=n.vencimento_t, preco_entrada=n.preco_entrada,
        valor_centavos=n.valor_centavos, payout=n.payout, origem=n.origem,
        criado_em=n.criado_em, nota=n.nota, setup=n.setup, sinal_id=n.sinal_id,
        print_id=n.print_id, resultado=n.resultado, resultado_fonte=n.resultado_fonte,
    )  # fmt: skip


@dataclass(frozen=True, slots=True)
class Preferencias:
    """Padrões do "Entrei" e limites da gestão de risco. Nunca credenciais de corretora."""

    corretora: str = "exnova"
    payout: float | None = None  # None: payout vigente cadastrado pelo admin
    valor_centavos: int | None = None  # valor padrão; None: banca × risco
    banca_centavos: int | None = None
    risco_pct: float = 1.0
    stop_perda_centavos: int | None = None
    stop_ganho_centavos: int | None = None
    max_perdas_seguidas: int = 3
    consentimento_dados: bool = False
    consentimento_em: InstanteMs | None = None
    # mapeamento de colunas da importação, por corretora: {"exnova": {"horario": 0, ...}}
    mapeamentos: dict[str, dict[str, Any]] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Print:
    id: int
    usuario_id: int
    tipo: str
    tamanho: int
    criado_em: InstanteMs
