"""Harness do pré-registro de seletividade extrema (H-SEL) e meta-rotulagem (H-META).

Congelado em ``docs/pesquisa/preregistro-selecao-meta.md`` **antes de qualquer resultado**.

- **H-SEL:** pontuação de confluência feita só de features causais já existentes (alinhamento
  5m/15m/1h e 4h/1D, estrutura, momento, volume e fluxo, regime e contexto de pullback/rompimento).
  Opera só quando ``|pontuação|`` está no topo q% (q em 2, 5, 10) da janela de treino, por ativo,
  para expirações de 5m e 15m.
- **H-META:** sinal primário (situações S1–S8 ou a direção da pontuação, como proxy da Leitura) e
  um classificador secundário (logística L2, calibrada por Platt) treinado só no walk-forward, com
  purga e embargo, que decide se a chamada primária deve ser operada.

Honestidade: nada aqui escolhe parâmetro por resultado. ``HASH_PARAMETROS`` fixa os parâmetros e
``hash_fontes`` fixa o código; testes falham se o documento do pré-registro não trouxer os mesmos
valores. A etapa confirmatória é recusada antes de ``DATA_MIN_CONFIRMATORIA`` e se o código mudou.
Nenhum resultado daqui vira sinal ou probabilidade no produto.

Robustez (cliente: o preço da corretora acompanha a Binance com desvio de US$ 1 a 5 em momentos
muito voláteis): para cada operação grava-se ``|fechamento − entrada|``; operações com diferença
até ``LIMIAR_QUASE_EMPATE`` (BTC US$ 5,00; ETH US$ 0,50) são "quase-empates", que um desvio da
corretora poderia inverter. A regra pessimista conta todos os quase-empates como derrota, e uma
configuração só é aprovada se passar também por ela.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from sinais.analise.indicadores import atr as calcular_atr
from sinais.backtest.metricas import benjamini_hochberg, wilson
from sinais.backtest.precos import SeriePrecos
from sinais.backtest.walk_forward import Dobra, _somar_meses, dobras
from sinais.core.dominio import Expiracao, TempoGrafico
from sinais.corretoras.regras import EXNOVA
from sinais.features.snapshot import agregar_quadro, features_de
from sinais.situacoes.motor import detectar_todas
from sinais.situacoes.parametros import EXECUCAO
from sinais.situacoes.simulacao import LIQUIDADAS, aplicar_sobreposicao, simular_eventos
from sinais.vantagem import pullback_mtf as pm

_M = 60_000
DIA_MS = 86_400_000
EMBARGO_MS = 60 * _M
# Mesmo valor de corretoras.regras.PAYOUT_PADRAO, mas pré-registrado e independente.
PAYOUT = 0.86
P_EQ = 1.0 / (1.0 + PAYOUT)  # 53,76%
N_MINIMO = 300
DIAS_MINIMOS = 30
BOOTSTRAP = 10_000
BLOCO_DIAS = 3  # bootstrap por blocos circulares de dias (o dia é o cluster mínimo)
SEMENTE_BOOTSTRAP = 20261210
Q_BH = 0.05
ATIVOS = ("BTCUSDT", "ETHUSDT")
TEMPOS = ("5m", "15m")
_TG = {"5m": TempoGrafico.M5, "15m": TempoGrafico.M15}
EXPIRACAO = {"5m": Expiracao.M5, "15m": Expiracao.M15}
QUANTIS = (2, 5, 10)
LIVRO_AVISO = "pesquisa pré-registrada — não validado — não é sinal"
SEMANAL_MIN_DESCRITIVO = 5  # operações por semana abaixo disso: inviável (só descrição)

# Robustez a desvio da corretora: |fechamento − entrada| ≤ limiar (em dólares da Binance).
# BTC: US$ 5 (informado pelo cliente). ETH: US$ 0,50 (informado pelo cliente; a escala pura pela
# razão de preços ETH/BTC daria ~US$ 0,15, então 0,50 é a escolha mais conservadora).
LIMIAR_QUASE_EMPATE: dict[str, float] = {"BTCUSDT": 5.0, "ETHUSDT": 0.5}

# Pesos da pontuação (fixos, não ajustados): T alinhamento, E estrutura, M momento, F fluxo,
# P contexto de pullback/rompimento. O regime multiplica o total (fator ``g``, de 0,5 a 1).
PESOS: dict[str, float] = {"T": 0.30, "E": 0.20, "M": 0.20, "F": 0.15, "P": 0.15}
ADX_REFERENCIA = 40.0
ESCALA_PRESSAO = 5.0
CANDLES_VALIDADE_P = 3
LIMIAR_LEITURA = 0.15  # |pontuação| mínimo do sinal primário "leitura" (= LIMIAR_NEUTRO da Leitura)
COLUNAS_PONTUACAO = ("T", "E", "M", "F", "P", "g", "S", "rsi", "atr_rel", "adx", "vol_rel")

# Walk-forward: meses de treino, de calibração e de teste (um mês de teste por dobra).
TREINO_MESES, CALIB_MESES = 6, 1
MODELO: dict[str, object] = {
    "tipo": "logistica_L2",
    "C": 0.05,
    "max_iter": 1000,
    "imputador": "mediana",
    "padronizacao": "z",
    "calibracao": "platt_na_calibracao",
    "min_calibracao_platt": 200,
    "min_treino": 200,
}
GRADE_LIMIAR = (0.53, 0.55, 0.57, 0.60)
MIN_OPERACOES_CALIBRACAO = 30
FONTES_META = ("sit", "leit")  # situações S1–S8; proxy da Leitura (direção da pontuação)
VARIAVEIS_META = (
    "dT", "dE", "dM", "dF", "dP", "g", "absS", "dS", "drsi", "atr_rel", "adx", "vol_rel",
    "idade_min", "confl", "dist_sr", "queda_p", *(f"is_S{i}" for i in range(1, 9)),
)  # fmt: skip

# Etapas = meses de TESTE (inclusive). O treino de cada dobra usa os 7 meses anteriores.
# Sem sobreposição de meses de teste entre etapas.
ETAPAS: dict[str, tuple[str, str]] = {
    "exploratoria": ("2025-06", "2026-04"),
    "validacao": ("2026-05", "2026-10"),
    "confirmatoria": ("2027-01", "2027-06"),
}
# Depois da publicação de 2027-06 na Binance (a Binance publica o mês no início do seguinte).
DATA_MIN_CONFIRMATORIA = date(2027, 7, 15)

FONTES_SEL = tuple(f"SEL|q{q}|{t}" for t in TEMPOS for q in QUANTIS)
CONFIGS_META = tuple(f"META|{f}|{t}" for f in FONTES_META for t in TEMPOS)
COLUNAS_SAIDA = [
    "ativo", "hip", "config", "exp", "mes", "decisao", "direcao", "resultado",
    "preco_entrada", "preco_vencimento", "vencimento_t",
]  # fmt: skip


def familia() -> list[tuple[str, str]]:
    """Todos os testes da família de BH, em ordem fixa: (ativo, configuração)."""
    ordem = (
        *(f"SEL|q{q}|{t}" for t in TEMPOS for q in QUANTIS),
        *(f"META|{f}|{t}" for f in FONTES_META for t in TEMPOS),
    )
    return [(a, c) for a in ATIVOS for c in ordem]


def parametros_congelados() -> dict[str, object]:
    return {
        "pesos": PESOS,
        "pontuacao": {
            "adx_referencia": ADX_REFERENCIA,
            "escala_pressao": ESCALA_PRESSAO,
            "candles_validade_p": CANDLES_VALIDADE_P,
            "contextos": ["5m", "15m", "1h", "4h/1D"],
            "regime": "g = 0,5 + 0,5 * clip(ADX15 / 40, 0, 1)",
        },
        "sel": {"quantis": list(QUANTIS), "tempos": list(TEMPOS), "janela": "treino+calibracao"},
        "meta": {
            "fontes": list(FONTES_META),
            "limiar_leitura": LIMIAR_LEITURA,
            "modelo": MODELO,
            "grade_limiar": list(GRADE_LIMIAR),
            "min_operacoes_calibracao": MIN_OPERACOES_CALIBRACAO,
            "variaveis": list(VARIAVEIS_META),
        },
        "walk_forward": {
            "treino_meses": TREINO_MESES,
            "calibracao_meses": CALIB_MESES,
            "teste_meses": 1,
            "embargo_ms": EMBARGO_MS,
        },
        "pullback_mtf": {"hash_parametros": pm.HASH_PARAMETROS},
        "execucao": asdict(EXECUCAO),
        "robustez": {"limiar_quase_empate": LIMIAR_QUASE_EMPATE, "regra": "quase-empate = derrota"},
        "criterios": {
            "payout": PAYOUT,
            "n_minimo": N_MINIMO,
            "dias_minimos": DIAS_MINIMOS,
            "bootstrap": BOOTSTRAP,
            "bloco_dias": BLOCO_DIAS,
            "semente_bootstrap": SEMENTE_BOOTSTRAP,
            "inferencia": "bootstrap por blocos circulares de dias, IC percentil 95%, p unilateral",
            "q_bh": Q_BH,
            "aprovacao": "normal E pessimista, cada uma com BH sobre a familia",
            "familia": [f"{a}|{c}" for a, c in familia()],
        },
        "etapas": ETAPAS,
        "data_min_confirmatoria": DATA_MIN_CONFIRMATORIA.isoformat(),
    }


HASH_PARAMETROS = "f8cd27f712110384de17a9d1ed67842531d04c0641a5884004d51046c868dbc7"


def hash_atual() -> str:
    return hashlib.sha256(json.dumps(parametros_congelados(), sort_keys=True).encode()).hexdigest()


_RAIZ_SINAIS = Path(__file__).resolve().parents[1]  # backend/src/sinais
ARQUIVOS_FONTE = (
    "vantagem/selecao_meta.py",
    "vantagem/selecao_exec.py",
    "vantagem/pullback_mtf.py",
    "analise/pullback.py",
    "analise/consolidacao.py",
    "analise/mtf.py",
    "features/snapshot.py",
    "situacoes/motor.py",
    "situacoes/detectores.py",
    "situacoes/eventos.py",
    "situacoes/base.py",
    "situacoes/parametros.py",
    "situacoes/simulacao.py",
    "backtest/walk_forward.py",
)
DOC_PREREGISTRO = _RAIZ_SINAIS.parents[2] / "docs" / "pesquisa" / "preregistro-selecao-meta.md"


def hash_fontes(raiz: Path = _RAIZ_SINAIS, arquivos: tuple[str, ...] = ARQUIVOS_FONTE) -> str:
    """SHA-256 do código (harness, detectores e execução), com fim de linha normalizado para LF.

    ``vantagem/selecao_meta.py`` é lido sem a linha de ``HASH_PARAMETROS`` (o hash dos parâmetros
    não pode entrar no hash do arquivo que o contém)."""
    h = hashlib.sha256()
    for nome in sorted(arquivos):
        h.update(nome.encode() + b"\0")
        dado = (raiz / nome).read_bytes().replace(b"\r\n", b"\n")
        if nome == "vantagem/selecao_meta.py":
            dado = re.sub(rb'HASH_PARAMETROS = "[0-9a-f]{64}"', b'HASH_PARAMETROS = ""', dado)
        h.update(dado + b"\0")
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
            "as fontes do harness/detectores diferem das fixadas no pré-registro "
            "(SHA256_FONTES): mude o código só com uma emenda datada antes da confirmatória"
        )


def etapa_permitida(etapa: str, hoje: date) -> None:
    if etapa not in ETAPAS:
        raise ValueError(f"etapa desconhecida: {etapa}")
    if etapa == "confirmatoria":
        if hoje < DATA_MIN_CONFIRMATORIA:
            raise PermissionError(
                f"a etapa confirmatória só roda a partir de {DATA_MIN_CONFIRMATORIA} "
                "(os meses de 2027-01 a 2027-06 ainda não existem ou não foram publicados)"
            )
        verificar_codigo_congelado()


def _ms(mes: str) -> int:
    return int(pd.Timestamp(f"{mes}-01", tz="UTC").value // 1_000_000)


def periodo_teste_ms(etapa: str) -> tuple[int, int]:
    """[início, fim) em ms UTC dos meses de teste da etapa."""
    ini, fim = ETAPAS[etapa]
    return _ms(ini), _somar_meses(_ms(fim), 1)


def dobras_para(
    inicio: int, fim: int, treino_meses: int = TREINO_MESES, calib_meses: int = CALIB_MESES
) -> list[Dobra]:
    return dobras(inicio, fim, treino_meses, calib_meses, 1, holdout_meses=0)


def dobras_etapa(
    etapa: str, treino_meses: int = TREINO_MESES, calib_meses: int = CALIB_MESES
) -> list[Dobra]:
    """Uma dobra por mês de teste da etapa; o treino começa 7 meses antes do primeiro teste."""
    a, b = periodo_teste_ms(etapa)
    return dobras_para(_somar_meses(a, -(treino_meses + calib_meses)), b, treino_meses, calib_meses)


def mascaras_treino_calibracao(meta: pd.DataFrame, d: Dobra) -> tuple[np.ndarray, np.ndarray]:
    """Treino e calibração com **purga e embargo**: só entram amostras cujo rótulo (o vencimento)
    termina até ``EMBARGO_MS`` antes do período seguinte (calibração, teste)."""
    dec = meta["decisao"].to_numpy(dtype="int64")
    venc = meta["vencimento_t"].to_numpy(dtype="int64")
    tr = (dec >= d.treino[0]) & (dec < d.calibracao[0]) & (venc <= d.calibracao[0] - EMBARGO_MS)
    ca = (dec >= d.calibracao[0]) & (dec < d.calibracao[1]) & (venc <= d.teste[0] - EMBARGO_MS)
    return tr, ca


# ------------------------------------------------------------------ pontuação (causal)
@dataclass
class Contextos:
    """Tudo o que depende só do passado, calculado uma vez por ativo."""

    quadros: dict[TempoGrafico, pd.DataFrame]
    fech: dict[TempoGrafico, np.ndarray]
    eventos: pd.DataFrame
    t_vies: np.ndarray
    vies: np.ndarray
    situacoes: pd.DataFrame


def _sem_situacoes() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "decisao": pd.Series(dtype="int64"),
            "direcao": pd.Series(dtype="int64"),
            "situacao": pd.Series(dtype="object"),
            "confluencias": pd.Series(dtype="int64"),
            "dist_sr_atr": pd.Series(dtype="float64"),
            "queda_pressao": pd.Series(dtype="float64"),
        }
    )


def candidatos_situacoes(df_1m: pd.DataFrame) -> pd.DataFrame:
    """Chamadas primárias das situações S1–S8 (detectores da Fase 6c, código intacto): uma por
    decisão e direção; eventos em conflito (direções opostas no mesmo minuto) são descartados."""
    colunas = ["decisao", "direcao", "situacao", "confluencias", "dist_sr_atr", "queda_pressao"]
    ev = detectar_todas(df_1m)
    if ev.empty:
        return _sem_situacoes()
    ev = ev[~ev["conflito"]]
    ev = ev.sort_values(["decisao", "direcao", "confluencias", "variacao"], kind="stable")
    ev = ev.drop_duplicates(["decisao", "direcao"], keep="last")
    return ev[colunas].sort_values("decisao", kind="stable").reset_index(drop=True)


def calcular_contextos(df_1m: pd.DataFrame, com_situacoes: bool = True) -> Contextos:
    quadros: dict[TempoGrafico, pd.DataFrame] = {}
    fech: dict[TempoGrafico, np.ndarray] = {}
    for tg in (TempoGrafico.M5, TempoGrafico.M15, TempoGrafico.H1):
        q = agregar_quadro(df_1m, tg)
        quadros[tg] = features_de(q)
        fech[tg] = q.index.to_numpy(dtype="int64") + tg.duracao_ms
    ev = pm.todos_eventos(df_1m)
    ev = ev[ev["hipotese"].isin(["H1", "H3"])].sort_values("decisao", kind="stable")
    t_vies, vies = pm.serie_vies_maior(df_1m)
    sit = candidatos_situacoes(df_1m) if com_situacoes else _sem_situacoes()
    return Contextos(quadros, fech, ev.reset_index(drop=True), t_vies, vies, sit)


def _coluna(ctx: Contextos, tg: TempoGrafico, col: str, decisao: np.ndarray) -> np.ndarray:
    """Valor da feature do último candle de ``tg`` já fechado na decisão (NaN se velho demais)."""
    f, fech = ctx.quadros[tg], ctx.fech[tg]
    if not len(fech):
        return np.full(len(decisao), np.nan)
    j = np.searchsorted(fech, decisao, side="right") - 1
    jj = np.clip(j, 0, None)
    valido = (j >= 0) & ((decisao - fech[jj]) < tg.duracao_ms)
    v = f[col].to_numpy(dtype="float64")[jj]
    return np.where(valido, v, np.nan)


def _limpo(x: np.ndarray) -> np.ndarray:
    return np.asarray(np.nan_to_num(x, nan=0.0))


def pontuacao(df_1m: pd.DataFrame, tf: str, ctx: Contextos | None = None) -> pd.DataFrame:
    """Pontuação de confluência (de −1 a +1; + = comprador) em cada fechamento de candle de ``tf``.

    S = (0,30·T + 0,20·E + 0,20·M + 0,15·F + 0,15·P) · g, com cada componente em [−1, 1]:
    T alinhamento (tanh da distância às EMAs 20/50 em ATR no 5m, 15m e 1h, e o viés 4h/1D),
    E estrutura (tendência de pivôs no 5m, 15m e 1h), M momento (histograma do MACD e RSI no 5m e
    15m), F fluxo (pressão agressora acumulada e distância ao VWAP), P contexto (direção do último
    pullback de continuação ou rompimento de consolidação em até 3 candles do ``tf``), e g o regime
    (0,5 + 0,5·ADX15/40, truncado). NaN até haver dados de todos os contextos."""
    ctx = ctx or calcular_contextos(df_1m)
    tg = _TG[tf]
    decisao = ctx.fech[tg]
    m5, m15, h1 = TempoGrafico.M5, TempoGrafico.M15, TempoGrafico.H1

    def c(g: TempoGrafico, col: str) -> np.ndarray:
        return _coluna(ctx, g, col, decisao)

    vies_txt = pm._vies_em(ctx.t_vies, ctx.vies, decisao)
    vies = np.where(vies_txt == "alta", 1.0, np.where(vies_txt == "baixa", -1.0, 0.0))
    t_ = np.mean(
        [_limpo(np.tanh(c(g, f"ind_ema{n}_dist"))) for g in (m5, m15, h1) for n in (20, 50)]
        + [vies],
        axis=0,
    )
    e_ = np.mean([_limpo(c(g, "est_tendencia")) for g in (m5, m15, h1)], axis=0)
    m_ = np.mean(
        [_limpo(np.tanh(c(g, "ind_macd_hist"))) for g in (m5, m15)]
        + [_limpo(np.clip((c(g, "ind_rsi") - 50.0) / 25.0, -1, 1)) for g in (m5, m15)],
        axis=0,
    )
    f_ = np.mean(
        [_limpo(np.tanh(ESCALA_PRESSAO * c(g, "vol_pressao"))) for g in (m5, m15)]
        + [_limpo(np.tanh(c(m15, "vol_vwap_dist")))],
        axis=0,
    )
    p_ = np.zeros(len(decisao))
    ev = ctx.eventos[ctx.eventos["tf"] == tf]
    if len(ev):
        ed = ev["decisao"].to_numpy(dtype="int64")
        i = np.searchsorted(ed, decisao, side="right") - 1
        ok = (i >= 0) & ((decisao - ed[np.clip(i, 0, None)]) < CANDLES_VALIDADE_P * tg.duracao_ms)
        p_ = np.where(ok, ev["direcao"].to_numpy(dtype="float64")[np.clip(i, 0, None)], 0.0)
    adx = c(m15, "ind_adx")
    g_ = 0.5 + 0.5 * np.clip(adx / ADX_REFERENCIA, 0.0, 1.0)
    bruto = (
        PESOS["T"] * t_ + PESOS["E"] * e_ + PESOS["M"] * m_ + PESOS["F"] * f_ + PESOS["P"] * p_
    )
    valido = np.isfinite(c(h1, "ind_ema50_dist")) & np.isfinite(adx) & np.isfinite(
        c(m5, "ind_ema50_dist")
    )
    s = np.where(valido, bruto * g_, np.nan)
    saida = pd.DataFrame(
        {
            "T": t_, "E": e_, "M": m_, "F": f_, "P": p_, "g": np.where(valido, g_, np.nan),
            "S": s, "rsi": c(m15, "ind_rsi"), "atr_rel": c(m15, "ind_atr_rel"), "adx": adx,
            "vol_rel": c(m15, "vol_relativo"),
        },
        index=pd.Index(decisao, name="decisao"),
    )  # fmt: skip
    saida.loc[~valido, ["T", "E", "M", "F", "P"]] = np.nan
    return saida[list(COLUNAS_PONTUACAO)]


def candidatos_sel(p: pd.DataFrame) -> pd.DataFrame:
    """Chamada de H-SEL: direção do sinal da pontuação; escore = |pontuação|."""
    s = p["S"].to_numpy(dtype="float64")
    ok = np.isfinite(s) & (s != 0)
    return pd.DataFrame(
        {
            "decisao": p.index.to_numpy(dtype="int64")[ok],
            "direcao": np.sign(s[ok]).astype("int64"),
            "escore": np.abs(s[ok]),
        }
    )


def limiar_treino(cand: pd.DataFrame, d: Dobra, q: int) -> float:
    """Quantil (1 − q%) do escore na janela de treino+calibração da dobra, sem o embargo final.
    O escore não usa rótulo; mesmo assim nada do teste (nem do embargo) entra."""
    dec = cand["decisao"].to_numpy(dtype="int64")
    janela = (dec >= d.treino[0]) & (dec < d.teste[0] - EMBARGO_MS)
    esc = cand["escore"].to_numpy(dtype="float64")[janela]
    if len(esc) == 0:
        return math.inf
    return float(np.quantile(esc, 1.0 - q / 100.0))


# ------------------------------------------------------------------ simulação
def simular_candidatos(
    df_1m: pd.DataFrame, cand: pd.DataFrame, precos: SeriePrecos, exp: Expiracao
) -> pd.DataFrame:
    """Simula cada candidato isoladamente (``sem_sobreposicao=False``): aplicar a regra de um sinal
    por vencimento depois, só sobre os escolhidos, dá o mesmo resultado que simular o subconjunto.
    """
    regra = EXNOVA.regras[exp]
    atr_ = pd.Series(
        calcular_atr(df_1m, 14).to_numpy(dtype="float64"),
        index=df_1m.index.to_numpy(dtype="int64") + _M,
    )
    ev = cand.sort_values("decisao", kind="stable").reset_index(drop=True)
    ops = simular_eventos(ev[["decisao", "direcao"]], precos, regra, atr_, EXECUCAO, False)
    extra = ev.drop(columns=["decisao", "direcao"])
    return pd.concat([ops.reset_index(drop=True), extra], axis=1)


def _mes(t: int) -> str:
    return str(pd.Timestamp(t, unit="ms", tz="UTC").strftime("%Y-%m"))


def _saida(
    ops: pd.DataFrame, ativo: str, hip: str, config: str, exp: str, mes: str, p: np.ndarray | None
) -> pd.DataFrame:
    """Aplica um sinal por vencimento e mantém só as operações liquidadas."""
    if len(ops) == 0:
        return pd.DataFrame(columns=[*COLUNAS_SAIDA, "p"])
    ops = ops.assign(p=np.nan if p is None else p)
    ops = aplicar_sobreposicao(ops)
    ops = ops[ops["resultado"].isin(LIQUIDADAS)]
    ops = ops.assign(ativo=ativo, hip=hip, config=config, exp=exp, mes=mes)
    return ops[[*COLUNAS_SAIDA, "p"]]


def _vazio() -> pd.DataFrame:
    return pd.DataFrame(columns=[*COLUNAS_SAIDA, "p"])


def _juntar(partes: list[pd.DataFrame]) -> pd.DataFrame:
    partes = [x for x in partes if len(x)]
    return pd.concat(partes, ignore_index=True) if partes else _vazio()


def rodar_sel(
    df_1m: pd.DataFrame,
    precos: SeriePrecos,
    dobras_: list[Dobra],
    ativo: str,
    ctx: Contextos | None = None,
) -> pd.DataFrame:
    """H-SEL: por dobra, limiar = quantil do escore no treino; opera o teste no topo q%."""
    ctx = ctx or calcular_contextos(df_1m)
    partes: list[pd.DataFrame] = []
    for tf in TEMPOS:
        cand = candidatos_sel(pontuacao(df_1m, tf, ctx))
        todas = simular_candidatos(df_1m, cand, precos, EXPIRACAO[tf])
        dec = todas["decisao"].to_numpy(dtype="int64")
        esc = todas["escore"].to_numpy(dtype="float64")
        for d in dobras_:
            teste = (dec >= d.teste[0]) & (dec < d.teste[1])
            mes = _mes(d.teste[0])
            partes.append(_saida(todas[teste], ativo, "BASE", f"BASE|sel|{tf}", tf, mes, None))
            for q in QUANTIS:
                lim = limiar_treino(cand, d, q)
                sel = teste & (esc >= lim)
                partes.append(_saida(todas[sel], ativo, "SEL", f"SEL|q{q}|{tf}", tf, mes, None))
    return _juntar(partes)


# ------------------------------------------------------------------ H-META
def anexar_variaveis(cand: pd.DataFrame, pont: pd.DataFrame, max_idade_ms: int) -> pd.DataFrame:
    """Variáveis do secundário, **relativas à direção da chamada** (positivo = a favor dela), com
    a pontuação do último fechamento de ``pont`` até a decisão (NaN se mais velho que
    ``max_idade_ms``)."""
    idx = pont.index.to_numpy(dtype="int64")
    d = cand["decisao"].to_numpy(dtype="int64")
    dirc = cand["direcao"].to_numpy(dtype="float64")
    j = np.searchsorted(idx, d, side="right") - 1
    jj = np.clip(j, 0, None)
    idade = d - idx[jj] if len(idx) else np.full(len(d), np.iinfo("int64").max)
    ok = (j >= 0) & (idade <= max_idade_ms) if len(idx) else np.zeros(len(d), bool)

    def pegar(col: str) -> np.ndarray:
        v = pont[col].to_numpy(dtype="float64")[jj] if len(idx) else np.full(len(d), np.nan)
        return np.where(ok, v, np.nan)

    sit = cand["situacao"].to_numpy(dtype=object) if "situacao" in cand else None
    nan = np.full(len(d), np.nan)
    saida = {
        "dT": dirc * pegar("T"), "dE": dirc * pegar("E"), "dM": dirc * pegar("M"),
        "dF": dirc * pegar("F"), "dP": dirc * pegar("P"), "g": pegar("g"),
        "absS": np.abs(pegar("S")), "dS": dirc * pegar("S"),
        "drsi": dirc * (pegar("rsi") - 50.0) / 50.0, "atr_rel": pegar("atr_rel"),
        "adx": pegar("adx"), "vol_rel": pegar("vol_rel"),
        "idade_min": np.where(ok, idade / _M, np.nan),
        "confl": cand["confluencias"].to_numpy(dtype="float64") if sit is not None else 0.0 * nan,
        "dist_sr": cand["dist_sr_atr"].to_numpy(dtype="float64") if sit is not None else nan,
        "queda_p": cand["queda_pressao"].to_numpy(dtype="float64") if sit is not None else nan,
    }  # fmt: skip
    for i in range(1, 9):
        saida[f"is_S{i}"] = (
            (sit == f"S{i}").astype("float64") if sit is not None else np.zeros(len(d))
        )
    x = pd.DataFrame(saida)[list(VARIAVEIS_META)]
    if sit is None:  # sem situações: colunas inexistentes valem 0, não "faltante"
        x[["dist_sr", "queda_p"]] = 0.0
    return x


def _modelo() -> object:
    return make_pipeline(
        SimpleImputer(strategy="median", keep_empty_features=True),
        StandardScaler(),
        LogisticRegression(C=float(str(MODELO["C"])), max_iter=int(str(MODELO["max_iter"]))),
    )


def _logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.asarray(np.log(p / (1 - p))).reshape(-1, 1)


def escolher_limiar(p: np.ndarray, y: np.ndarray) -> float | None:
    """Limiar da grade com maior valor esperado (payout 0,86) na calibração, com pelo menos
    ``MIN_OPERACOES_CALIBRACAO`` operações e valor esperado > 0; senão não opera."""
    melhor: tuple[float, float] | None = None
    for t in GRADE_LIMIAR:
        sel = p >= t
        if int(sel.sum()) < MIN_OPERACOES_CALIBRACAO:
            continue
        acc = float(np.mean(y[sel]))
        ev = acc * PAYOUT - (1.0 - acc)
        if melhor is None or ev > melhor[1]:
            melhor = (t, ev)
    return melhor[0] if melhor is not None and melhor[1] > 0 else None


def _ajustar(
    x_tr: np.ndarray, y_tr: np.ndarray, x_ca: np.ndarray, y_ca: np.ndarray
) -> Callable[[np.ndarray], np.ndarray]:
    """Logística treinada no treino; calibração de Platt ajustada na calibração (se houver
    amostras suficientes dos dois lados; senão probabilidade bruta)."""
    modelo = _modelo()
    modelo.fit(x_tr, y_tr)  # type: ignore[attr-defined]

    def bruto(x: np.ndarray) -> np.ndarray:
        return np.asarray(modelo.predict_proba(x))[:, 1]  # type: ignore[attr-defined]

    if len(y_ca) >= int(str(MODELO["min_calibracao_platt"])) and len(np.unique(y_ca)) == 2:
        platt = LogisticRegression(C=1e6, max_iter=1000).fit(_logit(bruto(x_ca)), y_ca)
        return lambda x: np.asarray(platt.predict_proba(_logit(bruto(x))))[:, 1]
    return bruto


def rodar_meta(
    df_1m: pd.DataFrame,
    precos: SeriePrecos,
    dobras_: list[Dobra],
    ativo: str,
    ctx: Contextos | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """H-META: devolve (operações, previsões fora da amostra de todos os candidatos de teste)."""
    ctx = ctx or calcular_contextos(df_1m)
    pont = {tf: pontuacao(df_1m, tf, ctx) for tf in TEMPOS}
    leit = candidatos_sel(pont["15m"])
    leit = leit[leit["escore"] >= LIMIAR_LEITURA].drop(columns=["escore"]).reset_index(drop=True)
    fontes = {
        "sit": (anexar_variaveis(ctx.situacoes, pont["5m"], 5 * _M), ctx.situacoes),
        "leit": (anexar_variaveis(leit, pont["15m"], 15 * _M), leit),
    }
    ops_saida: list[pd.DataFrame] = []
    previsoes: list[pd.DataFrame] = []
    for fonte, (x_df, cand) in fontes.items():
        # as variáveis são alinhadas à ordem de ``cand``; a simulação ordena por decisão (estável)
        ordem = np.argsort(cand["decisao"].to_numpy(dtype="int64"), kind="stable")
        cand = cand.iloc[ordem].reset_index(drop=True)
        x_df = x_df.iloc[ordem].reset_index(drop=True)
        x = x_df.to_numpy(dtype="float64")
        for tf in TEMPOS:
            exp = EXPIRACAO[tf]
            config = f"META|{fonte}|{tf}"
            todas = simular_candidatos(df_1m, cand[["decisao", "direcao"]], precos, exp)
            res = todas["resultado"].to_numpy(dtype=object)
            rotulado = (res == "WIN") | (res == "LOSS")
            y = (res == "WIN").astype("int64")
            dec = todas["decisao"].to_numpy(dtype="int64")
            meta = todas[["decisao", "vencimento_t"]]
            for d in dobras_:
                tr, ca = mascaras_treino_calibracao(meta, d)
                tr, ca = tr & rotulado, ca & rotulado
                teste = (dec >= d.teste[0]) & (dec < d.teste[1])
                mes = _mes(d.teste[0])
                base = f"BASE|{fonte}|{tf}"
                ops_saida.append(_saida(todas[teste], ativo, "BASE", base, tf, mes, None))
                if int(tr.sum()) < int(str(MODELO["min_treino"])) or len(np.unique(y[tr])) < 2:
                    continue
                prever = _ajustar(x[tr], y[tr], x[ca], y[ca])
                lim = escolher_limiar(prever(x[ca]), y[ca]) if ca.any() else None
                if not teste.any():
                    continue
                p_te = prever(x[teste])
                y_te = np.where(rotulado[teste], y[teste], np.nan)
                previsoes.append(
                    pd.DataFrame(
                        {
                            "ativo": ativo, "config": config, "mes": mes,
                            "decisao": dec[teste], "direcao": todas["direcao"].to_numpy()[teste],
                            "p": p_te, "y": y_te, "limiar": np.nan if lim is None else lim,
                        }
                    )
                )  # fmt: skip
                if lim is None:
                    continue
                escolhido = np.zeros(len(todas), dtype=bool)
                escolhido[np.flatnonzero(teste)] = p_te >= lim
                p_all = np.full(len(todas), np.nan)
                p_all[np.flatnonzero(teste)] = p_te
                ops_saida.append(
                    _saida(todas[escolhido], ativo, "META", config, tf, mes, p_all[escolhido])
                )
    prev = pd.concat(previsoes, ignore_index=True) if previsoes else pd.DataFrame(
        columns=["ativo", "config", "mes", "decisao", "direcao", "p", "y", "limiar"]
    )
    return _juntar(ops_saida), prev


# ------------------------------------------------------------------ robustez a desvio da corretora
def marcar_quase_empate(ops: pd.DataFrame) -> pd.DataFrame:
    """Coluna ``quase_empate``: operação liquidada com |fechamento − entrada| ≤ limiar do ativo."""
    dif = (ops["preco_vencimento"] - ops["preco_entrada"]).abs()
    lim = ops["ativo"].map(LIMIAR_QUASE_EMPATE).astype("float64")
    liquidada = ops["resultado"].isin(LIQUIDADAS)
    return ops.assign(quase_empate=(dif <= lim) & liquidada, diferenca_usd=dif)


def resultado_pessimista(ops: pd.DataFrame) -> pd.Series:
    """Resultado com todo quase-empate (inclusive empate exato) contado como derrota."""
    q = ops["quase_empate"] if "quase_empate" in ops else marcar_quase_empate(ops)["quase_empate"]
    return ops["resultado"].where(~q.astype(bool), "LOSS")


# ------------------------------------------------------------------ inferência e decisão
def bootstrap_blocos(
    w: np.ndarray, n: np.ndarray, rng: np.random.Generator
) -> dict[str, float]:
    """Bootstrap por blocos circulares de ``BLOCO_DIAS`` dias corridos (``w``: vitórias e ``n``:
    operações decididas por dia, com zeros nos dias sem operação). Taxa = Σw/Σn; IC percentil 95%
    e p unilateral (H0: taxa ≤ equilíbrio) com a distribuição centrada no equilíbrio."""
    total = float(n.sum())
    if total == 0:
        return {"taxa": math.nan, "ic_inf": math.nan, "ic_sup": math.nan, "pvalor": 1.0}
    taxa = float(w.sum() / total)
    dias = len(w)
    bloco = min(BLOCO_DIAS, dias)
    nb = math.ceil(dias / bloco)
    ini = rng.integers(0, dias, size=(BOOTSTRAP, nb))
    idx = ((ini[:, :, None] + np.arange(bloco)) % dias).reshape(BOOTSTRAP, nb * bloco)[:, :dias]
    sn = n[idx].sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        boot = w[idx].sum(axis=1) / sn
    boot = boot[np.isfinite(boot)]
    nulo = boot - taxa + P_EQ
    p = (1 + int((nulo >= taxa).sum())) / (len(boot) + 1)
    return {
        "taxa": taxa,
        "ic_inf": float(np.percentile(boot, 2.5)),
        "ic_sup": float(np.percentile(boot, 97.5)),
        "pvalor": float(p),
    }


def _por_dia(
    dec: np.ndarray, resultado: np.ndarray, dia0: int, dias: int
) -> tuple[np.ndarray, np.ndarray]:
    """(vitórias, decididas) por dia corrido, de ``dia0`` a ``dia0 + dias − 1``."""
    ok = (resultado == "WIN") | (resultado == "LOSS")
    d = np.clip(dec[ok] // DIA_MS - dia0, 0, dias - 1)
    w = np.bincount(d, weights=(resultado[ok] == "WIN").astype("float64"), minlength=dias)
    n = np.bincount(d, minlength=dias).astype("float64")
    return w[:dias], n[:dias]


def avaliar_familia(
    ops: pd.DataFrame, dias_periodo: int, dia0: int | None = None
) -> pd.DataFrame:
    """Avalia a família inteira (20 testes; sem operações conta com p = 1).

    Para cada teste: n, dias com operação, taxa e IC por **bootstrap de blocos de dias**, o p e o
    BH (q = 0,05 sobre os 20) na regra normal **e** na pessimista (quase-empates = derrota). Um
    teste só é aprovado se n ≥ 300, dias ≥ 30 e limite inferior do IC > 53,76% **nas duas**
    regras, com BH nas duas. Também reporta a fração de quase-empates e operações por semana."""
    vazio = len(ops) == 0
    if not vazio:
        ops = marcar_quase_empate(ops)
        if dia0 is None:
            dia0 = int(ops["decisao"].min() // DIA_MS)
    dia0 = 0 if dia0 is None else dia0
    dias_cal = max(1, int(dias_periodo))
    if not vazio:
        dias_cal = max(dias_cal, int(ops["decisao"].max() // DIA_MS) - dia0 + 1)
    linhas: list[dict[str, object]] = []
    for k, (ativo, config) in enumerate(familia()):
        sub = ops[(ops["ativo"] == ativo) & (ops["config"] == config)] if not vazio else ops
        dec = sub["decisao"].to_numpy(dtype="int64") if len(sub) else np.zeros(0, "int64")
        res = sub["resultado"].to_numpy(dtype=object) if len(sub) else np.zeros(0, object)
        pess = resultado_pessimista(sub).to_numpy(dtype=object) if len(sub) else res
        liquidadas = int(np.isin(res, LIQUIDADAS).sum())
        quase = int(sub["quase_empate"].sum()) if len(sub) else 0
        linha: dict[str, object] = {
            "ativo": ativo,
            "config": config,
            "hip": config.split("|")[0],
            "liquidadas": liquidadas,
            "por_semana": liquidadas / (dias_cal / 7.0),
            "frac_quase_empate": quase / liquidadas if liquidadas else math.nan,
        }
        for sufixo, serie, semente in (("", res, 0), ("_pess", pess, 1)):
            w, n = _por_dia(dec, serie, dia0, dias_cal)
            b = bootstrap_blocos(w, n, np.random.default_rng([SEMENTE_BOOTSTRAP, k, semente]))
            wins = int(w.sum())
            nn = int(n.sum())
            dias_op = int((n > 0).sum())
            linha[f"n{sufixo}"] = nn
            linha[f"wins{sufixo}"] = wins
            linha[f"dias{sufixo}"] = dias_op
            linha[f"taxa{sufixo}"] = b["taxa"]
            linha[f"ic_inf{sufixo}"] = b["ic_inf"]
            linha[f"ic_sup{sufixo}"] = b["ic_sup"]
            linha[f"pvalor{sufixo}"] = b["pvalor"]
            linha[f"ok{sufixo}"] = bool(
                nn >= N_MINIMO and dias_op >= DIAS_MINIMOS and b["ic_inf"] > P_EQ
            )
        lo, hi = wilson(int(linha["wins"]), int(linha["n"]))  # type: ignore[call-overload]
        linha["wilson_inf"], linha["wilson_sup"] = lo, hi
        linhas.append(linha)
    r = pd.DataFrame(linhas)
    r["bh"] = benjamini_hochberg(r["pvalor"].tolist(), Q_BH)
    r["bh_pess"] = benjamini_hochberg(r["pvalor_pess"].tolist(), Q_BH)
    r["aprovado"] = r["ok"] & r["bh"] & r["ok_pess"] & r["bh_pess"]
    return r


def descritivo_base(ops: pd.DataFrame, dias_periodo: int) -> pd.DataFrame:
    """Linhas descritivas (fora da família): todas as chamadas sem filtro, por ativo."""
    linhas = []
    base = ops[ops["hip"] == "BASE"] if len(ops) else ops
    for ativo in ATIVOS:
        for config in sorted(base["config"].unique()) if len(base) else []:
            sub = marcar_quase_empate(base[(base["ativo"] == ativo) & (base["config"] == config)])
            w = int((sub["resultado"] == "WIN").sum())
            n = w + int((sub["resultado"] == "LOSS").sum())
            wp = int((resultado_pessimista(sub) == "WIN").sum())
            linhas.append(
                {
                    "ativo": ativo, "config": config, "n": n,
                    "por_semana": len(sub) / (max(1, dias_periodo) / 7.0),
                    "taxa": w / n if n else math.nan,
                    "taxa_pess": wp / max(1, int(sub["resultado"].isin(LIQUIDADAS).sum())),
                }
            )  # fmt: skip
    return pd.DataFrame(linhas)


# ------------------------------------------------------------------ relatório
def _pct(x: object) -> str:
    return "—" if not isinstance(x, int | float) or math.isnan(x) else f"{100 * x:.2f}%"


def calibracao_md(prev: pd.DataFrame) -> list[str]:
    """Calibração fora da amostra do secundário: Brier e tabela de confiabilidade por faixa."""
    linhas = ["", "## Calibração do secundário (fora da amostra, todos os candidatos de teste)", ""]
    p = prev.dropna(subset=["y"]) if len(prev) else prev
    if len(p) == 0:
        return [*linhas, "Sem previsões (treino insuficiente em todas as dobras)."]
    linhas += ["| Config | n | Brier | Brier da taxa-base | p médio | Acerto médio |"]
    linhas += ["|---|---|---|---|---|---|"]
    for config, g in p.groupby("config"):
        y, pp = g["y"].to_numpy(dtype="float64"), g["p"].to_numpy(dtype="float64")
        brier = float(np.mean((pp - y) ** 2))
        base = float(np.mean((y.mean() - y) ** 2))
        linhas.append(
            f"| {config} | {len(g)} | {brier:.4f} | {base:.4f} | {pp.mean():.4f} | {y.mean():.4f} |"
        )
    linhas += ["", "Confiabilidade (p previsto × acerto observado, todas as H-META):", ""]
    linhas += ["| Faixa de p | n | p médio | Acerto observado |", "|---|---|---|---|"]
    cortes = [0.0, 0.45, 0.50, 0.53, 0.56, 0.60, 1.0]
    faixa = pd.cut(p["p"], cortes, include_lowest=True)
    for f, g in p.groupby(faixa, observed=True):
        linhas.append(f"| {f} | {len(g)} | {g['p'].mean():.4f} | {g['y'].mean():.4f} |")
    return linhas


def relatorio_md(
    avaliacao: pd.DataFrame, etapa: str, extra: list[str] | None = None
) -> str:
    """Relatório honesto: mostra todos os testes e diz claramente quando nada passa."""
    aprov = avaliacao[avaliacao["aprovado"]]
    vazia = int(avaliacao["n"].sum()) == 0
    linhas = [
        f"# Seletividade extrema e meta-rotulagem — etapa {etapa}",
        "",
        f"**{LIVRO_AVISO}.** Payout {PAYOUT} (equilíbrio {_pct(P_EQ)}), n ≥ {N_MINIMO}, dias ≥ "
        f"{DIAS_MINIMOS}, IC inferior (bootstrap por blocos de {BLOCO_DIAS} dias) > equilíbrio e "
        f"BH q = {Q_BH} sobre {len(avaliacao)} testes, **na regra normal e na pessimista** "
        f"(operações com |fechamento − entrada| ≤ US$ {LIMIAR_QUASE_EMPATE['BTCUSDT']:.2f} no BTC "
        f"ou US$ {LIMIAR_QUASE_EMPATE['ETHUSDT']:.2f} no ETH contadas como derrota). Hash dos "
        f"parâmetros: `{hash_atual()}`.",
        "",
    ]
    if etapa == "exploratoria":
        linhas += [
            "Etapa exploratória: leitura descritiva; **nenhuma aprovação aqui vale como "
            "evidência** (só a confirmatória decide).",
            "",
        ]
    linhas += [
        "| Ativo | Teste | n | Dias | Por semana | Taxa | IC 95% | Quase-empates | Taxa pess. "
        "| IC inf. pess. | p | BH | Aprovado |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for _, x in avaliacao.iterrows():
        ic = (
            "—"
            if math.isnan(x["ic_inf"])
            else f"{_pct(x['ic_inf'])}–{_pct(x['ic_sup'])}"
        )
        bh = "sim" if (x["bh"] and x["bh_pess"]) else "não"
        linhas.append(
            f"| {x['ativo']} | {x['config']} | {x['n']} | {x['dias']} | {x['por_semana']:.1f} "
            f"| {_pct(x['taxa'])} | {ic} | {_pct(x['frac_quase_empate'])} | {_pct(x['taxa_pess'])} "
            f"| {_pct(x['ic_inf_pess'])} | {x['pvalor']:.3g} | {bh} "
            f"| {'sim' if x['aprovado'] else 'não'} |"
        )
    linhas.append("")
    if vazia:
        linhas.append(
            "**Rodada inválida: nenhuma operação liquidada em nenhum teste.** Isso é falha de "
            'dados ou de execução, **não** é resultado de "sem vantagem".'
        )
    elif aprov.empty:
        linhas.append(
            "**Resultado: nenhuma hipótese aprovada (sem vantagem demonstrada).** Os números acima "
            "são o que saiu, sem ajuste de parâmetros."
        )
    else:
        linhas.append(
            "Aprovados nesta etapa: "
            + ", ".join(f"{x['ativo']} {x['config']}" for _, x in aprov.iterrows())
            + ". Isto **não** liga nenhum sinal: sem a etapa confirmatória não há validação."
        )
    pouco = avaliacao[
        (avaliacao["liquidadas"] > 0) & (avaliacao["por_semana"] < SEMANAL_MIN_DESCRITIVO)
    ]
    if len(pouco):
        linhas.append(
            f"Frequência: {len(pouco)} de {len(avaliacao)} testes operam menos de "
            f"{SEMANAL_MIN_DESCRITIVO} vezes por semana (seletividade sem frequência não é "
            "utilizável)."
        )
    return "\n".join([*linhas, *(extra or [])]) + "\n"
