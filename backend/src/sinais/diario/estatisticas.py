"""Estatísticas do diário (puras): taxa com Wilson, lucro nos payouts lançados, equilíbrio,
sequências e recortes por expiração, hora, dia da semana e setup (horário de Brasília).

Taxa = WIN / (WIN + LOSS); empate devolve o valor e SEM_DADO não tem preço: os dois ficam fora
da taxa e são contados à parte.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from sinais.backtest.metricas import wilson
from sinais.core.dominio import ROTULOS_EXPIRACAO
from sinais.core.tempo import InstanteMs
from sinais.corretoras.regras import ponto_equilibrio
from sinais.diario.modelos import FUSO_BRASILIA_MS, Operacao
from sinais.operacoes.liquidacao import ResultadoOperacao

R = ResultadoOperacao
_H = 3_600_000
_D = 86_400_000
DIAS = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")


@dataclass(frozen=True, slots=True)
class Grupo:
    chave: str
    n: int
    win: int
    loss: int
    taxa: float | None
    wilson_inf: float | None
    wilson_sup: float | None
    lucro_centavos: int


@dataclass(frozen=True, slots=True)
class Resumo:
    n: int  # liquidadas com dado (WIN + LOSS + EMPATE)
    win: int
    loss: int
    empate: int
    sem_dado: int
    pendentes: int
    taxa: float | None
    wilson_inf: float | None
    wilson_sup: float | None
    lucro_centavos: int
    apostado_centavos: int
    payout_medio: float | None
    equilibrio: float | None
    acima_do_equilibrio: bool | None  # Wilson inferior > equilíbrio (None sem decididas)
    maior_seq_win: int
    maior_seq_loss: int
    seq_atual: int  # > 0 vitórias seguidas, < 0 derrotas seguidas
    por_expiracao: list[Grupo]
    por_hora: list[Grupo]
    por_dia_semana: list[Grupo]
    por_setup: list[Grupo]


def local_ms(t: InstanteMs) -> int:
    return t + FUSO_BRASILIA_MS


def hora_local(t: InstanteMs) -> int:
    return (local_ms(t) % _D) // _H


def dia_semana(t: InstanteMs) -> int:
    """0 = segunda (a época Unix foi numa quinta)."""
    return (local_ms(t) // _D + 3) % 7


def inicio_do_dia(t: InstanteMs) -> InstanteMs:
    return t - local_ms(t) % _D


def inicio_da_semana(t: InstanteMs) -> InstanteMs:
    return inicio_do_dia(t) - dia_semana(t) * _D


def _taxa(win: int, loss: int) -> tuple[float | None, float | None, float | None]:
    if win + loss == 0:
        return None, None, None
    inf, sup = wilson(win, win + loss)
    return win / (win + loss), inf, sup


def _grupos(ops: Sequence[Operacao], chave: Callable[[Operacao], str]) -> list[Grupo]:
    por: dict[str, list[Operacao]] = {}
    for o in ops:
        por.setdefault(chave(o), []).append(o)
    saida = []
    for k in sorted(por):
        lista = por[k]
        w = sum(1 for o in lista if o.resultado is R.WIN)
        lo = sum(1 for o in lista if o.resultado is R.LOSS)
        taxa, inf, sup = _taxa(w, lo)
        n = sum(1 for o in lista if o.resultado in (R.WIN, R.LOSS, R.EMPATE))
        saida.append(Grupo(k, n, w, lo, taxa, inf, sup, sum(o.lucro_centavos for o in lista)))
    return saida


def resumir(ops: Sequence[Operacao]) -> Resumo:
    ordem = sorted(ops, key=lambda o: (o.entrada_t, o.id))
    rs = [o.resultado for o in ordem]
    win, loss = rs.count(R.WIN), rs.count(R.LOSS)
    taxa, inf, sup = _taxa(win, loss)
    decididas = [o for o in ordem if o.resultado in (R.WIN, R.LOSS)]
    # Equilíbrio pelo payout médio ponderado pelo valor de cada operação (sem valor: média simples).
    apostado = sum(o.valor_centavos for o in decididas)
    if not decididas:
        payout = None
    elif apostado > 0:
        payout = sum(o.payout * o.valor_centavos for o in decididas) / apostado
    else:
        payout = sum(o.payout for o in decididas) / len(decididas)
    equilibrio = ponto_equilibrio(payout) if payout else None
    maior_w = maior_l = atual = 0
    for o in decididas:
        if o.resultado is R.WIN:
            atual = atual + 1 if atual > 0 else 1
        else:
            atual = atual - 1 if atual < 0 else -1
        maior_w, maior_l = max(maior_w, atual), max(maior_l, -atual)
    liquidadas = [o for o in ordem if o.resultado in (R.WIN, R.LOSS, R.EMPATE)]
    return Resumo(
        n=len(liquidadas),
        win=win,
        loss=loss,
        empate=rs.count(R.EMPATE),
        sem_dado=rs.count(R.SEM_DADO),
        pendentes=rs.count(None),
        taxa=taxa,
        wilson_inf=inf,
        wilson_sup=sup,
        lucro_centavos=sum(o.lucro_centavos for o in ordem),
        apostado_centavos=sum(o.valor_centavos for o in liquidadas),
        payout_medio=payout,
        equilibrio=equilibrio,
        acima_do_equilibrio=None if inf is None or equilibrio is None else inf > equilibrio,
        maior_seq_win=maior_w,
        maior_seq_loss=maior_l,
        seq_atual=atual,
        por_expiracao=_grupos(ordem, lambda o: ROTULOS_EXPIRACAO[o.expiracao]),
        por_hora=_grupos(ordem, lambda o: f"{hora_local(o.entrada_t):02d}"),
        por_dia_semana=_grupos(ordem, lambda o: DIAS[dia_semana(o.entrada_t)]),
        por_setup=_grupos(ordem, lambda o: o.setup.strip() or "(sem setup)"),
    )


@dataclass(frozen=True, slots=True)
class RelatorioSemanal:
    inicio: InstanteMs
    fim: InstanteMs
    resumo: Resumo
    anterior: Resumo


def relatorio_semanal(ops: Sequence[Operacao], agora: InstanteMs) -> RelatorioSemanal:
    """ "Seu acerto real nesta semana": semana de segunda 00:00 (Brasília) até agora, e a
    semana anterior inteira para comparar."""
    inicio = inicio_da_semana(agora)
    fim = inicio + 7 * _D
    semana = [o for o in ops if inicio <= o.entrada_t < fim]
    anterior = [o for o in ops if inicio - 7 * _D <= o.entrada_t < inicio]
    return RelatorioSemanal(inicio, fim, resumir(semana), resumir(anterior))
