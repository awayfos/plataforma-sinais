"""Candidatas T1/T2/T3 da Fase 6d como estratégias **só de sombra** no motor de sinais ao vivo.

- T1: ETH 15m, configuração B, nível 5%; T2: ETH 15m, B, 10%; T3: ETH 30m, B, 2%
  (``protocolo.LIMIARES_REGISTRADOS`` guarda o modelo-canário congelado de 2026-11).
- O vetor de features ao vivo (``vetor_vivo``) usa as MESMAS funções da pesquisa (``fs-1``
  ``montar_snapshot``, microestrutura de 1 s, ``fs-3`` com as fontes disponíveis até a decisão e as
  duas colunas da janela). ``tests/unit/vantagem/test_vivo.py`` prova a paridade (vetor ao vivo ==
  vetor da pesquisa numa janela gravada). Sem 1 s ou derivativos ao vivo a estratégia **não emite**
  (nunca preenche com NaN: seria uma entrada diferente da pesquisada).
- O modelo é treinado fora, no GitHub Actions (``--exportar-modelo`` de ``vantagem.executar``) e
  guardado no registro (``Registro``); os limiares dos níveis são os quantis da pontuação no mês de
  calibração do PRÓPRIO modelo exportado (mesma regra da pesquisa), gravados no artefato.
- Nome da estratégia leva o estado da paridade: ``vantagem:T1:paridade-AAAA-MM-DD`` (data em que o
  artefato foi verificado) ou ``vantagem:T1:paridade-nao-verificada``. Liquidação: regras §9b.1 já
  usadas pelo liquidador. Visibilidade: só admin (sombra).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Protocol

import numpy as np
import pandas as pd

from sinais.analise.indicadores import atr as calcular_atr
from sinais.analise.quadro import para_quadro
from sinais.core.dominio import ROTULOS_EXPIRACAO, Direcao, Expiracao
from sinais.corretoras.regras import EXNOVA, RegraVencimento
from sinais.dados.modelos import Candle
from sinais.features.fs2 import combinar_fs2
from sinais.features.fs3 import (
    FontesDerivativos,
    disponibilidade,
    montar_fs3,
    tem_linha_metrics,
)
from sinais.features.microestrutura import agregar_segundos, features_microestrutura
from sinais.features.snapshot import JANELA_AO_VIVO_1M, montar_snapshot
from sinais.logs import obter_logger
from sinais.modelos.registro import Registro
from sinais.operacoes.estrategias import Candidato
from sinais.vantagem.janelas import MINUTO_MS, linhas_janela

_log = obter_logger(__name__)
VERSAO_ARTEFATO = "vantagem-vivo"
ATIVO = "ETHUSDT"
NIVEL_NUM = {"5%": 0.95, "10%": 0.9, "2%": 0.98}


@dataclass(frozen=True, slots=True)
class ConfigT:
    nome: str
    expiracao: Expiracao
    nivel: str


CONFIGURACOES = (
    ConfigT("T1", Expiracao.M15, "5%"),
    ConfigT("T2", Expiracao.M15, "10%"),
    ConfigT("T3", Expiracao.M30, "2%"),
)


def vetor_vivo(
    df_1m: pd.DataFrame,
    df_1s: pd.DataFrame,
    fontes: FontesDerivativos,
    regra: RegraVencimento,
    nomes_fs2: Sequence[str],
    nomes_fs3: Sequence[str],
) -> np.ndarray | None:
    """Vetor B (fs-2 + fs-3 + janela) da última decisão de ``df_1m`` (candles de 1m **fechados**),
    ou ``None`` se a decisão está fora da janela de entrada da expiração ou faltam colunas."""
    janela = df_1m.iloc[-JANELA_AO_VIVO_1M:]
    decisao = int(janela.index[-1]) + MINUTO_MS
    linhas = linhas_janela(np.array([decisao], dtype="int64"), regra)
    if linhas.empty:
        return None
    snap = combinar_fs2(montar_snapshot(janela), features_microestrutura(agregar_segundos(df_1s)))
    fs3 = montar_fs3(janela, disponibilidade(fontes, decisao))
    if not set(nomes_fs2) <= set(snap.columns) or not set(nomes_fs3) <= set(fs3.columns):
        return None
    fs2 = snap[list(nomes_fs2)].iloc[-1].to_numpy(dtype="float32")
    f3 = fs3[list(nomes_fs3)].iloc[-1].to_numpy(dtype="float32")
    return jan_e_vetor(janela, regra, int(linhas["min_restantes"].iloc[0]), fs2, f3)


def jan_e_vetor(
    janela: pd.DataFrame,
    regra: RegraVencimento,
    min_restantes: int,
    fs2: np.ndarray,
    fs3: np.ndarray,
) -> np.ndarray | None:
    """Colunas da janela como em ``avaliacao.preparar_linhas``: minutos restantes e retorno desde
    o início da janela em ATR(1m)."""
    g = regra.grade_ms // MINUTO_MS
    c = janela["c"].to_numpy(dtype="float64")
    pos = len(c) - 1
    inicio = pos - (g - min_restantes)
    if inicio < 0:
        return None
    a = float(calcular_atr(janela).to_numpy()[pos])
    ret = (c[pos] - c[inicio]) / a if a > 0 else float("nan")
    return np.concatenate([fs2, fs3, np.array([min_restantes, ret], dtype="float32")]).astype(
        "float32"
    )


type DadosVivos = (
    tuple[pd.DataFrame, FontesDerivativos] | tuple[pd.DataFrame, FontesDerivativos, pd.DataFrame]
)


class ProvedorFontes(Protocol):
    """Fonte ao vivo do 1 s e dos derivativos (``fontes_vivas.ProvedorFontesBanco``). O terceiro
    item, se vier, é a janela de 1m COM o aquecimento de ``JANELA_AO_VIVO_1M`` (18 000 min) que o
    ``fs-1`` precisa para igualar a pesquisa; sem ele vale a ``velas`` do motor (só em testes)."""

    def obter(self, simbolo: str, velas: Sequence[Candle]) -> DadosVivos | None: ...


def nomes_exigidos(nomes_fs2: Sequence[str], nomes_fs3: Sequence[str]) -> list[str]:
    """Nome de cada entrada do vetor (fs-2, fs-3, janela) que a decisão exige estar presente: as
    das fontes ao vivo (microestrutura de 1 s e todo o ``fs-3``) e as duas da janela. As do
    ``fs-1`` vêm só das velas de 1m (com o aquecimento de 18 000 min, como na pesquisa) e podem
    ser NaN por definição (ex.: ``pa_correcao`` sem correção), como no treino."""
    todos = [*nomes_fs2, *nomes_fs3, "min_restantes", "ret_janela"]
    obrigatorio = [n.startswith("mic_") or n in nomes_fs3 or n in _JANELA for n in todos]
    return [n if o else "" for n, o in zip(todos, obrigatorio, strict=True)]


_JANELA = ("min_restantes", "ret_janela")


def faltando(x: np.ndarray, nomes: Sequence[str]) -> list[str]:
    """Nomes exigidos (os não vazios) cuja entrada do vetor não é um número finito."""
    return [n for n, v in zip(nomes, x, strict=True) if n and not np.isfinite(v)]


def nome_estrategia(cfg: ConfigT, meta: dict[str, Any]) -> str:
    data = meta.get("paridade_verificada_em")
    return f"vantagem:{cfg.nome}:" + (f"paridade-{data}" if data else "paridade-nao-verificada")


def rotulo_exibicao(nome: str) -> str:
    """Texto do painel admin para a estratégia."""
    _, cfg, estado = nome.split(":")
    if estado == "paridade-nao-verificada":
        return f"{cfg} — sombra — paridade NÃO verificada"
    return f"{cfg} — sombra — paridade verificada em {estado.removeprefix('paridade-')}"


class EstrategiaVantagem:
    """T1/T2/T3, só sombra. Emite no máximo um candidato por configuração e só com artefato do
    registro, fontes ao vivo e o vetor completo."""

    nome = "vantagem"
    so_sombra = True

    def __init__(
        self,
        registro: Registro | None,
        fontes: ProvedorFontes | None,
        configuracoes: Sequence[ConfigT] = CONFIGURACOES,
    ) -> None:
        self._registro, self._fontes, self._cfgs = registro, fontes, tuple(configuracoes)
        self._artefatos: dict[str, dict[str, Any] | None] = {}

    def _artefato(self, expiracao: Expiracao) -> dict[str, Any] | None:
        rotulo = ROTULOS_EXPIRACAO[expiracao]
        if rotulo not in self._artefatos:
            try:
                art = (
                    None
                    if self._registro is None
                    else self._registro.carregar(ATIVO, rotulo, VERSAO_ARTEFATO)
                )
            except (FileNotFoundError, OSError):
                art = None
            self._artefatos[rotulo] = art
        return self._artefatos[rotulo]

    def avaliar(self, simbolo: str, velas: Sequence[Candle]) -> list[Candidato]:
        if simbolo != ATIVO or self._fontes is None or not velas:
            return []
        dados = self._fontes.obter(simbolo, velas)
        if dados is None:
            return []
        df_1s, fontes = dados[0], dados[1]
        df_1m = para_quadro(list(velas)) if len(dados) == 2 else dados[2]
        decisao = int(df_1m.index[-1]) + MINUTO_MS
        saida: list[Candidato] = []
        vetores: dict[Expiracao, np.ndarray | None] = {}  # T1 e T2 dividem o vetor do 15m
        for cfg in self._cfgs:
            art = self._artefato(cfg.expiracao)
            if art is None:
                continue
            if cfg.expiracao not in vetores:
                vetores[cfg.expiracao] = vetor_vivo(
                    df_1m,
                    df_1s,
                    fontes,
                    EXNOVA.regras[cfg.expiracao],
                    art["nomes_fs2"],
                    art["nomes_fs3"],
                )
            x = vetores[cfg.expiracao]
            limiar = art["limiares"].get(cfg.nivel)
            if x is None or limiar is None:
                continue
            ausentes = faltando(x, nomes_exigidos(art["nomes_fs2"], art["nomes_fs3"]))
            if ausentes or not tem_linha_metrics(fontes, decisao):
                _log.warning(
                    "vantagem.dados_incompletos",
                    extra={
                        "campos": {
                            "estrategia": cfg.nome,
                            "decisao": decisao,
                            "motivo": "dados incompletos",
                            "ausentes": ausentes[:8],
                            "n_ausentes": len(ausentes),
                            "linha_metrics": tem_linha_metrics(fontes, decisao),
                        }
                    },
                )
                continue
            p = float(art["modelo"].predict_proba(x.reshape(1, -1))[0, 1])
            if abs(p - 0.5) >= limiar and p != 0.5:
                saida.append(
                    Candidato(
                        nome_estrategia(cfg, art["meta"]),
                        simbolo,
                        cfg.expiracao,
                        Direcao.COMPRA if p > 0.5 else Direcao.VENDA,
                    )
                )
        return saida


def treinar_artefato(
    dados: Any, regra: RegraVencimento, dobra: Any, nomes_fs2: list[str], nomes_fs3: list[str]
) -> dict[str, Any]:
    """Treina o primário B na dobra (treino 6 meses, calibração 1) e calcula os limiares dos níveis
    como quantis da pontuação |p − 0,5| no mês de calibração: a regra da pesquisa. Sem teste."""
    from sinais.vantagem.avaliacao import (
        _mascaras,
        _prob,
        _treinar,
        _x,
        preparar_linhas,
    )

    linhas = preparar_linhas(dados, regra)
    q = linhas.q
    g = regra.grade_ms // MINUTO_MS
    passo = 2 if g <= 15 else 4
    sub = ((q["min_restantes"].to_numpy() + q["slot_idx"].to_numpy()) % passo) == 0
    m = _mascaras(q, dobra, sub)
    itr, ica = np.flatnonzero(m["treino"]), np.flatnonzero(m["calib"])
    y = q["alvo"].to_numpy()[itr].astype("int64")
    modelo = _treinar(_x(dados, linhas, itr, True), y)
    pontos = np.abs(_prob(modelo, _x(dados, linhas, ica, True)) - 0.5)
    limiares = {n: float(np.quantile(pontos, qq)) for n, qq in NIVEL_NUM.items()}
    return {
        "modelo": modelo,
        "nomes_fs2": list(nomes_fs2),
        "nomes_fs3": list(nomes_fs3),
        "limiares": limiares,
        "meta": {
            "ativo": dados.ativo,
            "linhas_treino": int(len(itr)),
            "linhas_calibracao": int(len(ica)),
            "treino": list(dobra.treino),
            "calibracao": list(dobra.calibracao),
            "feature_set": "fs-2+fs-3+janela",
            "paridade_verificada_em": None,
        },
    }
