"""Harness do pré-registro B: lead-lag (H-LL), fluxo (H-FLUXO) e sessões/regime (H-SESSAO).

Congelado em ``docs/pesquisa/preregistro-leadlag-fluxo.md`` **antes de qualquer resultado**.
Só dados públicos da Binance (aggTrades spot e USD-M, reduzidos a barras de 1 s por tempo de
EVENTO). Nada aqui vira sinal, probabilidade ou texto de produto.

Causalidade: uma barra de 1 s que começa em ``t`` só é conhecida em ``t + 1000``. Uma decisão ``D``
(minuto cheio) usa só barras que terminam em ``D`` ou antes; a entrada é o preço da última barra
terminada em ``D + ENTRADA_S``; o vencimento, em ``D + ENTRADA_S + h min``. Spot e futuros usam a
mesma grade de tempo de evento (``transact_time``).

Robustez do corretor (cliente): o preço da Exnova acompanha a Binance com desvio de US$ 1–5 em
momentos muito voláteis. Toda operação registra ``|fechamento − entrada|``; quase-empates
(``<= LIMIAR_QUASE_EMPATE_USD``) poderiam virar com o desvio. Sob a regra **pessimista** todo
quase-empate conta como derrota, e um teste só é aprovado se passar também nela.

Honestidade: nenhum parâmetro é escolhido por resultado. ``HASH_PARAMETROS`` fixa os parâmetros e
um teste exige que o documento do pré-registro traga o mesmo hash e o SHA-256 das fontes. A etapa
confirmatória é recusada antes de ``DATA_MIN_CONFIRMATORIA``.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from sinais.backtest.metricas import benjamini_hochberg, wilson
from sinais.vantagem.pullback_mtf import _nivel_cluster  # bootstrap por dia (mesma inferência)

# ------------------------------------------------------------------ critérios (iguais ao B-MTF)
PAYOUT = 0.86
P_EQ = 1.0 / (1.0 + PAYOUT)  # 53,76%
N_MINIMO = 300
DIAS_MINIMOS = 30
BOOTSTRAP = 10_000
SEMENTE_BOOTSTRAP = 20261210
Q_BH = 0.05
DIA_MS = 86_400_000
MIN_MS = 60_000
LIVRO_AVISO = "pesquisa pré-registrada — não validado — não é sinal"

# ------------------------------------------------------------------ dados e etapas
FONTES = ("BTCspot", "ETHspot", "BTCfut", "ETHfut")
ATIVOS = ("BTCUSDT", "ETHUSDT")
SIMBOLO_DA_FONTE = {"BTCspot": "BTCUSDT", "ETHspot": "ETHUSDT", "BTCfut": "BTCUSDT",
                    "ETHfut": "ETHUSDT"}  # fmt: skip
SPOT_DO_ATIVO = {"BTCUSDT": "BTCspot", "ETHUSDT": "ETHspot"}
FUT_DO_ATIVO = {"BTCUSDT": "BTCfut", "ETHUSDT": "ETHfut"}
ETAPAS: dict[str, tuple[str, str]] = {
    "exploratoria": ("2025-11", "2026-04"),
    "validacao": ("2026-05", "2026-10"),
    "confirmatoria": ("2027-01", "2027-06"),
}
DATA_MIN_CONFIRMATORIA = date(2027, 7, 15)  # depois da publicação de 2027-06 na Binance

# ------------------------------------------------------------------ execução e walk-forward
ENTRADA_S = 5  # entrada no preço da última barra terminada em D + 5 s
HORIZONTES_MIN = (1, 5, 15)
MESES_TREINO_MIN = 2  # os 2 primeiros meses da etapa só treinam
PURGA_MS = 20 * MIN_MS  # treino sem decisões nos 20 min antes do teste (rótulo ≤ 15 min + entrada)
EMBARGO_MS = 60 * MIN_MS  # teste sem decisões nos 60 min iniciais
MIN_OPS_SELECAO = 200  # operações mínimas no treino para a janela N ser elegível

# ------------------------------------------------------------------ sinais
JANELA_VOL_S = 3600  # desvio-padrão de 1 s medido nos 3600 s anteriores
N_CANDIDATOS_S = (5, 15, 30, 60, 180, 300)  # janelas do líder; escolhida só no treino
MODOS = ("lider", "divergencia")  # líder: move do líder; divergência: líder − alvo (catch-up)
PARES_LL = (("BTCfut", "ETHspot"), ("BTCspot", "ETHspot"), ("BTCfut", "BTCspot"),
            ("ETHfut", "ETHspot"))  # fmt: skip
Z_LIDER = 2.0
FEATURES_FLUXO = ("imbalance", "burst", "cvd_div", "liq_proxy")
JANELA_IMBALANCE_S = 300
Z_IMBALANCE = 2.0
JANELA_BURST_S = 60
RAZAO_BURST = 3.0
JANELA_CVD_S = 900
Z_CVD_MIN = 1.0
JANELA_LIQ_S = 60
Z_LIQ = 4.0
SESSAO_LIDER_N_S = 60  # sinal fixo do H-SESSAO (sem seleção): líder BTCfut, janela 60 s
SESSAO_HORIZONTE_MIN = 5
SINAIS_SESSAO = ("lider60", "imbalance300")

# ------------------------------------------------------------------ sessões e regime (causais)
CELULAS_SESSAO = ("fim_de_semana", "ny_abertura", "asia", "londres")
CELULAS_REGIME = ("vol_baixa", "vol_media", "vol_alta")
CELULAS = (*CELULAS_SESSAO, *CELULAS_REGIME)
ASIA_UTC = (0, 7)  # [00h, 07h) UTC
LONDRES_UTC = (7, 12)  # [07h, 12h) UTC (fora da janela de NY e dos fins de semana)
NY_ABERTURA_MIN = (8 * 60 + 30, 10 * 60 + 30)  # 09:30 America/New_York ± 1 h (com horário de verão)
ATR_PERIODO = 14
ATR_HISTORICO_MIN = 7 * 1440  # percentil contra os 7 dias anteriores (inclui o atual)
ATR_MIN_HISTORICO = 1440
TERCIS = (1 / 3, 2 / 3)

# ------------------------------------------------------------------ robustez do corretor
# O cliente diz que o preço da Exnova desvia US$ 1–5 da Binance. BTC: US$ 5 (o teto do cliente).
# ETH: US$ 0,50 — escolha pré-registrada, deliberadamente conservadora (a razão de preços BTC/ETH
# de ~30 daria ~US$ 0,17; o valor 0,50 é ~3x isso, para o cenário pessimista ser pessimista).
LIMIAR_QUASE_EMPATE_USD = {"BTCUSDT": 5.0, "ETHUSDT": 0.5}


# ------------------------------------------------------------------ família
def _id_ll(lider: str, alvo: str, modo: str, h: int) -> str:
    return f"LL|{lider}->{alvo}|{modo}|{h}m"


def _id_fluxo(feature: str, h: int) -> str:
    return f"FLUXO|{feature}|{h}m"


def _id_sessao(sinal: str, celula: str) -> str:
    return f"SESSAO|{sinal}|{celula}"


def familia() -> list[tuple[str, str]]:
    """Todos os testes da família de BH, em ordem fixa: (ativo-alvo, grupo)."""
    saida: list[tuple[str, str]] = []
    for lider, alvo in PARES_LL:
        for modo in MODOS:
            saida += [
                (SIMBOLO_DA_FONTE[alvo], _id_ll(lider, alvo, modo, h)) for h in HORIZONTES_MIN
            ]
    for a in ATIVOS:
        saida += [(a, _id_fluxo(f, h)) for f in FEATURES_FLUXO for h in HORIZONTES_MIN]
    for a in ATIVOS:
        saida += [(a, _id_sessao(s, c)) for s in SINAIS_SESSAO for c in CELULAS]
    return saida


def parametros_congelados() -> dict[str, object]:
    return {
        "dados": {"fontes": FONTES, "barras": "aggTrades->1s por tempo de evento"},
        "execucao": {
            "entrada_s": ENTRADA_S,
            "horizontes_min": HORIZONTES_MIN,
            "empate": "devolve (fora do n)",
            "uma_operacao_por_vencimento": True,
        },  # fmt: skip
        "walk_forward": {
            "meses_treino_min": MESES_TREINO_MIN,
            "purga_ms": PURGA_MS,
            "embargo_ms": EMBARGO_MS,
            "min_ops_selecao": MIN_OPS_SELECAO,
            "janela": "expansiva por mês",
        },  # fmt: skip
        "ll": {
            "janela_vol_s": JANELA_VOL_S,
            "n_candidatos_s": N_CANDIDATOS_S,
            "modos": MODOS,
            "pares": PARES_LL,
            "z": Z_LIDER,
            "selecao": "maior acerto no treino",
        },  # fmt: skip
        "fluxo": {
            "features": FEATURES_FLUXO,
            "imbalance": [JANELA_IMBALANCE_S, Z_IMBALANCE],
            "burst": [JANELA_BURST_S, RAZAO_BURST],
            "cvd": [JANELA_CVD_S, Z_CVD_MIN],
            "liq": [JANELA_LIQ_S, Z_LIQ, RAZAO_BURST],
        },  # fmt: skip
        "sessao": {
            "sinais": SINAIS_SESSAO,
            "lider_n_s": SESSAO_LIDER_N_S,
            "horizonte_min": SESSAO_HORIZONTE_MIN,
            "celulas": CELULAS,
            "asia_utc": ASIA_UTC,
            "londres_utc": LONDRES_UTC,
            "ny_abertura_min": NY_ABERTURA_MIN,
            "atr": [ATR_PERIODO, ATR_HISTORICO_MIN, ATR_MIN_HISTORICO],
            "tercis": TERCIS,
        },  # fmt: skip
        "robustez": {
            "quase_empate_usd": LIMIAR_QUASE_EMPATE_USD,
            "regra": "quase-empate conta como derrota; aprovação exige passar também",
        },  # fmt: skip
        "criterios": {
            "payout": PAYOUT,
            "n_minimo": N_MINIMO,
            "dias_minimos": DIAS_MINIMOS,
            "bootstrap": BOOTSTRAP,
            "semente": SEMENTE_BOOTSTRAP,
            "q_bh": Q_BH,
            "inferencia": "bootstrap por dia (cluster), IC percentil 95%",
            "familia": [f"{a}|{g}" for a, g in familia()],
        },  # fmt: skip
        "etapas": ETAPAS,
    }


HASH_PARAMETROS = "e520132640774d609dfff8858d54b1fc7f68390a2a723ef7207e3011b15fbea5"


def hash_atual() -> str:
    return hashlib.sha256(
        json.dumps(parametros_congelados(), sort_keys=True, default=list).encode()
    ).hexdigest()


_RAIZ_SINAIS = Path(__file__).resolve().parents[1]  # backend/src/sinais
ARQUIVOS_FONTE = (
    "dados/aggtrades.py",
    "vantagem/leadlag_fluxo.py",
    "vantagem/leadlag_exec.py",
)
DOC_PREREGISTRO = _RAIZ_SINAIS.parents[2] / "docs" / "pesquisa" / "preregistro-leadlag-fluxo.md"


def hash_fontes(raiz: Path = _RAIZ_SINAIS, arquivos: tuple[str, ...] = ARQUIVOS_FONTE) -> str:
    """SHA-256 do código (barras, harness e execução), com fim de linha normalizado para LF."""
    h = hashlib.sha256()
    for nome in sorted(arquivos):
        conteudo = (raiz / nome).read_bytes().replace(b"\r\n", b"\n")
        h.update(nome.encode() + b"\0" + conteudo + b"\0")
    return h.hexdigest()


def verificar_codigo_congelado(doc: Path = DOC_PREREGISTRO) -> None:
    """Recusa se o código atual não é o que o pré-registro fixou (``SHA256_FONTES``)."""
    try:
        texto = doc.read_text(encoding="utf-8")
    except OSError as erro:
        raise PermissionError(f"pré-registro ilegível ({doc}): {erro}") from erro
    m = re.search(r"SHA256_FONTES: `([0-9a-f]{64})`", texto)
    if m is None or m.group(1) != hash_fontes():
        raise PermissionError(
            "as fontes diferem das fixadas no pré-registro (SHA256_FONTES): mude o código só "
            "com uma emenda datada antes da confirmatória"
        )


def etapa_permitida(etapa: str, hoje: date) -> None:
    if etapa not in ETAPAS:
        raise ValueError(f"etapa desconhecida: {etapa}")
    if etapa == "confirmatoria":
        if hoje < DATA_MIN_CONFIRMATORIA:
            raise PermissionError(
                f"a etapa confirmatória só roda a partir de {DATA_MIN_CONFIRMATORIA} "
                "(os meses de 2027 ainda não existem ou não foram publicados)"
            )
        verificar_codigo_congelado()


def meses_da_etapa(etapa: str) -> list[tuple[int, int]]:
    ini, fim = ETAPAS[etapa]
    return [(p.year, p.month) for p in pd.period_range(ini, fim, freq="M")]


def inicio_mes_ms(ano: int, mes: int) -> int:
    return int(pd.Timestamp(year=ano, month=mes, day=1, tz="UTC").value // 1_000_000)


# ------------------------------------------------------------------ grade densa de 1 s
@dataclass
class Grade:
    """Série densa de 1 s de uma fonte. A barra ``k`` cobre ``[t0 + 1000k, t0 + 1000(k+1))``."""

    t0: int
    c: np.ndarray  # fechamento, preenchido para frente (NaN antes do 1º negócio)
    fluxo: np.ndarray  # volume agressor de compra − venda (0 sem negócio)
    vol: np.ndarray  # volume total (0 sem negócio)
    h_min: np.ndarray  # máxima por minuto
    l_min: np.ndarray  # mínima por minuto

    @property
    def n(self) -> int:
        return len(self.c)


def montar_grade(barras: pd.DataFrame, t0: int, t1: int, c_inicial: float = float("nan")) -> Grade:
    """Grade densa de ``[t0, t1)`` (múltiplos de 60 s) a partir das barras esparsas de 1 s."""
    n = (t1 - t0) // 1000
    if n % 60 or (t1 - t0) % 1000:
        raise ValueError("a grade deve cobrir minutos inteiros")
    k = ((barras.index.to_numpy(dtype="int64") - t0) // 1000).astype("int64")
    ok = (k >= 0) & (k < n)
    k = k[ok]
    c = np.full(n, np.nan)
    h = np.full(n, np.nan)
    low = np.full(n, np.nan)
    fluxo = np.zeros(n)
    vol = np.zeros(n)
    c[k] = barras["c"].to_numpy(dtype="float64")[ok]
    h[k] = barras["h"].to_numpy(dtype="float64")[ok]
    low[k] = barras["l"].to_numpy(dtype="float64")[ok]
    vb = barras["vb"].to_numpy(dtype="float64")[ok]
    vs = barras["vs"].to_numpy(dtype="float64")[ok]
    fluxo[k] = vb - vs
    vol[k] = vb + vs
    if n and np.isnan(c[0]):
        c[0] = c_inicial
    c = pd.Series(c).ffill().to_numpy()
    h = np.where(np.isnan(h), c, h)
    low = np.where(np.isnan(low), c, low)
    return Grade(t0, c, fluxo, vol, h.reshape(-1, 60).max(axis=1), low.reshape(-1, 60).min(axis=1))


def concatenar_grades(partes: list[Grade]) -> Grade:
    if not partes:
        raise ValueError("sem grades")
    for a, b in zip(partes, partes[1:], strict=False):
        if a.t0 + a.n * 1000 != b.t0:
            raise ValueError("grades não contíguas")
    return Grade(
        partes[0].t0,
        np.concatenate([p.c for p in partes]),
        np.concatenate([p.fluxo for p in partes]),
        np.concatenate([p.vol for p in partes]),
        np.concatenate([p.h_min for p in partes]),
        np.concatenate([p.l_min for p in partes]),
    )


def retorno_1s(g: Grade) -> np.ndarray:
    """Retorno logarítmico por barra (barra j vs j−1); 0 onde não definido."""
    with np.errstate(invalid="ignore", divide="ignore"):
        r = np.diff(np.log(g.c), prepend=np.nan)
    return np.where(np.isfinite(r), r, 0.0)


def decisoes(g: Grade) -> np.ndarray:
    """Minutos cheios de decisão com histórico suficiente e margem para o maior vencimento."""
    folga_s = ENTRADA_S + max(HORIZONTES_MIN) * 60 + 2
    primeiro = JANELA_VOL_S + max(N_CANDIDATOS_S) + 60
    k = np.arange(primeiro - primeiro % 60 + 60, g.n - folga_s, 60, dtype="int64")
    return g.t0 + k * 1000


def _acum(x: np.ndarray) -> np.ndarray:
    return np.concatenate([[0.0], np.cumsum(x)])


def z_janela(x: np.ndarray, kd: np.ndarray, n: int, w: int = JANELA_VOL_S) -> np.ndarray:
    """Soma dos últimos ``n`` incrementos (barras ``kd-n .. kd-1``) em unidades do desvio-padrão
    de 1 s dos ``w`` anteriores × √n. Só usa barras já terminadas em ``kd`` (causal)."""
    cs, cs2 = _acum(x), _acum(x * x)
    if int(kd.min()) < w or int(kd.min()) < n:
        raise ValueError("decisão sem histórico suficiente")
    soma_n = cs[kd] - cs[kd - n]
    media = (cs[kd] - cs[kd - w]) / w
    var = np.maximum((cs2[kd] - cs2[kd - w]) / w - media * media, 0.0)
    sigma = np.sqrt(var)
    with np.errstate(invalid="ignore", divide="ignore"):
        z = np.where(sigma > 0, soma_n / (sigma * math.sqrt(n)), np.nan)
    return z


def _sinal(z: np.ndarray, limiar: float) -> np.ndarray:
    d = np.where(np.abs(z) >= limiar, np.sign(z), 0.0)
    return np.nan_to_num(d).astype("int8")


def sinal_lider(
    r_lider: np.ndarray, r_alvo: np.ndarray, kd: np.ndarray, n: int, modo: str
) -> np.ndarray:
    if modo not in MODOS:
        raise ValueError(modo)
    x = r_lider if modo == "lider" else r_lider - r_alvo
    return _sinal(z_janela(x, kd, n), Z_LIDER)


def razao_volume(vol: np.ndarray, kd: np.ndarray, n: int, w: int = JANELA_VOL_S) -> np.ndarray:
    """Volume dos últimos ``n`` s ÷ volume médio de ``n`` s nos ``w`` s ANTERIORES a esses."""
    cs = _acum(vol)
    atual = cs[kd] - cs[kd - n]
    base = (cs[kd - n] - cs[kd - n - w]) / w * n
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(base > 0, atual / base, np.nan)


def sinal_fluxo(feature: str, r_fut: np.ndarray, g_fut: Grade, kd: np.ndarray) -> np.ndarray:
    """Sinais de fluxo dos futuros (direção apostada para o spot). Ver o pré-registro."""
    if feature == "imbalance":
        return _sinal(z_janela(g_fut.fluxo, kd, JANELA_IMBALANCE_S), Z_IMBALANCE)
    if feature == "burst":
        r = razao_volume(g_fut.vol, kd, JANELA_BURST_S)
        net = _acum(g_fut.fluxo)
        f = net[kd] - net[kd - JANELA_BURST_S]
        d = np.sign(f).astype("int8")
        return np.where(np.nan_to_num(r) >= RAZAO_BURST, d, 0).astype("int8")
    if feature == "cvd_div":
        zr = z_janela(r_fut, kd, JANELA_CVD_S)
        zf = z_janela(g_fut.fluxo, kd, JANELA_CVD_S)
        diverge = (np.sign(zr) * np.sign(zf) < 0) & (np.abs(zr) >= Z_CVD_MIN)
        diverge &= np.abs(zf) >= Z_CVD_MIN
        return np.where(diverge, np.sign(zf), 0).astype("int8")  # segue o fluxo, contra o preço
    if feature == "liq_proxy":
        zr = z_janela(r_fut, kd, JANELA_LIQ_S)
        rv = np.nan_to_num(razao_volume(g_fut.vol, kd, JANELA_LIQ_S))
        cascata = (np.abs(zr) >= Z_LIQ) & (rv >= RAZAO_BURST)
        return np.where(cascata, -np.sign(zr), 0).astype("int8")  # desfaz o excesso
    raise ValueError(feature)


# ------------------------------------------------------------------ resultados vetorizados
@dataclass
class Desfechos:
    """Para cada decisão: variação do alvo entre entrada e vencimento (NaN = indefinido)."""

    delta: np.ndarray  # preço_venc − preço_entrada
    dist: np.ndarray  # |delta|
    ent: np.ndarray  # instante da entrada (ms)
    venc: np.ndarray  # instante do vencimento (ms)


def desfechos(g: Grade, d: np.ndarray, h_min: int) -> Desfechos:
    kd = (d - g.t0) // 1000
    ke = kd + ENTRADA_S - 1  # última barra terminada em D + ENTRADA_S
    kx = ke + h_min * 60
    ok = kx < g.n
    delta = np.full(len(d), np.nan)
    delta[ok] = g.c[kx[ok]] - g.c[ke[ok]]
    return Desfechos(
        delta, np.abs(delta), d + ENTRADA_S * 1000, d + (ENTRADA_S + h_min * 60) * 1000
    )


def _nao_sobrepor(idx: np.ndarray, des: Desfechos) -> np.ndarray:
    """Uma operação por vencimento: guloso no tempo; só entra após o vencimento anterior."""
    aceitos: list[int] = []
    livre = -1
    for i in idx:
        if des.ent[i] >= livre:
            aceitos.append(int(i))
            livre = int(des.venc[i])
    return np.asarray(aceitos, dtype="int64")


def operacoes(
    d: np.ndarray,
    direcao: np.ndarray,
    des: Desfechos,
    ativo: str,
    mascara: np.ndarray | None = None,
) -> pd.DataFrame:
    """Operações de um sinal: resultado normal e pessimista (quase-empate = derrota)."""
    sel = (direcao != 0) & np.isfinite(des.delta)
    if mascara is not None:
        sel &= mascara
    idx = _nao_sobrepor(np.flatnonzero(sel), des)
    delta = des.delta[idx] * direcao[idx]
    res = np.where(delta > 0, "WIN", np.where(delta < 0, "LOSS", "EMPATE"))
    quase = des.dist[idx] <= LIMIAR_QUASE_EMPATE_USD[ativo]
    return pd.DataFrame(
        {
            "decisao": d[idx],
            "direcao": direcao[idx].astype("int64"),
            "resultado": res,
            "resultado_pess": np.where(quase, "LOSS", res),
            "dist": des.dist[idx],
            "quase_empate": quase,
        }
    )


# ------------------------------------------------------------------ walk-forward
@dataclass(frozen=True)
class Dobra:
    teste: tuple[int, int]  # [ini, fim) ms do mês de teste
    treino_ate: int  # treino: decisões < treino_ate (já com purga)
    teste_de: int  # teste: decisões >= teste_de (já com embargo)


def dobras(meses: list[tuple[int, int]]) -> list[Dobra]:
    """Dobras expansivas: treina em todos os meses anteriores, testa no seguinte.

    Purga: o treino termina ``PURGA_MS`` antes do teste (nenhum rótulo cruza a fronteira).
    Embargo: o teste só começa ``EMBARGO_MS`` depois do início do mês."""
    saida = []
    for i in range(MESES_TREINO_MIN, len(meses)):
        ini = inicio_mes_ms(*meses[i])
        a, b = meses[i]
        fim = inicio_mes_ms(a + (b // 12), b % 12 + 1)
        saida.append(Dobra((ini, fim), ini - PURGA_MS, ini + EMBARGO_MS))
    return saida


def escolher_n(
    d: np.ndarray,
    sinais_por_n: dict[int, np.ndarray],
    des: Desfechos,
    ate: int,
) -> int | None:
    """Janela N de maior acerto no TREINO (decisões < ``ate``); None se nenhuma tem operações
    suficientes. Empate de acerto: a menor janela."""
    melhor: tuple[float, int] | None = None
    treino = d < ate
    for n in sorted(sinais_por_n):
        dirn = sinais_por_n[n]
        sel = treino & (dirn != 0) & np.isfinite(des.delta) & (des.delta != 0)
        total = int(sel.sum())
        if total < MIN_OPS_SELECAO:
            continue
        acerto = float((np.sign(des.delta[sel]) == dirn[sel]).mean())
        if melhor is None or acerto > melhor[0]:
            melhor = (acerto, n)
    return None if melhor is None else melhor[1]


def operacoes_walk_forward(
    d: np.ndarray,
    sinais_por_n: dict[int, np.ndarray],
    des: Desfechos,
    ativo: str,
    folds: list[Dobra],
) -> tuple[pd.DataFrame, list[int | None]]:
    """Operações só dos meses de teste, com N escolhido apenas no treino de cada dobra."""
    partes, escolhidos = [], []
    for f in folds:
        n = escolher_n(d, sinais_por_n, des, f.treino_ate)
        escolhidos.append(n)
        if n is None:
            continue
        m = (d >= f.teste_de) & (d < f.teste[1])
        partes.append(operacoes(d, sinais_por_n[n], des, ativo, m))
    ops = (
        pd.concat(partes, ignore_index=True)
        if partes
        else operacoes(d, np.zeros(len(d), dtype="int8"), des, ativo)
    )
    return ops, escolhidos


# ------------------------------------------------------------------ sessão e regime (causais)
def sessao_de(d: np.ndarray) -> np.ndarray:
    """Sessão de cada decisão. Prioridade: fim de semana (UTC) > abertura de NY > Ásia > Londres.
    Fora disso, ``outra`` (não testada). Os horários de NY seguem o horário de verão."""
    ts = pd.to_datetime(d, unit="ms", utc=True)
    dia_semana = np.asarray(ts.dayofweek)
    hora = np.asarray(ts.hour)
    ny = ts.tz_convert("America/New_York")
    min_ny = np.asarray(ny.hour) * 60 + np.asarray(ny.minute)
    saida = np.full(len(d), "outra", dtype=object)
    saida[(hora >= LONDRES_UTC[0]) & (hora < LONDRES_UTC[1])] = "londres"
    saida[(hora >= ASIA_UTC[0]) & (hora < ASIA_UTC[1])] = "asia"
    saida[(min_ny >= NY_ABERTURA_MIN[0]) & (min_ny < NY_ABERTURA_MIN[1]) & (dia_semana < 5)] = (
        "ny_abertura"
    )
    saida[dia_semana >= 5] = "fim_de_semana"
    return saida


def regime_vol(g: Grade, d: np.ndarray) -> np.ndarray:
    """Regime de volatilidade de cada decisão: percentil do ATR14 relativo (1 m) entre os 7 dias
    anteriores, só com candles de 1 m FECHADOS até ``D``. ``nd`` sem histórico."""
    c_min = g.c[59::60]  # fechamento do último segundo de cada minuto
    h, lo = g.h_min, g.l_min
    prev = np.concatenate([[np.nan], c_min[:-1]])
    tr = np.nanmax(np.vstack([h - lo, np.abs(h - prev), np.abs(lo - prev)]), axis=0)
    atr = pd.Series(tr / c_min).rolling(ATR_PERIODO).mean()
    pct = atr.rolling(ATR_HISTORICO_MIN, min_periods=ATR_MIN_HISTORICO).rank(pct=True).to_numpy()
    km = (d - g.t0) // MIN_MS - 1  # último minuto fechado em D
    p = pct[km]
    out = np.full(len(d), "nd", dtype=object)
    ok = np.isfinite(p)
    out[ok & (p < TERCIS[0])] = "vol_baixa"
    out[ok & (p >= TERCIS[0]) & (p < TERCIS[1])] = "vol_media"
    out[ok & (p >= TERCIS[1])] = "vol_alta"
    return out


# ------------------------------------------------------------------ avaliação
COLUNAS_OPS = ["decisao", "direcao", "resultado", "resultado_pess", "dist", "quase_empate",
               "ativo", "grupo"]  # fmt: skip


def _p_pess(ops: pd.DataFrame) -> pd.DataFrame:
    return ops.assign(resultado=ops["resultado_pess"])


def avaliar_familia(ops: pd.DataFrame, dias_teste: int) -> pd.DataFrame:
    """Avalia a família inteira (tamanho fixo; teste sem operações conta com p = 1), nas regras
    normal e pessimista. Aprovado = n ≥ 300, dias ≥ 30, IC inferior (bootstrap por dia) >
    equilíbrio e BH (q = 0,05, sobre toda a família) **nas duas regras**.

    ``ops`` traz ``ativo``, ``grupo``, ``decisao``, ``resultado``, ``resultado_pess``,
    ``quase_empate``. ``dias_teste`` = dias do período de teste (para operações/dia)."""
    linhas: list[dict[str, object]] = []
    if len(ops) == 0:
        ops = pd.DataFrame({c: [] for c in COLUNAS_OPS})
    for k, (ativo, grupo) in enumerate(familia()):
        sub = ops[(ops["ativo"] == ativo) & (ops["grupo"] == grupo)]
        c = _nivel_cluster(sub, np.random.default_rng([SEMENTE_BOOTSTRAP, k]))
        cp = _nivel_cluster(_p_pess(sub), np.random.default_rng([SEMENTE_BOOTSTRAP, k]))
        n, w = int(c["n"]), int(c["wins"])
        inf, sup = wilson(w, n)
        quase = float(sub["quase_empate"].mean()) if len(sub) else math.nan
        linhas.append(
            {
                "ativo": ativo, "grupo": grupo, "hipotese": grupo.split("|")[0], "n": n,
                "wins": w, "taxa": c["taxa"], "wilson_inf": inf, "wilson_sup": sup,
                "ic_inf": c["ic_inf"], "ic_sup": c["ic_sup"], "dias": int(c["dias"]),
                "pvalor": c["pvalor"],
                "ops_dia": n / dias_teste if dias_teste else math.nan,
                "quase_empate": quase, "taxa_pess": cp["taxa"], "ic_inf_pess": cp["ic_inf"],
                "ic_sup_pess": cp["ic_sup"], "pvalor_pess": cp["pvalor"],
                "criterio_ok": bool(n >= N_MINIMO and c["dias"] >= DIAS_MINIMOS
                                    and c["ic_inf"] > P_EQ),
                "criterio_ok_pess": bool(cp["n"] >= N_MINIMO and cp["dias"] >= DIAS_MINIMOS
                                         and cp["ic_inf"] > P_EQ),
            }
        )  # fmt: skip
    r = pd.DataFrame(linhas)
    r["bh"] = benjamini_hochberg(r["pvalor"].tolist(), Q_BH)
    r["bh_pess"] = benjamini_hochberg(r["pvalor_pess"].tolist(), Q_BH)
    r["aprovado"] = r["criterio_ok"] & r["bh"] & r["criterio_ok_pess"] & r["bh_pess"]
    return r


def _pct(x: float) -> str:
    return "—" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{100 * x:.2f}%"


def relatorio_md(av: pd.DataFrame, etapa: str, extra: list[str] | None = None) -> str:
    """Relatório honesto: todos os testes, frequência de operações, robustez pessimista."""
    aprov = av[av["aprovado"]]
    vazia = int(av["n"].sum()) == 0
    linhas = [
        f"# Lead-lag / fluxo / sessões — etapa {etapa}",
        "",
        f"**{LIVRO_AVISO}.** Payout {PAYOUT} (equilíbrio {_pct(P_EQ)}), n ≥ {N_MINIMO}, dias ≥ "
        f"{DIAS_MINIMOS}, IC inferior (bootstrap por dia) > equilíbrio, BH q = {Q_BH} sobre "
        f"{len(av)} testes, **nas regras normal e pessimista** (quase-empate = derrota; limites "
        f"US$ {LIMIAR_QUASE_EMPATE_USD['BTCUSDT']:g} BTC e US$ "
        f"{LIMIAR_QUASE_EMPATE_USD['ETHUSDT']:g} ETH). Hash dos parâmetros: `{hash_atual()}`.",
        "",
    ]
    if etapa == "exploratoria":
        linhas += [
            "Etapa exploratória: leitura descritiva; **nenhuma aprovação aqui vale como "
            "evidência** (só a confirmatória decide).",
            "",
        ]
    linhas += [
        "| Ativo | Teste | n | Op/dia | Dias | Taxa | IC 95% (por dia) | Quase-empate "
        "| Taxa pess. | IC pess. | p | BH | Aprovado |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for _, x in av.iterrows():
        ic = "—" if math.isnan(x["ic_inf"]) else f"{_pct(x['ic_inf'])}–{_pct(x['ic_sup'])}"
        icp = (
            "—"
            if math.isnan(x["ic_inf_pess"])
            else f"{_pct(x['ic_inf_pess'])}–{_pct(x['ic_sup_pess'])}"
        )
        linhas.append(
            f"| {x['ativo']} | {x['grupo']} | {x['n']} | {x['ops_dia']:.1f} | {x['dias']} "
            f"| {_pct(x['taxa'])} | {ic} | {_pct(x['quase_empate'])} | {_pct(x['taxa_pess'])} "
            f"| {icp} | {x['pvalor']:.3g} | {'sim' if x['bh'] and x['bh_pess'] else 'não'} "
            f"| {'sim' if x['aprovado'] else 'não'} |"
        )
    linhas.append("")
    if vazia:
        linhas.append(
            "**Rodada inválida: nenhuma operação liquidada em nenhum teste.** Falha de dados ou "
            'de execução, **não** é resultado de "sem vantagem".'
        )
    elif aprov.empty:
        linhas.append(
            "**Resultado: nenhuma hipótese aprovada (sem vantagem demonstrada).** Os números "
            "acima são o que saiu, sem ajuste de parâmetros."
        )
    else:
        linhas.append(
            "Aprovados nesta etapa (nas duas regras): "
            + ", ".join(f"{x['ativo']} {x['grupo']}" for _, x in aprov.iterrows())
            + ". Isto **não** liga nenhum sinal: sem a etapa confirmatória não há validação."
        )
    return "\n".join([*linhas, *(extra or [])]) + "\n"


def correlacao_cruzada(r_lider: np.ndarray, r_alvo: np.ndarray, lags: range) -> dict[int, float]:
    """Correlação entre r_lider[t] e r_alvo[t + lag] (lag > 0: o alvo reage depois). Descritiva:
    mede a estrutura de defasagem na janela de treino; não escolhe parâmetro."""
    saida: dict[int, float] = {}
    for lag in lags:
        a, b = (r_lider[: len(r_lider) - lag], r_alvo[lag:]) if lag >= 0 else (
            r_lider[-lag:], r_alvo[: len(r_alvo) + lag]
        )  # fmt: skip
        saida[lag] = float(np.corrcoef(a, b)[0, 1]) if len(a) > 2 else math.nan
    return saida


# ------------------------------------------------------------------ o estudo completo
def mascara_teste(d: np.ndarray, folds: list[Dobra]) -> np.ndarray:
    m = np.zeros(len(d), dtype=bool)
    for f in folds:
        m |= (d >= f.teste_de) & (d < f.teste[1])
    return m


def _rotular(ops: pd.DataFrame, ativo: str, grupo: str) -> pd.DataFrame:
    return ops.assign(ativo=ativo, grupo=grupo)


def executar_estudo(
    grades: dict[str, Grade], meses: list[tuple[int, int]]
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Roda H-LL, H-FLUXO e H-SESSAO nos meses de teste do walk-forward.

    Devolve as operações (``ativo``, ``grupo``, resultado normal e pessimista) e informações
    descritivas: janelas N escolhidas por dobra, correlação cruzada na janela de treino e dias
    de teste."""
    if set(grades) != set(FONTES):
        raise ValueError("faltam fontes")
    t0 = grades[FONTES[0]].t0
    if any(g.t0 != t0 or g.n != grades[FONTES[0]].n for g in grades.values()):
        raise ValueError("grades de spot e futuros não alinhadas no tempo de evento")
    d = decisoes(grades[FONTES[0]])
    kd = (d - t0) // 1000
    folds = dobras(meses)
    teste = mascara_teste(d, folds)
    r = {f: retorno_1s(grades[f]) for f in FONTES}
    des = {
        (a, h): desfechos(grades[SPOT_DO_ATIVO[a]], d, h)
        for a in ATIVOS
        for h in sorted({*HORIZONTES_MIN, SESSAO_HORIZONTE_MIN})
    }
    partes: list[pd.DataFrame] = []
    escolhas: dict[str, list[int | None]] = {}
    for lider, alvo in PARES_LL:
        ativo = SIMBOLO_DA_FONTE[alvo]
        for modo in MODOS:
            por_n = {n: sinal_lider(r[lider], r[alvo], kd, n, modo) for n in N_CANDIDATOS_S}
            for h in HORIZONTES_MIN:
                ops, esc = operacoes_walk_forward(d, por_n, des[(ativo, h)], ativo, folds)
                gid = _id_ll(lider, alvo, modo, h)
                escolhas[gid] = esc
                partes.append(_rotular(ops, ativo, gid))
    sinais_fluxo: dict[tuple[str, str], np.ndarray] = {}
    for a in ATIVOS:
        fut = FUT_DO_ATIVO[a]
        for feat in FEATURES_FLUXO:
            sinais_fluxo[(a, feat)] = sinal_fluxo(feat, r[fut], grades[fut], kd)
            for h in HORIZONTES_MIN:
                ops = operacoes(d, sinais_fluxo[(a, feat)], des[(a, h)], a, teste)
                partes.append(_rotular(ops, a, _id_fluxo(feat, h)))
    for a in ATIVOS:
        spot = SPOT_DO_ATIVO[a]
        base = {
            "lider60": sinal_lider(r["BTCfut"], r[spot], kd, SESSAO_LIDER_N_S, "lider"),
            "imbalance300": sinais_fluxo[(a, "imbalance")],
        }
        sess, reg = sessao_de(d), regime_vol(grades[spot], d)
        for nome, dire in base.items():
            for cel in CELULAS:
                m = (sess == cel) if cel in CELULAS_SESSAO else (reg == cel)
                ops = operacoes(d, dire, des[(a, SESSAO_HORIZONTE_MIN)], a, m & teste)
                partes.append(_rotular(ops, a, _id_sessao(nome, cel)))
    ops_total = pd.concat(partes, ignore_index=True)
    treino = d < inicio_mes_ms(*meses[MESES_TREINO_MIN]) - PURGA_MS
    kt = (d[treino] - t0) // 1000
    lag = correlacao_cruzada(
        r["BTCfut"][: int(kt.max())], r["ETHspot"][: int(kt.max())], range(-5, 11)
    )
    dias_teste = int(len(np.unique(d[teste] // DIA_MS)))
    return ops_total, {"escolhas": escolhas, "lag_btcfut_ethspot": lag, "dias_teste": dias_teste}
