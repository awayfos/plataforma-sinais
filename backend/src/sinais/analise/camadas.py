"""Camadas do gráfico (HUD): pivôs HH/HL/LH/LL, BOS/CHoCH, zonas de oferta/demanda e regimes.

Usa as mesmas funções da análise (``pivos``, ``estrutura``, ``Niveis``), então o que o gráfico
desenha é exatamente o que o motor calculou. Tudo é causal: um pivô só aparece depois dos ``k``
candles que o confirmam, e as zonas usam só pivôs já confirmados.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd

from sinais.analise.estrutura import estrutura, pivos
from sinais.analise.indicadores import atr
from sinais.analise.quadro import para_quadro
from sinais.analise.regioes import Niveis
from sinais.api.esquemas import (
    Camadas,
    EventoCamada,
    PivoCamada,
    RegimeCamada,
    ZonaCamada,
)
from sinais.dados.modelos import Candle

_FORCA = ((4, "forte"), (3, "moderada"))


def _forca(toques: int) -> str:
    for minimo, nome in _FORCA:
        if toques >= minimo:
            return nome
    return "fraca"


def montar_camadas(
    df: pd.DataFrame,
    casas_preco: int = 2,
    k: int = 3,
    max_pivos: int = 40,
    max_eventos: int = 24,
    max_zonas_por_lado: int = 3,
    max_regimes: int = 24,
    tolerancia_atr: float = 0.5,
) -> Camadas:
    n = len(df)
    if n < 2 * k + 2:
        return Camadas()
    idx = df.index.to_numpy(dtype="int64")
    est = estrutura(df, k)
    p = pivos(df, k)
    topos, fundos = p["topo"].to_numpy(), p["fundo"].to_numpy()
    rot_t, rot_f = est["rotulo_topo"].to_numpy(), est["rotulo_fundo"].to_numpy()
    nome_t: dict[int, str] = {1: "HH", -1: "LH"}
    nome_f = {1: "HL", -1: "LL"}

    lista_pivos: list[PivoCamada] = []
    t_topo = t_fundo = int(idx[0])  # instante do último pivô de cada lado
    origem_topo = np.zeros(n, dtype="int64")
    origem_fundo = np.zeros(n, dtype="int64")
    for i in range(n):
        if i >= k and not np.isnan(topos[i]):
            t_topo = int(idx[i - k])
            if rot_t[i] in nome_t:
                lista_pivos.append(
                    PivoCamada(
                        t=t_topo,
                        preco=round(float(topos[i]), casas_preco),
                        rotulo=nome_t[int(rot_t[i])],  # type: ignore[arg-type]
                    )
                )
        if i >= k and not np.isnan(fundos[i]):
            t_fundo = int(idx[i - k])
            if rot_f[i] in nome_f:
                lista_pivos.append(
                    PivoCamada(
                        t=t_fundo,
                        preco=round(float(fundos[i]), casas_preco),
                        rotulo=nome_f[int(rot_f[i])],  # type: ignore[arg-type]
                    )
                )
        origem_topo[i], origem_fundo[i] = t_topo, t_fundo
    lista_pivos.sort(key=lambda x: x.t)

    eventos: list[EventoCamada] = []
    bos, choch = est["bos"].to_numpy(), est["choch"].to_numpy()
    for i in range(n):
        for tipo, serie in (("BOS", bos), ("CHOCH", choch)):
            s = int(serie[i])
            if s == 0:
                continue
            nivel = est["ultimo_topo" if s > 0 else "ultimo_fundo"].iloc[i]
            origem = int(origem_topo[i] if s > 0 else origem_fundo[i])
            if np.isnan(nivel) or origem >= int(idx[i]):
                continue
            eventos.append(
                EventoCamada(
                    tipo=tipo,  # type: ignore[arg-type]
                    sentido=1 if s > 0 else -1,
                    preco=round(float(nivel), casas_preco),
                    t_origem=origem,
                    t=int(idx[i]),
                )
            )

    # zonas: níveis fundidos por proximidade (como em regioes), faixa = ±0,25 ATR
    a = atr(df, 14).to_numpy()
    niveis = Niveis(60, 10)
    for i in range(n):
        tol = tolerancia_atr * a[i] if a[i] == a[i] else 0.0
        if not np.isnan(topos[i]):
            niveis.adicionar(float(topos[i]), tol, i)
        if not np.isnan(fundos[i]):
            niveis.adicionar(float(fundos[i]), tol, i)
    ultimo_c = float(df["c"].iloc[-1])
    meia = 0.25 * float(a[-1]) if a[-1] == a[-1] and a[-1] > 0 else 0.0005 * ultimo_c
    acima: list[ZonaCamada] = []
    abaixo: list[ZonaCamada] = []
    for preco, toques, primeiro in niveis.detalhes():
        oferta = preco > ultimo_c
        z = ZonaCamada(
            tipo="oferta" if oferta else "demanda",
            de=round(preco - meia, casas_preco),
            ate=round(preco + meia, casas_preco),
            toques=toques,
            forca=_forca(toques),  # type: ignore[arg-type]
            t_inicio=int(idx[max(primeiro - k, 0)]),
        )
        (acima if oferta else abaixo).append(z)
    acima.sort(key=lambda z: z.de)
    abaixo.sort(key=lambda z: -z.ate)
    # só zonas com 2+ toques; as listas já estão da mais próxima do preço para a mais distante,
    # então o corte por lado mantém as N mais próximas
    zonas = [z for z in acima if z.toques >= 2][:max_zonas_por_lado] + [
        z for z in abaixo if z.toques >= 2
    ][:max_zonas_por_lado]
    zonas.sort(key=lambda z: z.de)

    regimes: list[RegimeCamada] = []
    tend = est["tendencia"].to_numpy()
    ini = 0
    for i in range(1, n + 1):
        if i == n or tend[i] != tend[ini]:
            if tend[ini] != 0:
                regimes.append(
                    RegimeCamada(
                        t_ini=int(idx[ini]),
                        t_fim=int(idx[i - 1]),
                        tendencia=int(tend[ini]),  # type: ignore[arg-type]
                    )
                )
            ini = i

    return Camadas(
        pivos=lista_pivos[-max_pivos:],
        eventos=eventos[-max_eventos:],
        zonas=zonas,
        regimes=regimes[-max_regimes:],
    )


def montar_camadas_tempo(velas: Sequence[Candle], agora: int, casas_preco: int = 2) -> Camadas:
    """Camadas de um tempo gráfico qualquer (``velas`` já agregadas nesse tempo).

    Causal: só entram períodos encerrados (``abertura + intervalo <= agora``); o período em
    formação nunca vira pivô nem rompimento. Os instantes devolvidos são aberturas de períodos do
    próprio tempo gráfico, como os candles que o gráfico desenha.
    """
    fechadas = [v for v in velas if v.abertura + v.intervalo_ms <= agora]
    return montar_camadas(para_quadro(fechadas), casas_preco)
