"""Walk-forward da Fase 6d por ativo e expiração (pré-registro, §2–§6 e Emenda 1).

Para cada dobra (treino 6 meses → calibração 1 → teste 1; purga pelo vencimento real e embargo de 1
h):

1. **Primário** (HGB, hiperparâmetros da Fase 6): A = ``fs-2`` + janela; B = ``fs-2`` + ``fs-3`` +
   janela. Rótulo = alta/baixa do vencimento do slot contra a entrada (decisão + 2..10 s).
2. **OOF de B** no treino: 3 blocos temporais, cada um previsto por um modelo treinado nos outros
   (purga e embargo nas bordas). Sobre o OOF: o **secundário** C (meta-rotulagem), as **células de
   regime** de R e a opção de **recuo** de C2.
3. **Limiares** = quantis da pontuação de cada configuração nas linhas do mês de calibração.
4. **Teste:** P1 (primeiro minuto do slot acima do limiar), uma operação por slot; C2 aplica o recuo
   ao primeiro minuto de C; P0 (só o primeiro minuto da janela) e momento ingênuo como diagnósticos;
   I = a regra de indicadores escolhida por busca no treino e seleção na calibração; células do
   radar.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.isotonic import IsotonicRegression

from sinais.backtest.precos import SeriePrecos
from sinais.backtest.walk_forward import Dobra, _somar_meses
from sinais.corretoras.regras import RegraVencimento, ponto_equilibrio
from sinais.modelos.treino import HIPERPARAMETROS
from sinais.vantagem import indicadores as ind
from sinais.vantagem.janelas import MINUTO_MS, linhas_janela, rotular
from sinais.vantagem.politicas import (
    GRADE_RECUO,
    LIQUIDADAS,
    OpcaoRecuo,
    imediata,
    parada_p1,
    primeira_por_slot,
    recuo,
    valor_esperado,
)

EMBARGO_MS = 60 * MINUTO_MS
NIVEIS: dict[str, float] = {"50%": 0.5, "20%": 0.8, "10%": 0.9, "5%": 0.95, "2%": 0.98, "1%": 0.99}
QUANTIL_TOPO_OOF = 0.8  # "top 20%" do OOF (regime e recuo)
REGIME_N_MIN = 100
RECUO_MAX_LINHAS = 30_000
BLOCOS_OOF = 3

Log = Callable[[str], None]


@dataclass
class DadosAtivo:
    ativo: str
    df_1m: pd.DataFrame
    x_fs2: np.ndarray  # minutos × colunas (float32)
    x_fs3: np.ndarray
    x_radar: np.ndarray
    x_sit: np.ndarray
    celulas: pd.DataFrame  # R1..R8 (int)
    regras: np.ndarray  # minutos × 105 (int8)
    nomes_regras: list[str]
    precos: SeriePrecos
    atr: np.ndarray  # ATR14(1m) por minuto (na decisão)
    banda_incerta: np.ndarray  # faixa de 5 USD (equivalente) por minuto
    nomes_fs2: list[str] = field(default_factory=list)  # colunas de x_fs2 (modelo ao vivo)
    nomes_fs3: list[str] = field(default_factory=list)


@dataclass
class SaidaAtivo:
    operacoes: list[pd.DataFrame] = field(default_factory=list)
    escolhas: list[dict[str, Any]] = field(default_factory=list)
    congelado: dict[str, Any] = field(default_factory=dict)


def _hgb() -> HistGradientBoostingClassifier:
    return HistGradientBoostingClassifier(**HIPERPARAMETROS)


def _mes(t: int) -> str:
    return str(pd.Timestamp(t, unit="ms", tz="UTC").strftime("%Y-%m"))


@dataclass
class _Linhas:
    """Linhas de decisão da expiração, com rótulo e colunas auxiliares (todas alinhadas)."""

    q: pd.DataFrame
    jan: np.ndarray  # min_restantes, retorno desde o início da janela em ATR

    @property
    def pos(self) -> np.ndarray:
        return np.asarray(self.q["pos"].to_numpy(dtype="int64"))


def preparar_linhas(dados: DadosAtivo, regra: RegraVencimento) -> _Linhas:
    decisoes = dados.df_1m.index.to_numpy(dtype="int64") + MINUTO_MS
    q = rotular(linhas_janela(decisoes, regra), dados.precos)
    pos = q["pos"].to_numpy(dtype="int64")
    g = regra.grade_ms // MINUTO_MS
    c = dados.df_1m["c"].to_numpy(dtype="float64")
    a = dados.atr
    inicio = pos - (g - q["min_restantes"].to_numpy(dtype="int64"))
    ok = inicio >= 0
    ret = np.full(len(pos), np.nan)
    with np.errstate(invalid="ignore", divide="ignore"):
        ret[ok] = (c[pos[ok]] - c[inicio[ok]]) / a[pos[ok]]
        ant60 = np.where(pos >= 60, c[np.maximum(pos - 60, 0)], np.nan)
        tend = np.sign(c[pos] - ant60)
        ant15 = np.where(pos >= 15, c[np.maximum(pos - 15, 0)], np.nan)
        mom = np.sign(c[pos] - ant15)
    hora = pd.DatetimeIndex(pd.to_datetime(q["decisao"].to_numpy(), unit="ms", utc=True)).hour
    q = q.assign(
        atr=a[pos],
        vol=a[pos] / c[pos],
        tendencia=tend,
        momento=mom,
        bloco_hora=np.asarray(hora) // 4,
        banda=dados.banda_incerta[pos],
        slot_idx=q["slot"].to_numpy(dtype="int64") // regra.grade_ms,
    )
    jan = np.column_stack([q["min_restantes"].to_numpy(dtype="float64"), ret]).astype("float32")
    return _Linhas(q, jan)


def _x(dados: DadosAtivo, linhas: _Linhas, idx: np.ndarray, com_fs3: bool) -> np.ndarray:
    pos = linhas.pos[idx]
    partes = [dados.x_fs2[pos]]
    if com_fs3:
        partes.append(dados.x_fs3[pos])
    partes.append(linhas.jan[idx])
    return np.hstack(partes).astype("float32")


def _x_secundario(dados: DadosAtivo, linhas: _Linhas, idx: np.ndarray, p: np.ndarray) -> np.ndarray:
    pos = linhas.pos[idx]
    extra = np.column_stack([p, np.abs(p - 0.5), (p > 0.5).astype("float64")]).astype("float32")
    return np.hstack(
        [extra, _x(dados, linhas, idx, True), dados.x_radar[pos], dados.x_sit[pos]]
    ).astype("float32")


def _treinar(x: np.ndarray, y: np.ndarray) -> HistGradientBoostingClassifier:
    if len(np.unique(y)) < 2:
        raise ValueError("treino com uma classe só")
    return _hgb().fit(x, y)


def _prob(modelo: HistGradientBoostingClassifier, x: np.ndarray) -> np.ndarray:
    if len(x) == 0:
        return np.zeros(0)
    return np.asarray(modelo.predict_proba(x)[:, 1], dtype="float64")


def _mascaras(q: pd.DataFrame, d: Dobra, sub: np.ndarray) -> dict[str, np.ndarray]:
    dec = q["decisao"].to_numpy(dtype="int64")
    slot = q["slot"].to_numpy(dtype="int64")
    definido = ~np.isnan(q["alvo"].to_numpy())
    treino_tudo = (
        (dec >= d.treino[0]) & (dec < d.treino[1]) & (slot <= d.calibracao[0] - EMBARGO_MS)
    )
    return {
        "treino_tudo": treino_tudo & definido,
        "treino": treino_tudo & definido & sub,
        "calib": (dec >= d.calibracao[0])
        & (dec < d.calibracao[1])
        & (slot <= d.teste[0] - EMBARGO_MS),
        "teste": (dec >= d.teste[0]) & (dec < d.teste[1]),
    }


def oof(
    x: np.ndarray, y: np.ndarray, dec: np.ndarray, slot: np.ndarray, treino: tuple[int, int]
) -> np.ndarray:
    """Previsão fora da dobra em ``BLOCOS_OOF`` blocos temporais do treino, com purga e embargo."""
    bordas = np.linspace(treino[0], treino[1], BLOCOS_OOF + 1).astype("int64")
    p = np.full(len(y), np.nan)
    for j in range(BLOCOS_OOF):
        ini, fim = int(bordas[j]), int(bordas[j + 1])
        alvo = (dec >= ini) & (dec < fim)
        fora = ((slot <= ini - EMBARGO_MS) | (dec >= fim + EMBARGO_MS)) & ~alvo
        if alvo.any() and fora.sum() > 100:
            p[alvo] = _prob(_treinar(x[fora], y[fora]), x[alvo])
    return p


def celulas_regime(q: pd.DataFrame, lado: np.ndarray, tercis: np.ndarray) -> np.ndarray:
    """Id da célula: bloco de 4 h × tercil de volatilidade × tendência de 60 min a favor do lado."""
    vt = np.searchsorted(tercis, q["vol"].to_numpy())
    favor = (q["tendencia"].to_numpy() * np.where(lado > 0, 1, -1)) > 0
    return np.asarray(q["bloco_hora"].to_numpy() * 6 + vt * 2 + favor.astype(int))


def escolher_regime(
    q: pd.DataFrame, p_oof: np.ndarray, alvo: np.ndarray, p_eq: float
) -> tuple[set[int], np.ndarray]:
    ok = ~np.isnan(p_oof)
    tercis = np.quantile(q["vol"].to_numpy()[ok], [1 / 3, 2 / 3])
    conf = np.abs(p_oof - 0.5)
    topo = ok & (conf >= np.nanquantile(conf, QUANTIL_TOPO_OOF))
    lado = np.where(p_oof > 0.5, 1, -1)
    cel = celulas_regime(q, lado, tercis)
    acerto = (lado > 0) == (alvo == 1)
    aprovadas = set()
    for c in np.unique(cel[topo]):
        m = topo & (cel == c)
        if m.sum() >= REGIME_N_MIN and acerto[m].mean() >= p_eq:
            aprovadas.add(int(c))
    return aprovadas, tercis


def escolher_recuo(
    q: pd.DataFrame,
    p_oof: np.ndarray,
    precos: SeriePrecos,
    regra: RegraVencimento,
    payout: float,
) -> tuple[OpcaoRecuo, dict[str, float]]:
    ok = ~np.isnan(p_oof)
    conf = np.abs(p_oof - 0.5)
    topo = np.flatnonzero(ok & (conf >= np.nanquantile(conf, QUANTIL_TOPO_OOF)))
    if len(topo) > RECUO_MAX_LINHAS:
        topo = topo[np.linspace(0, len(topo) - 1, RECUO_MAX_LINHAS).astype(int)]
    cand = q.iloc[topo][["decisao", "slot"]].assign(direcao=np.where(p_oof[topo] > 0.5, 1, -1))
    atr = q["atr"].to_numpy()[topo]
    ves = {}
    for o in GRADE_RECUO:
        r = recuo(cand, precos, regra, atr, o)
        ves[o.nome] = valor_esperado(r["resultado"].to_numpy(), payout)
    melhor = max(GRADE_RECUO, key=lambda o: (ves[o.nome], o.k == 0))
    return melhor, ves


def _pontuar(
    dados: DadosAtivo,
    linhas: _Linhas,
    idx: np.ndarray,
    modelos: tuple[HistGradientBoostingClassifier, ...],
) -> dict[str, np.ndarray]:
    mod_a, mod_b, mod_c = modelos
    pb = _prob(mod_b, _x(dados, linhas, idx, True))
    pa = _prob(mod_a, _x(dados, linhas, idx, False))
    sc = _prob(mod_c, _x_secundario(dados, linhas, idx, pb))
    return {"pa": pa, "pb": pb, "A": np.abs(pa - 0.5), "B": np.abs(pb - 0.5), "C": sc}


def _registro(ops: pd.DataFrame, config: str, nivel: str, extra: dict[str, Any]) -> pd.DataFrame:
    if ops.empty:
        return pd.DataFrame()
    cols = ["slot", "decisao", "direcao", "min_restantes", "resultado", "preco_decisao",
            "preco_entrada", "preco_vencimento", "banda", "atr", "pontuacao", "prob"]  # fmt: skip
    base = ops.reindex(columns=cols)
    return base.assign(config=config, nivel=nivel, **extra)


def avaliar(
    dados: DadosAtivo,
    regra: RegraVencimento,
    expiracao: str,
    payout: float,
    dobras_: list[Dobra],
    congelar: Dobra | None,
    holdout_desde: int,
    log: Log = print,
    novos_desde: int | None = None,
) -> SaidaAtivo:
    p_eq = ponto_equilibrio(payout)
    linhas = preparar_linhas(dados, regra)
    q = linhas.q
    g = regra.grade_ms // MINUTO_MS
    passo = 2 if g <= 15 else 4
    sub = ((q["min_restantes"].to_numpy() + q["slot_idx"].to_numpy()) % passo) == 0
    alvo = q["alvo"].to_numpy()
    dec = q["decisao"].to_numpy(dtype="int64")
    slot = q["slot"].to_numpy(dtype="int64")
    atr_serie = pd.Series(dados.atr, index=dados.df_1m.index.to_numpy(dtype="int64") + MINUTO_MS)
    saida = SaidaAtivo()
    todas = list(dobras_) + ([congelar] if congelar is not None else [])
    for d in todas:
        congelada = d is congelar
        mes = _mes(d.teste[0])
        m = _mascaras(q, d, sub)
        itr, ica, ite = (np.flatnonzero(m[k]) for k in ("treino", "calib", "teste"))
        if len(itr) < 1000 or len(ica) < 100:
            log(f"{dados.ativo} {expiracao} {mes}: dados insuficientes; dobra pulada")
            continue
        y = alvo[itr].astype("int64")
        xb = _x(dados, linhas, itr, True)
        p_oof = oof(xb, y, dec[itr], slot[itr], d.treino)
        mod_b = _treinar(xb, y)
        mod_a = _treinar(_x(dados, linhas, itr, False), y)
        ok = ~np.isnan(p_oof)
        y2 = ((p_oof[ok] > 0.5) == (y[ok] == 1)).astype("int64")
        mod_c = _treinar(_x_secundario(dados, linhas, itr[ok], p_oof[ok]), y2)
        del xb
        regime, tercis = escolher_regime(q.iloc[itr], p_oof, alvo[itr], p_eq)
        opcao, ves = escolher_recuo(q.iloc[itr], p_oof, dados.precos, regra, payout)
        # busca de indicadores: treino (todas as linhas purgadas) → calibração
        itt = np.flatnonzero(m["treino_tudo"])
        av_tr = ind.avaliar_regras(
            dados.regras[linhas.pos[itt]], dados.nomes_regras, slot[itt], alvo[itt]
        )
        finalistas = ind.buscar(av_tr)
        av_ca = ind.avaliar_regras(
            dados.regras[linhas.pos[ica]], dados.nomes_regras, slot[ica], alvo[ica]
        )
        regra_i = ind.selecionar(finalistas, av_ca)

        modelos = (mod_a, mod_b, mod_c)
        pc = _pontuar(dados, linhas, ica, modelos)
        limiares = {
            cfg: {n: float(np.quantile(pc[cfg], qq)) for n, qq in NIVEIS.items()}
            for cfg in ("A", "B", "C")
        }
        acerto_cal = (pc["pb"] > 0.5) == (alvo[ica] == 1)
        def_cal = ~np.isnan(alvo[ica])
        iso = IsotonicRegression(out_of_bounds="clip", y_min=0, y_max=1).fit(
            pc["C"][def_cal], acerto_cal[def_cal].astype(float)
        )
        escolha = {
            "ativo": dados.ativo, "exp": expiracao, "mes": mes, "congelada": congelada,
            "recuo": opcao.nome, "ve_recuo": ves, "celulas_regime": sorted(regime),
            "finalistas_I": finalistas, "regra_I": regra_i, "limiares": limiares,
            "linhas_treino": len(itr), "linhas_calib": len(ica), "linhas_teste": len(ite),
        }  # fmt: skip
        if congelada:
            saida.congelado = escolha
            log(f"{dados.ativo} {expiracao}: modelo congelado para {mes}: {escolha}")
            continue
        saida.escolhas.append(escolha)
        if len(ite) == 0:
            continue
        pt = _pontuar(dados, linhas, ite, modelos)
        qt = q.iloc[ite].reset_index(drop=True)
        conjunto = rotulo_conjunto(d.teste[0], holdout_desde, novos_desde)
        extra = {"ativo": dados.ativo, "exp": expiracao, "mes": mes, "conjunto": conjunto}
        lado_b = np.where(pt["pb"] > 0.5, 1, -1)
        lado_a = np.where(pt["pa"] > 0.5, 1, -1)
        prob_c = iso.predict(pt["C"])
        sim_b = imediata(qt.assign(direcao=lado_b), dados.precos, regra, atr_serie)
        sim_a = imediata(qt.assign(direcao=lado_a), dados.precos, regra, atr_serie)
        regs: list[pd.DataFrame] = []
        inicio_janela = qt["min_restantes"].to_numpy() == g
        cel_b = celulas_regime(qt, lado_b, tercis)
        no_regime = np.isin(cel_b, list(regime))
        for nivel in NIVEIS:
            for cfg, sim, pont, filtro in (
                ("A", sim_a, pt["A"], None),
                ("B", sim_b, pt["B"], None),
                ("C", sim_b, pt["C"], None),
                ("R", sim_b, pt["B"], no_regime),
                ("P0", sim_b, pt["B"], inicio_janela),
            ):
                lim = limiares["B" if cfg in ("R", "P0") else cfg][nivel]
                passa = pont >= lim
                if filtro is not None:
                    passa &= filtro
                s = sim.assign(pontuacao=pont, prob=prob_c if cfg == "C" else np.nan)[passa]
                regs.append(_registro(parada_p1(qt[passa], passa, s), cfg, nivel, extra))
            # C2: recuo sobre o primeiro minuto de C em cada slot
            passa = pt["C"] >= limiares["C"][nivel]
            prim = primeira_por_slot(
                qt[passa].assign(
                    direcao=lado_b[passa], pontuacao=pt["C"][passa], prob=prob_c[passa]
                )  # fmt: skip
            )
            if not prim.empty:
                r2 = recuo(prim, dados.precos, regra, prim["atr"].to_numpy(), opcao)
                pulos = r2[~np.isin(r2["resultado"].to_numpy(), LIQUIDADAS)]
                r2 = r2[np.isin(r2["resultado"].to_numpy(), LIQUIDADAS)]
                regs.append(_registro(r2, "C2", nivel, {**extra, "nao_entrou": len(pulos)}))
        # momento ingênuo: todo slot, primeiro minuto da janela
        mom = qt["momento"].to_numpy()
        mm = inicio_janela & (mom != 0) & ~np.isnan(mom)
        sim_m = imediata(qt[mm].assign(direcao=mom[mm].astype(int)), dados.precos, regra, atr_serie)
        regs.append(_registro(parada_p1(qt[mm], mm, sim_m), "momento", "todos", extra))
        # I: regra escolhida
        if regra_i is not None:
            j = dados.nomes_regras.index(regra_i)
            si = dados.regras[linhas.pos[ite], j].astype(int)
            mi = si != 0
            sim_i = imediata(qt[mi].assign(direcao=si[mi]), dados.precos, regra, atr_serie)
            regs.append(_registro(parada_p1(qt[mi], mi, sim_i), "I", "regra", extra))
        # células do radar (só 15m; sem ajuste)
        if g == 15:
            for cel in dados.celulas.columns:
                sc_ = dados.celulas[cel].to_numpy()[linhas.pos[ite]]
                mc = sc_ != 0
                sim_r = imediata(qt[mc].assign(direcao=sc_[mc]), dados.precos, regra, atr_serie)
                regs.append(
                    _registro(parada_p1(qt[mc], mc, sim_r), f"radar_{cel}", "celula", extra)
                )
        validos = [r for r in regs if not r.empty]
        if validos:
            saida.operacoes.append(pd.concat(validos, ignore_index=True))
        n_ops = sum(len(r) for r in validos)
        log(
            f"{dados.ativo} {expiracao} {mes} ({conjunto}): {n_ops} registros; recuo={opcao.nome}; "
            f"regime={len(regime)} células; I={regra_i}"
        )
    return saida


def rotulo_conjunto(teste: int, holdout_desde: int, novos_desde: int | None) -> str:
    """Conjunto do mês de teste: descoberta (2025-06..2026-07), holdout já visto (2026-08..10) ou
    confirmatória (meses novos, a partir de 2026-11, só pelo pré-registro confirmatório)."""
    if novos_desde is not None and teste >= novos_desde:
        return "confirmatoria"
    return "holdout_visto" if teste >= holdout_desde else "descoberta"


def dobras_fase(inicio: int, fim: int, treino: int = 6, calib: int = 1) -> list[Dobra]:
    """Todas as dobras 6/1/1 com teste dentro de ``[inicio, fim)`` (sem holdout reservado: o holdout
    já visto é marcado por mês de teste)."""
    from sinais.backtest.walk_forward import dobras

    return dobras(inicio, fim, treino, calib, 1, 0)


def dobra_congelada(mes_teste: int, treino: int = 6, calib: int = 1) -> Dobra:
    c0 = _somar_meses(mes_teste, -calib)
    t0 = _somar_meses(c0, -treino)
    return Dobra((t0, c0), (c0, mes_teste), (mes_teste, _somar_meses(mes_teste, 1)))


def nan_para_none(x: float) -> float | None:
    return None if math.isnan(x) else x
