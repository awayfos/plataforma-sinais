"""Harness do pré-registro de pullback, hierarquia 4h/1D e consolidação (H1, H2 e H3).

Congelado em ``docs/pesquisa/preregistro-pullback-mtf.md`` **antes de qualquer resultado**. Este
módulo só reúne: (1) a geração **causal** de eventos de entrada, com os detectores de produção
(``analise.pullback``, ``analise.consolidacao``, ``analise.mtf``); (2) a simulação com a execução
já usada nas fases 6c/6d (``situacoes.simulacao``: entrada em decisão + 2..10 s, vencimento da
Exnova, preço de 1 s, empate devolve, uma operação por vencimento); (3) os critérios de decisão
(n e dias mínimos, IC inferior por bootstrap de dias > ponto de equilíbrio, Benjamini-Hochberg
sobre toda a família).

Honestidade: nada aqui escolhe parâmetro por resultado. ``HASH_PARAMETROS`` fixa os parâmetros; um
teste exige que o documento do pré-registro traga o mesmo hash. A etapa confirmatória é recusada
antes de ``DATA_MIN_CONFIRMATORIA``. Nenhum resultado daqui vira sinal ou probabilidade no produto.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import asdict
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from sinais.analise import mtf
from sinais.analise.consolidacao import ParamConsolidacao, varrer_rompimentos
from sinais.analise.estrutura import estrutura
from sinais.analise.indicadores import atr as calcular_atr
from sinais.analise.pullback import BALDES, PARAMETROS_TEMPO, varrer_pullbacks
from sinais.backtest.metricas import benjamini_hochberg, wilson
from sinais.backtest.precos import SeriePrecos
from sinais.core.dominio import Expiracao, TempoGrafico
from sinais.corretoras.regras import EXNOVA
from sinais.features.snapshot import agregar_quadro
from sinais.situacoes.parametros import EXECUCAO
from sinais.situacoes.simulacao import simular_eventos

_M = 60_000
# Mesmo valor de corretoras.regras.PAYOUT_PADRAO, mas pré-registrado e independente: não importar.
PAYOUT = 0.86
P_EQ = 1.0 / (1.0 + PAYOUT)  # 53,76%
N_MINIMO = 300
DIAS_MINIMOS = 30  # dias distintos com operações (a unidade independente é o dia, não o evento)
BOOTSTRAP = 10_000  # reamostragens de dias
SEMENTE_BOOTSTRAP = 20261208
DIA_MS = 86_400_000
Q_BH = 0.05
ATIVOS = ("BTCUSDT", "ETHUSDT")
TEMPOS = ("5m", "15m")
_TG = {"5m": TempoGrafico.M5, "15m": TempoGrafico.M15}
EXPIRACAO_PRIMARIA = "15m"
ROTULO_EXPIRACAO = {Expiracao.M5: "5m", Expiracao.M15: "15m"}
CAUDA_4H, CAUDA_1D = 120, 90  # candles usados no viés (iguais ao provedor ao vivo)
LIVRO_AVISO = "pesquisa pré-registrada — não validado — não é sinal"

# Etapas (inclusive nas duas pontas). Sem sobreposição: o holdout nunca entra na descoberta.
ETAPAS: dict[str, tuple[str, str]] = {
    "exploratoria": ("2024-11", "2026-04"),
    "validacao": ("2026-05", "2026-10"),
    "confirmatoria": ("2027-01", "2027-12"),
}
DATA_MIN_CONFIRMATORIA = date(2028, 1, 15)  # depois da publicação de 2027-12 na Binance

COMPRIMIDA = ("comprimida", "nao_comprimida")
GRUPOS_NIVEL: tuple[str, ...] = (
    *(f"H1|{tf}|{b}" for tf in TEMPOS for b in BALDES),
    "H2|a_favor",
    *(f"H3|{tf}|{c}" for tf in TEMPOS for c in COMPRIMIDA),
)
GRUPO_DIF = "H2|dif"


def familia() -> list[tuple[str, str]]:
    """Todos os testes da família de BH, em ordem fixa: (ativo, grupo)."""
    return [(a, g) for a in ATIVOS for g in (*GRUPOS_NIVEL, GRUPO_DIF)]


def parametros_congelados() -> dict[str, object]:
    return {
        "pullback": {k: asdict(v) for k, v in sorted(PARAMETROS_TEMPO.items())},
        "consolidacao": asdict(ParamConsolidacao()),
        "mtf": {
            "parametros": {k: list(v) for k, v in sorted(mtf.PARAMETROS.items())},
            "pesos": mtf.PESOS,
            "limiar_inclinacao_atr": mtf.LIMIAR_INCLINACAO_ATR,
            "candles_inclinacao": mtf.CANDLES_INCLINACAO,
            "limiar_contexto": mtf.LIMIAR_CONTEXTO,
            "cauda_4h": CAUDA_4H,
            "cauda_1d": CAUDA_1D,
        },
        "execucao": asdict(EXECUCAO),
        "criterios": {
            "payout": PAYOUT,
            "n_minimo": N_MINIMO,
            "dias_minimos": DIAS_MINIMOS,
            "bootstrap": BOOTSTRAP,
            "semente_bootstrap": SEMENTE_BOOTSTRAP,
            "inferencia": "bootstrap por dia (cluster), IC percentil 95%, p unilateral centrado",
            "q_bh": Q_BH,
            "expiracao_primaria": EXPIRACAO_PRIMARIA,
            "familia": [f"{a}|{g}" for a, g in familia()],
        },
        "etapas": ETAPAS,
    }


HASH_PARAMETROS = "64c438d645f2edec095f1544fc8f338d7f9de8ad120c88c2e2fcf3ad6dc3cbc3"


def hash_atual() -> str:
    return hashlib.sha256(json.dumps(parametros_congelados(), sort_keys=True).encode()).hexdigest()


_RAIZ_SINAIS = Path(__file__).resolve().parents[1]  # backend/src/sinais
ARQUIVOS_FONTE = (
    "analise/pullback.py",
    "analise/consolidacao.py",
    "analise/mtf.py",
    "vantagem/pullback_mtf.py",
    "vantagem/pullback_exec.py",
)
DOC_PREREGISTRO = _RAIZ_SINAIS.parents[2] / "docs" / "pesquisa" / "preregistro-pullback-mtf.md"


def hash_fontes(raiz: Path = _RAIZ_SINAIS, arquivos: tuple[str, ...] = ARQUIVOS_FONTE) -> str:
    """SHA-256 do código (detectores e harness), com fim de linha normalizado para LF."""
    h = hashlib.sha256()
    for nome in sorted(arquivos):
        h.update(nome.encode() + b"\0")
        h.update((raiz / nome).read_bytes().replace(b"\r\n", b"\n") + b"\0")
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
            "as fontes dos detectores/harness diferem das fixadas no pré-registro "
            "(SHA256_FONTES): mude o código só com uma emenda datada antes da confirmatória"
        )


def etapa_permitida(etapa: str, hoje: date) -> None:
    if etapa not in ETAPAS:
        raise ValueError(f"etapa desconhecida: {etapa}")
    if etapa == "confirmatoria":
        if hoje < DATA_MIN_CONFIRMATORIA:
            raise PermissionError(
                f"a etapa confirmatória só roda a partir de {DATA_MIN_CONFIRMATORIA} "
                "(meses de 2027 ainda não existem ou não foram publicados)"
            )
        verificar_codigo_congelado()


def periodo_ms(etapa: str) -> tuple[int, int]:
    """[início, fim) em ms UTC da etapa."""
    ini, fim = ETAPAS[etapa]
    a = pd.Timestamp(f"{ini}-01", tz="UTC")
    b = pd.Timestamp(f"{fim}-01", tz="UTC") + pd.offsets.MonthBegin(1)
    return int(a.value // 1_000_000), int(b.value // 1_000_000)


# ------------------------------------------------------------------ viés 4h/1D, causal
def serie_vies_maior(df_1m: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """(instantes de fechamento de candles de 4h/1D, viés combinado vigente a partir de cada um).

    O viés de um candle usa só os últimos ``CAUDA_*`` candles **até ele** (o que o motor ao vivo
    também usa); ``sem_dados`` enquanto faltarem candles."""
    quadros = {
        "4h": (agregar_quadro(df_1m, TempoGrafico.H4), CAUDA_4H, TempoGrafico.H4),
        "1d": (agregar_quadro(df_1m, TempoGrafico.D1), CAUDA_1D, TempoGrafico.D1),
    }
    fechamentos: dict[str, np.ndarray] = {}
    votos: dict[str, list[int | None]] = {}
    for nome, (q, cauda, tg) in quadros.items():
        fechamentos[nome] = q.index.to_numpy(dtype="int64") + tg.duracao_ms
        votos[nome] = [
            mtf.vies_do_tempo(q.iloc[max(0, k + 1 - cauda) : k + 1], nome).vies
            for k in range(len(q))
        ]
    t = np.union1d(fechamentos["4h"], fechamentos["1d"])
    saida = np.empty(len(t), dtype=object)
    for j, instante in enumerate(t):
        v: dict[str, int | None] = {}
        for nome in ("4h", "1d"):
            k = int(np.searchsorted(fechamentos[nome], instante, side="right")) - 1
            v[nome] = votos[nome][k] if k >= 0 else None
        saida[j] = mtf.combinar_votos(v["4h"], v["1d"])[0]
    return t, saida


def _vies_em(t: np.ndarray, vies: np.ndarray, decisoes: np.ndarray) -> np.ndarray:
    i = np.searchsorted(t, decisoes, side="right") - 1
    return np.where(i >= 0, vies[np.clip(i, 0, None)], "sem_dados").astype(object)


# ------------------------------------------------------------------ eventos (causais)
COLUNAS_EVENTO = ["decisao", "direcao", "hipotese", "tf", "grupo", "alinhamento"]


def _alinhar(direcao: np.ndarray, vies: np.ndarray) -> list[str]:
    saida: list[str] = []
    for d, v in zip(direcao, vies, strict=True):
        a = mtf.alinhamento_de(int(d), v)
        saida.append("sem_dados" if a is None else a)
    return saida


def todos_eventos(df_1m: pd.DataFrame) -> pd.DataFrame:
    """Eventos de entrada de H1, H2 e H3 (uma linha por evento), em ordem de decisão.

    Decisão = fechamento do candle (5m ou 15m) que dispara o evento. Direção: H1 e H3 a favor do
    impulso/rompimento; H2, a da estrutura do 15m. Nenhum dado posterior à decisão é lido."""
    t_vies, vies = serie_vies_maior(df_1m)
    linhas: list[pd.DataFrame] = []
    quadros = {tf: agregar_quadro(df_1m, _TG[tf]) for tf in TEMPOS}

    def juntar(hip: str, tf: str, decisao: list[int], direcao: list[int], grupo: list[str]) -> None:
        if not decisao:
            return
        d = np.asarray(decisao, dtype="int64")
        di = np.asarray(direcao, dtype="int64")
        linhas.append(
            pd.DataFrame(
                {
                    "decisao": d,
                    "direcao": di,
                    "hipotese": hip,
                    "tf": tf,
                    "grupo": grupo,
                    "alinhamento": _alinhar(di, _vies_em(t_vies, vies, d)),
                }
            )
        )

    for tf in TEMPOS:
        q, dur = quadros[tf], _TG[tf].duracao_ms
        t = q.index.to_numpy(dtype="int64")
        pbs = varrer_pullbacks(q, tf)
        juntar(
            "H1",
            tf,
            [int(t[i]) + dur for i, _ in pbs],
            [d.direcao for _, d in pbs],
            [f"H1|{tf}|{d.balde}" for _, d in pbs],
        )
        cxs = varrer_rompimentos(q, tf)
        juntar(
            "H3",
            tf,
            [int(t[i]) + dur for i, _ in cxs],
            [d.rompimento for _, d in cxs],
            [f"H3|{tf}|{'comprimida' if d.comprimida else 'nao_comprimida'}" for _, d in cxs],
        )
    # H2: a cada candle de 15m com estrutura definida, na direção dela
    q15 = quadros["15m"]
    tend = estrutura(q15, 3)["tendencia"].to_numpy()
    pos = np.flatnonzero(tend != 0)
    if len(pos):
        d15 = q15.index.to_numpy(dtype="int64")[pos] + _TG["15m"].duracao_ms
        di = tend[pos].astype("int64")
        alin = _alinhar(di, _vies_em(t_vies, vies, d15))
        h2 = pd.DataFrame(
            {
                "decisao": d15,
                "direcao": di,
                "hipotese": "H2",
                "tf": "15m",
                "grupo": [f"H2|{a}" for a in alin],
                "alinhamento": alin,
            }
        )
        linhas.append(h2[h2["alinhamento"] != "sem_dados"])
    if not linhas:
        return pd.DataFrame(columns=COLUNAS_EVENTO)
    ev = pd.concat(linhas, ignore_index=True)
    ev = ev.sort_values(["decisao", "hipotese", "tf", "grupo"], kind="stable")
    return ev.reset_index(drop=True)[COLUNAS_EVENTO]


# ------------------------------------------------------------------ simulação
def simular_grupos(
    df_1m: pd.DataFrame, eventos: pd.DataFrame, precos_1s: SeriePrecos, exp: Expiracao
) -> pd.DataFrame:
    """Simula cada grupo separadamente (um sinal ativo por vencimento *dentro* do grupo), com a
    regra de vencimento da Exnova para ``exp`` e a execução congelada (``EXECUCAO``)."""
    regra = EXNOVA.regras[exp]
    atr_ = pd.Series(
        calcular_atr(df_1m, 14).to_numpy(dtype="float64"),
        index=df_1m.index.to_numpy(dtype="int64") + _M,
    )
    partes = []
    for grupo, sub in eventos.groupby("grupo", sort=True):
        sub = sub.sort_values("decisao", kind="stable")
        ops = simular_eventos(sub[["decisao", "direcao"]], precos_1s, regra, atr_, EXECUCAO)
        ops = ops.assign(
            grupo=grupo,
            hipotese=sub["hipotese"].to_numpy(),
            tf=sub["tf"].to_numpy(),
            alinhamento=sub["alinhamento"].to_numpy(),
            exp=ROTULO_EXPIRACAO[exp],
        )
        partes.append(ops)
    return pd.concat(partes, ignore_index=True) if partes else pd.DataFrame()


# ------------------------------------------------------------------ decisão
def _por_dia(ops: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """(vitórias, decididas) por dia UTC, só dias com operação decidida."""
    dec = ops[ops["resultado"].isin(["WIN", "LOSS"])]
    if dec.empty:
        return np.zeros(0), np.zeros(0)
    dia = (dec["decisao"].to_numpy(dtype="int64") // DIA_MS).astype("int64")
    g = pd.DataFrame({"dia": dia, "w": (dec["resultado"] == "WIN").to_numpy()}).groupby("dia")["w"]
    return g.sum().to_numpy(dtype="float64"), g.size().to_numpy(dtype="float64")


def _amostras(rng: np.random.Generator, dias: int) -> np.ndarray:
    return rng.integers(0, dias, size=(BOOTSTRAP, dias))


def _nivel_cluster(ops: pd.DataFrame, rng: np.random.Generator) -> dict[str, float]:
    """Taxa, IC percentil 95% e p unilateral (H0: taxa <= equilíbrio) por bootstrap de dias."""
    w, n = _por_dia(ops)
    if n.sum() == 0:
        return {"n": 0, "wins": 0, "taxa": math.nan, "ic_inf": math.nan, "ic_sup": math.nan,
                "pvalor": 1.0, "dias": 0}  # fmt: skip
    idx = _amostras(rng, len(n))
    taxa = w.sum() / n.sum()
    boot = w[idx].sum(axis=1) / n[idx].sum(axis=1)
    nulo = boot - taxa + P_EQ  # distribuição sob H0: centrada no equilíbrio
    p = (1 + int((nulo >= taxa).sum())) / (BOOTSTRAP + 1)
    return {"n": int(n.sum()), "wins": int(w.sum()), "taxa": float(taxa),
            "ic_inf": float(np.percentile(boot, 2.5)), "ic_sup": float(np.percentile(boot, 97.5)),
            "pvalor": p, "dias": len(n)}  # fmt: skip


def _diferenca_cluster(
    a: pd.DataFrame, b: pd.DataFrame, rng: np.random.Generator
) -> dict[str, float]:
    """Taxa(a) − taxa(b), bootstrap dos **mesmos dias** nos dois lados (regimes compartilhados)."""
    dec = {k: x[x["resultado"].isin(["WIN", "LOSS"])] for k, x in (("a", a), ("b", b))}
    dias = np.union1d(
        *(np.unique(x["decisao"].to_numpy(dtype="int64") // DIA_MS) for x in dec.values())
    )
    if len(dias) == 0:
        return {"n": 0, "wins": 0, "taxa": math.nan, "pvalor": 1.0, "dias": 0, "na": 0, "nb": 0}
    mats = []
    for x in dec.values():
        d = x["decisao"].to_numpy(dtype="int64") // DIA_MS
        pos = np.searchsorted(dias, d)
        w = np.bincount(pos, weights=(x["resultado"] == "WIN").to_numpy(), minlength=len(dias))
        n = np.bincount(pos, minlength=len(dias)).astype("float64")
        mats.append((w, n))
    (wa, na), (wb, nb) = mats
    if na.sum() == 0 or nb.sum() == 0:
        return {"n": int(na.sum() + nb.sum()), "wins": int(wa.sum() + wb.sum()), "taxa": math.nan,
                "pvalor": 1.0, "dias": len(dias), "na": int(na.sum()),
                "nb": int(nb.sum())}  # fmt: skip
    idx = _amostras(rng, len(dias))
    obs = wa.sum() / na.sum() - wb.sum() / nb.sum()
    with np.errstate(invalid="ignore", divide="ignore"):  # reamostra sem evento num lado: NaN
        boot = wa[idx].sum(axis=1) / na[idx].sum(axis=1) - wb[idx].sum(axis=1) / nb[idx].sum(axis=1)
    p = (1 + int((boot - obs >= obs).sum())) / (BOOTSTRAP + 1)
    return {"n": int(na.sum() + nb.sum()), "wins": int(wa.sum() + wb.sum()), "taxa": float(obs),
            "pvalor": p, "dias": len(dias), "na": int(na.sum()), "nb": int(nb.sum())}  # fmt: skip


def avaliar_familia(ops: pd.DataFrame, exp: str = EXPIRACAO_PRIMARIA) -> pd.DataFrame:
    """Avalia a família inteira (tamanho fixo; teste sem operações conta com p = 1).

    **Inferência por cluster (dia UTC):** eventos do mesmo dia compartilham o regime de mercado e
    não são amostras independentes. O IC (percentil 95%) e o p-valor vêm de bootstrap que
    reamostra **dias**, com ``BOOTSTRAP`` repetições e semente fixa. Um teste de nível é aprovado
    se n ≥ 300, dias ≥ 30, **limite inferior do IC > ponto de equilíbrio** e sobrevive ao BH
    (q = 0,05) sobre os 32 testes. ``H2|dif`` (a favor − contra o 4h/1D, mesmos dias nos dois
    lados) exige n ≥ 300 em cada lado, dias ≥ 30, diferença positiva e BH. O Wilson (ingênuo,
    supõe eventos independentes) aparece só como descrição."""
    base = ops[ops["exp"] == exp] if len(ops) else ops
    linhas: list[dict[str, object]] = []
    for k, (ativo, grupo) in enumerate(familia()):
        sel = base[base["ativo"] == ativo] if len(base) else base
        rng = np.random.default_rng([SEMENTE_BOOTSTRAP, k])
        if grupo == GRUPO_DIF:
            a = sel[sel["grupo"] == "H2|a_favor"] if len(sel) else sel
            c = sel[sel["grupo"] == "H2|contra"] if len(sel) else sel
            d = _diferenca_cluster(a, c, rng)
            linhas.append(
                {
                    "ativo": ativo, "grupo": grupo, "hipotese": "H2", "n": int(d["n"]),
                    "wins": int(d["wins"]), "taxa": d["taxa"], "wilson_inf": math.nan,
                    "wilson_sup": math.nan, "ic_inf": math.nan, "ic_sup": math.nan,
                    "dias": int(d["dias"]), "pvalor": d["pvalor"],
                    "criterio_ok": bool(
                        d["na"] >= N_MINIMO and d["nb"] >= N_MINIMO
                        and d["dias"] >= DIAS_MINIMOS and d["taxa"] > 0
                    ),
                }
            )  # fmt: skip
            continue
        sub = sel[sel["grupo"] == grupo] if len(sel) else sel
        c = _nivel_cluster(sub, rng)
        w, n = int(c["wins"]), int(c["n"])
        inf, sup = wilson(w, n)
        linhas.append(
            {
                "ativo": ativo, "grupo": grupo, "hipotese": grupo.split("|")[0], "n": n,
                "wins": w, "taxa": c["taxa"], "wilson_inf": inf, "wilson_sup": sup,
                "ic_inf": c["ic_inf"], "ic_sup": c["ic_sup"], "dias": int(c["dias"]),
                "pvalor": c["pvalor"],
                "criterio_ok": bool(
                    n >= N_MINIMO and c["dias"] >= DIAS_MINIMOS and c["ic_inf"] > P_EQ
                ),
            }
        )  # fmt: skip
    r = pd.DataFrame(linhas)
    r["bh"] = benjamini_hochberg(r["pvalor"].tolist(), Q_BH)
    r["aprovado"] = r["criterio_ok"] & r["bh"]
    return r


def _pct(x: float) -> str:
    return "—" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{100 * x:.2f}%"


def relatorio_md(avaliacao: pd.DataFrame, etapa: str, extra: list[str] | None = None) -> str:
    """Relatório honesto: mostra todos os testes e diz claramente quando nada passa."""
    aprov = avaliacao[avaliacao["aprovado"]]
    vazia = int(avaliacao["n"].sum()) == 0
    linhas = [
        f"# Pullback / MTF / consolidação — etapa {etapa}",
        "",
        f"**{LIVRO_AVISO}.** Payout {PAYOUT} (equilíbrio {_pct(P_EQ)}), n ≥ {N_MINIMO}, dias ≥ "
        f"{DIAS_MINIMOS}, IC inferior (bootstrap por dia) > equilíbrio, BH q = {Q_BH} sobre "
        f"{len(avaliacao)} testes. Hash dos parâmetros: "
        f"`{hash_atual()}`.",
        "",
    ]
    if etapa == "exploratoria":
        linhas += [
            "Etapa exploratória: leitura descritiva; **nenhuma aprovação aqui vale como "
            "evidência** (só a confirmatória decide).",
            "",
        ]
    linhas += [
        "| Ativo | Teste | n | Dias | Taxa | IC 95% (por dia) | Wilson ingênuo | p | BH "
        "| Aprovado |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for _, x in avaliacao.iterrows():
        faixa = (
            "—"
            if math.isnan(x["wilson_inf"])
            else f"{_pct(x['wilson_inf'])}–{_pct(x['wilson_sup'])}"
        )
        ic = "—" if math.isnan(x["ic_inf"]) else f"{_pct(x['ic_inf'])}–{_pct(x['ic_sup'])}"
        linhas.append(
            f"| {x['ativo']} | {x['grupo']} | {x['n']} | {x['dias']} | {_pct(x['taxa'])} | {ic} "
            f"| {faixa} "
            f"| {x['pvalor']:.3g} | {'sim' if x['bh'] else 'não'} "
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
            + ", ".join(f"{x['ativo']} {x['grupo']}" for _, x in aprov.iterrows())
            + ". Isto **não** liga nenhum sinal: sem a etapa confirmatória não há validação."
        )
    return "\n".join([*linhas, *(extra or [])]) + "\n"
