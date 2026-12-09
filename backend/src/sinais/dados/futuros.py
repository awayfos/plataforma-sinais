"""Derivativos USD-M ao vivo (Fase 18): leitura das respostas REST/WebSocket e montagem das
``FontesDerivativos`` com a MESMA forma e a MESMA disponibilidade da pesquisa.

Regras de causalidade (nada é usado antes da publicação real):

- klines de futuros e do índice de prêmio: só velas **fechadas** (``abertura + 60 s ≤ agora``); a
  vela em formação que o REST devolve junto é descartada;
- funding: ``calc_time`` é o instante da liquidação; só entra depois dele;
- métricas de 5 min (OI histórico, razões long/short, taker): o carimbo é o do REST; o filtro de
  ``fs3.disponibilidade`` aplica o mesmo atraso (5 min + 1 s) da pesquisa. A linha só existe se o
  REST a devolveu completa (as quatro séries com o mesmo carimbo), como no arquivo da pesquisa;
  ``observado_em`` registra quando o coletor a viu (auditoria);
- mark price (1 s) e liquidações são só ao vivo (sem arquivo de pesquisa): são gravados, mas não
  alimentam o ``fs-3``.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any

import pandas as pd

from sinais.core.tempo import InstanteMs
from sinais.features.fs3 import CINCO_MIN_MS, MINUTO_MS, FontesDerivativos

# Carimbo do REST (``futures/data``) menos o carimbo ``create_time`` do arquivo da pesquisa, para o
# mesmo período. O job ``fontes-vivas`` mede isso contra o arquivo de ontem e falha se divergir;
# enquanto for 0, o carimbo do REST vale como o do arquivo.
DESLOCAMENTO_CARIMBO_MS = 0
INTERVALO_FUNDING_H = 8.0  # BTCUSDT/ETHUSDT; fundingInfo diz o intervalo, ver doc da Fase 18
LIMITE_KLINES = 1500


class ErroFuturos(ValueError):
    """Resposta de futuros fora do formato."""


@dataclass(frozen=True, slots=True)
class VelaFuturos:
    simbolo: str
    abertura: InstanteMs
    o: float
    h: float
    l: float  # noqa: E741 - mesmo nome das colunas da pesquisa
    c: float
    v: float
    vb: float  # volume de compra agressora (taker buy base)
    n: int


@dataclass(frozen=True, slots=True)
class Funding:
    simbolo: str
    calc_time: InstanteMs
    taxa: float
    intervalo_h: float = INTERVALO_FUNDING_H


@dataclass(frozen=True, slots=True)
class Metrica:
    simbolo: str
    carimbo: InstanteMs
    oi: float
    oi_valor: float
    ls_top_pos: float
    ls_contas: float
    taker_ls: float
    observado_em: InstanteMs = 0


@dataclass(frozen=True, slots=True)
class OiInstantaneo:
    simbolo: str
    t: InstanteMs
    oi: float


@dataclass(frozen=True, slots=True)
class MarkPrice:
    simbolo: str
    t: InstanteMs
    mark: float
    indice: float
    funding: float
    proximo_funding: InstanteMs


@dataclass(frozen=True, slots=True)
class Liquidacao:
    simbolo: str
    t: InstanteMs
    lado: str  # BUY / SELL (lado da ordem de liquidação)
    preco: float
    qtd: float


def _num(valor: object, campo: str) -> float:
    try:
        x = float(Decimal(str(valor)))
    except (InvalidOperation, ValueError):
        raise ErroFuturos(f"campo {campo} não numérico") from None
    if x != x or x in (float("inf"), float("-inf")):
        raise ErroFuturos(f"campo {campo} não finito")
    return x


def _inteiro(valor: object, campo: str) -> int:
    try:
        return int(str(valor))
    except (TypeError, ValueError):
        raise ErroFuturos(f"campo {campo} não inteiro") from None


def de_linha_klines(simbolo: str, linha: Sequence[Any]) -> VelaFuturos:
    """Linha de ``/fapi/v1/klines`` ou ``/fapi/v1/premiumIndexKlines`` (12 campos; no prêmio, ``v``
    e ``vb`` vêm zerados). Índices: 0 abertura, 1-4 OHLC, 5 volume, 8 negócios, 9 taker buy base."""
    if not isinstance(linha, Sequence) or len(linha) < 10:
        raise ErroFuturos(f"{simbolo}: linha de kline incompleta")
    return VelaFuturos(
        simbolo,
        _inteiro(linha[0], "abertura"),
        _num(linha[1], "o"),
        _num(linha[2], "h"),
        _num(linha[3], "l"),
        _num(linha[4], "c"),
        _num(linha[5], "v"),
        _num(linha[9], "vb"),
        _inteiro(linha[8], "n"),
    )


def so_fechadas(velas: Sequence[VelaFuturos], agora_ms: InstanteMs) -> list[VelaFuturos]:
    """Descarta a vela em formação: só vale a que já fechou em ``agora_ms``."""
    return [v for v in velas if v.abertura + MINUTO_MS <= agora_ms]


def de_funding_rest(item: Mapping[str, Any], intervalo_h: float = INTERVALO_FUNDING_H) -> Funding:
    try:
        return Funding(
            str(item["symbol"]),
            _inteiro(item["fundingTime"], "fundingTime"),
            _num(item["fundingRate"], "fundingRate"),
            intervalo_h,
        )
    except KeyError as erro:
        raise ErroFuturos(f"funding sem campo {erro}") from None


def de_oi_instantaneo(item: Mapping[str, Any]) -> OiInstantaneo:
    try:
        return OiInstantaneo(
            str(item["symbol"]), _inteiro(item["time"], "time"), _num(item["openInterest"], "oi")
        )
    except KeyError as erro:
        raise ErroFuturos(f"openInterest sem campo {erro}") from None


def _por_carimbo(
    itens: Sequence[Mapping[str, Any]], campos: Sequence[str]
) -> dict[int, list[float]]:
    saida: dict[int, list[float]] = {}
    for it in itens:
        try:
            saida[_inteiro(it["timestamp"], "timestamp")] = [_num(it[c], c) for c in campos]
        except KeyError as erro:
            raise ErroFuturos(f"métrica sem campo {erro}") from None
    return saida


def juntar_metricas(
    simbolo: str,
    oi_hist: Sequence[Mapping[str, Any]],
    ls_top: Sequence[Mapping[str, Any]],
    ls_contas: Sequence[Mapping[str, Any]],
    taker: Sequence[Mapping[str, Any]],
    observado_em: InstanteMs,
    deslocamento_ms: int = DESLOCAMENTO_CARIMBO_MS,
) -> list[Metrica]:
    """Junta as quatro séries de 5 min (``futures/data/*``) pelo carimbo. Só entram carimbos
    presentes nas QUATRO (a pesquisa também só tem linha completa)."""
    oi = _por_carimbo(oi_hist, ("sumOpenInterest", "sumOpenInterestValue"))
    top = _por_carimbo(ls_top, ("longShortRatio",))
    cont = _por_carimbo(ls_contas, ("longShortRatio",))
    tk = _por_carimbo(taker, ("buySellRatio",))
    comuns = sorted(oi.keys() & top.keys() & cont.keys() & tk.keys())  # carimbos do REST
    return [
        Metrica(
            simbolo,
            t - deslocamento_ms,
            oi[t][0],
            oi[t][1],
            top[t][0],
            cont[t][0],
            tk[t][0],
            observado_em,
        )
        for t in comuns
    ]


def de_mark_price_ws(texto: str) -> MarkPrice | None:
    """Mensagem ``markPriceUpdate`` do stream ``<simbolo>@markPrice@1s`` (combinado ou não)."""
    try:
        msg = json.loads(texto)
    except ValueError:
        raise ErroFuturos("JSON inválido") from None
    d = msg.get("data", msg) if isinstance(msg, dict) else None
    if not isinstance(d, dict):
        raise ErroFuturos("mensagem sem objeto de dados")
    if d.get("e") != "markPriceUpdate":
        return None
    try:
        return MarkPrice(
            str(d["s"]),
            _inteiro(d["E"], "E"),
            _num(d["p"], "p"),
            _num(d["i"], "i"),
            _num(d["r"], "r"),
            _inteiro(d["T"], "T"),
        )
    except KeyError as erro:
        raise ErroFuturos(f"markPrice sem campo {erro}") from None


def de_force_order_ws(texto: str) -> Liquidacao | None:
    """Mensagem ``forceOrder``: preço médio ``ap`` e quantidade executada ``z``."""
    try:
        msg = json.loads(texto)
    except ValueError:
        raise ErroFuturos("JSON inválido") from None
    d = msg.get("data", msg) if isinstance(msg, dict) else None
    if not isinstance(d, dict):
        raise ErroFuturos("mensagem sem objeto de dados")
    if d.get("e") != "forceOrder":
        return None
    try:
        o = d["o"]
        preco = _num(o["ap"], "ap")
        if preco <= 0:
            preco = _num(o["p"], "p")
        qtd = _num(o["z"], "z")
        if qtd <= 0:
            qtd = _num(o["q"], "q")
        lado = str(o["S"])
        if lado not in ("BUY", "SELL"):
            raise ErroFuturos(f"lado inválido: {lado}")
        return Liquidacao(str(o["s"]), _inteiro(o["T"], "T"), lado, preco, qtd)
    except (KeyError, TypeError) as erro:
        raise ErroFuturos(f"forceOrder sem campo {erro}") from None


def _quadro_velas(velas: Sequence[VelaFuturos]) -> pd.DataFrame | None:
    if not velas:
        return None
    df = pd.DataFrame(
        {k: [getattr(v, k) for v in velas] for k in ("o", "h", "l", "c", "v", "vb", "n")},
        index=pd.Index([v.abertura for v in velas], name="abertura"),
    ).astype("float64")
    return df[~df.index.duplicated()].sort_index()


def montar_fontes(
    futuros: Sequence[VelaFuturos],
    premio: Sequence[VelaFuturos],
    funding: Sequence[Funding],
    metricas: Sequence[Metrica],
) -> FontesDerivativos:
    """Mesmas colunas e dtypes dos leitores de ``dados.derivativos`` (a pesquisa). Sem livro: o
    ``bookDepth`` só existe no arquivo; sem ele as ``d_livro_*`` ficam ausentes e a estratégia
    cujo artefato as exige não emite."""
    fund = None
    if funding:
        fund = pd.DataFrame(
            {
                "taxa": [f.taxa for f in funding],
                "intervalo_h": [f.intervalo_h for f in funding],
            },
            index=pd.Index([f.calc_time for f in funding], name="calc_time"),
        ).astype("float64")
        fund = fund[~fund.index.duplicated()].sort_index()
    met = None
    if metricas:
        met = pd.DataFrame(
            {
                "oi": [m.oi for m in metricas],
                "oi_valor": [m.oi_valor for m in metricas],
                "ls_top_pos": [m.ls_top_pos for m in metricas],
                "ls_contas": [m.ls_contas for m in metricas],
                "taker_ls": [m.taker_ls for m in metricas],
            },
            index=pd.Index([m.carimbo for m in metricas], name="create_time"),
        ).astype("float64")
        met = met[~met.index.duplicated()].sort_index()
    return FontesDerivativos(
        futuros=_quadro_velas(futuros), premio=_quadro_velas(premio), funding=fund, metrics=met
    )


def carimbo_5min(t: InstanteMs) -> InstanteMs:
    return t - t % CINCO_MIN_MS
