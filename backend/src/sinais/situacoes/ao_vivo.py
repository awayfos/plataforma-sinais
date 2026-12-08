"""Painel "Situação agora": os eventos dos detectores S1–S8 (``motor.detectar_todas``) na última
janela de 15 min, em itens **descritivos** (nome, para que lado aponta, fundamento) com o
histórico fora da amostra da Fase 6c.

Nada aqui é sinal: nenhuma situação foi aprovada (Fase 6c), então não há COMPRA/VENDA, só
"aponta para alta/baixa", e todo histórico leva o rótulo "Histórico fora da amostra — não
validado". Todo número do fundamento vem do evento.
"""

from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

import pandas as pd

from sinais.api.esquemas import HistoricoSituacao, SituacaoAtiva, SituacoesAgora

ROTULO_HISTORICO = "Histórico fora da amostra — não validado"
AVISO = "Descritivo — não é sinal"
JANELA_ATIVA_MIN = 15  # expiração principal do design do motor de situações
_ARQUIVO = Path(__file__).with_name("historico_6c.json")
_M = 60_000

NOMES = {
    "S1": "Exaustão em extremo novo",
    "S2": "Falso rompimento",
    "S3": "Rompimento com força e reteste",
    "S3b": "Rompimento com força e reteste (4+ toques)",
    "S4": "Reteste após BOS no 5m",
    "S5": "CHoCH após tendência esgotada",
    "S6": "Rejeição repetida na máxima/mínima de 4 h",
    "S6a": "Rejeição nos primeiros toques da máxima/mínima de 4 h",
    "S7": "Divergência no extremo de 15m",
    "S8": "Extremo de lateralização",
}

_TEMPLATES = {
    "S1": "Exaustão no {extremo} novo{ref}: o detector aponta possível reversão",
    "S2": "Falso rompimento do {extremo}{ref}: o preço ultrapassou e fechou de volta",
    "S3": "Rompimento com força e reteste{ref}: o preço retestou o nível rompido",
    "S3b": "Rompimento com força e reteste de nível muito tocado{ref}",
    "S4": "Reteste após rompimento de estrutura (BOS) no 5m{ref}",
    "S5": "Mudança de caráter (CHoCH) após tendência esgotada{ref}",
    "S6": "Rejeição repetida na {maxmin} de 4 h{ref}{toque}",
    "S6a": "Rejeição nos primeiros toques da {maxmin} de 4 h{ref}{toque}",
    "S7": "Divergência no extremo de 15m{ref}",
    "S8": "Extremo de lateralização{ref}",
}


def _preco(x: float) -> str:
    texto = f"{x:,.2f}"
    return texto.replace(",", "\0").replace(".", ",").replace("\0", ".")


@lru_cache(maxsize=1)
def carregar_historico() -> dict[tuple[str, str, str], HistoricoSituacao]:
    dados = json.loads(_ARQUIVO.read_text(encoding="utf-8"))
    return {
        (i["ativo"], i["variacao"], i["espelho"]): HistoricoSituacao(
            rotulo=ROTULO_HISTORICO,
            expiracao=dados["expiracao"],
            n=i["n"],
            taxa=i["taxa"],
            wilson_inf=i["wilson_inf"],
            wilson_sup=i["wilson_sup"],
            ponto_equilibrio=dados["ponto_equilibrio"],
            elegivel=i["elegivel"],
        )
        for i in dados["itens"]
    }


def fundamento(variacao: str, espelho: str, nivel: float | None, ordem_toque: float | None) -> str:
    topo = espelho == "topo"
    ref = f" ({_preco(nivel)})" if nivel is not None else ""
    toque = f" ({int(ordem_toque)}º toque)" if ordem_toque is not None else ""
    return _TEMPLATES[variacao].format(
        extremo="topo" if topo else "fundo",
        maxmin="máxima" if topo else "mínima",
        ref=ref,
        toque=toque,
    )


def _finito(x: object) -> float | None:
    v = float(x)  # type: ignore[arg-type]
    return v if math.isfinite(v) else None


def situacoes_agora(
    simbolo: str, decisao_t: int, eventos: pd.DataFrame, janela_min: int = JANELA_ATIVA_MIN
) -> SituacoesAgora:
    historico = carregar_historico()
    itens: list[SituacaoAtiva] = []
    if not eventos.empty:
        recentes = eventos[
            (eventos["decisao"] <= decisao_t) & (eventos["decisao"] > decisao_t - janela_min * _M)
        ].sort_values(["decisao", "variacao", "espelho"], ascending=[False, True, True])
        for ev in recentes.itertuples(index=False):
            nivel, toque = _finito(ev.nivel), _finito(ev.ordem_toque)
            itens.append(
                SituacaoAtiva(
                    variacao=ev.variacao,
                    nome=NOMES[ev.variacao],
                    aponta_para="alta" if int(ev.direcao) > 0 else "baixa",
                    fundamento=fundamento(ev.variacao, ev.espelho, nivel, toque),
                    decisao_t=int(ev.decisao),
                    ha_min=int((decisao_t - int(ev.decisao)) // _M),
                    nivel=nivel,
                    conflito=bool(ev.conflito),
                    confluencias=int(ev.confluencias),
                    historico=historico.get((simbolo, ev.variacao, ev.espelho)),
                )
            )
    return SituacoesAgora(simbolo=simbolo, t=decisao_t, itens=itens, aviso=AVISO)
