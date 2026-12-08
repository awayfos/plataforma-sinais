"""Razões do trader mental: cada uma com lado (+1 comprador, −1 vendedor), força (0..1] e texto.

Só olham a ``Analise`` e o painel de situações do **mesmo fechamento** (dados já fechados) e os
sinais de sombra já registrados; nada de futuro. Todo número do texto vem desses dados.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from sinais.analise.leitura import TOQUES_FORTE, faixa_de, ler

if TYPE_CHECKING:
    from sinais.api.esquemas import Analise, SituacoesAgora

PRESSAO_MINIMA = 0.1
PROXIMIDADE_ATR = 0.5  # região "tocando" o preço
_EVENTO = {
    "BOS_ALTA": ("estrutura_bos", 1, "BOS de alta"),
    "BOS_BAIXA": ("estrutura_bos", -1, "BOS de baixa"),
    "CHOCH_ALTA": ("estrutura_choch", 1, "CHoCH de alta"),
    "CHOCH_BAIXA": ("estrutura_choch", -1, "CHoCH de baixa"),
}


@dataclass(frozen=True, slots=True)
class Razao:
    id: str
    texto: str
    sinal: int
    forca: float


def _preco(x: float) -> str:
    return f"{x:,.2f}".replace(",", "\0").replace(".", ",").replace("\0", ".")


def _frescor(idade: int | None) -> float:
    if idade is None:
        return 0.5
    return 1.0 if idade <= 15 else 0.0 if idade >= 120 else (120 - idade) / 105


def vetar(a: Analise) -> str | None:
    """Motivo de não operar: preço espremido entre duas regiões fortes (zona de decisão)."""
    r, s = a.regioes.resistencia, a.regioes.suporte
    if (
        faixa_de(a.regioes, a.indicadores.atr_15m) is not None
        and r is not None
        and s is not None
        and min(r.toques, s.toques) >= TOQUES_FORTE
    ):
        return "zona de decisão (preço entre resistência e suporte fortes)"
    return None


def extrair_razoes(
    a: Analise, situacoes: SituacoesAgora | None, sombra: Sequence[tuple[str, int]] = ()
) -> list[Razao]:
    saida: list[Razao] = []
    nomes = {1: "alta", -1: "baixa"}
    for tg in ("1m", "5m", "15m", "1h"):
        v = a.tendencia.get(tg, 0)
        if v:
            sinal = 1 if v > 0 else -1
            saida.append(
                Razao(f"tendencia_{tg}", f"tendência de {nomes[sinal]} em {tg}", sinal, 1.0)
            )
    ev = a.estrutura.ultimo_evento
    if ev is not None:
        id_, sinal, nome = _EVENTO[ev]
        forca = _frescor(a.estrutura.evento_ha_min)
        if forca > 0:
            saida.append(Razao(id_, nome, sinal, round(forca, 2)))
    saldo = a.volume.pressao_compradora
    if saldo is not None and abs(saldo) >= PRESSAO_MINIMA:
        sinal = 1 if saldo > 0 else -1
        parcela = a.volume.parcela_compradora
        if parcela is None:
            parcela = (saldo + 1) / 2
        lado = "compradores dominando" if sinal > 0 else "vendedores dominando"
        pct = round(parcela * 100)  # sempre a parcela compradora, como no painel
        saida.append(
            Razao(
                "pressao",
                f"{lado} (compradores {pct}%)",
                sinal,
                round(min(1.0, abs(saldo) / 0.5), 2),
            )
        )
    r, s = a.regioes.resistencia, a.regioes.suporte
    if r is not None and r.distancia_atr <= PROXIMIDADE_ATR and r.toques >= TOQUES_FORTE:
        forca = round(min(1.0, r.toques / 7), 2)
        saida.append(
            Razao(
                "regiao_resistencia",
                f"rejeição na resistência {_preco(r.preco)} tocada {r.toques}×",
                -1,
                forca,
            )
        )
    if s is not None and s.distancia_atr <= PROXIMIDADE_ATR and s.toques >= TOQUES_FORTE:
        forca = round(min(1.0, s.toques / 7), 2)
        saida.append(
            Razao(
                "regiao_suporte",
                f"defesa no suporte {_preco(s.preco)} tocado {s.toques}×",
                1,
                forca,
            )
        )
    for it in [] if situacoes is None else situacoes.itens:
        if it.conflito:
            continue
        sinal = 1 if it.aponta_para == "alta" else -1
        saida.append(
            Razao(f"situacao_{it.variacao}", f"situação {it.variacao}: {it.nome}", sinal, 1.0)
        )
    for nome, direcao in sombra:
        sinal = 1 if direcao > 0 else -1
        saida.append(Razao(f"sombra_{nome}", f"estratégia em sombra {nome}", sinal, 1.0))
    return saida


def leitura_do_momento(a: Analise) -> str:
    """Resumo da Leitura da IA para o pensamento (contexto e viés)."""
    lei = a.leitura or ler(a)
    return f"{lei.contexto.replace('_', ' ')}, viés {lei.vies} {lei.forca}"
