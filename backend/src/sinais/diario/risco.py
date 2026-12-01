"""Gestão de risco do dia (horário de Brasília), a partir do diário: stop de perda e de ganho
definidos pelo usuário e alerta "sequência de perdas — pare por hoje". Sem martingale."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from sinais.core.tempo import InstanteMs
from sinais.diario.estatisticas import inicio_do_dia
from sinais.diario.modelos import Operacao, Preferencias
from sinais.operacoes.liquidacao import ResultadoOperacao

R = ResultadoOperacao
_D = 86_400_000


@dataclass(frozen=True, slots=True)
class EstadoRisco:
    dia_inicio: InstanteMs
    operacoes_dia: int
    resultado_dia_centavos: int
    perdas_seguidas: int
    stop_perda_atingido: bool
    stop_ganho_atingido: bool
    pare_por_hoje: bool
    mensagens: list[str]


def estado_risco(ops: Sequence[Operacao], prefs: Preferencias, agora: InstanteMs) -> EstadoRisco:
    inicio = inicio_do_dia(agora)
    hoje = sorted(
        (o for o in ops if inicio <= o.entrada_t < inicio + _D), key=lambda o: (o.entrada_t, o.id)
    )
    resultado = sum(o.lucro_centavos for o in hoje)
    perdas = 0
    for o in reversed(hoje):
        if o.resultado is R.LOSS:
            perdas += 1
        elif o.resultado is R.WIN:
            break
    stop_perda = prefs.stop_perda_centavos is not None and resultado <= -prefs.stop_perda_centavos
    stop_ganho = prefs.stop_ganho_centavos is not None and resultado >= prefs.stop_ganho_centavos
    pare = prefs.max_perdas_seguidas > 0 and perdas >= prefs.max_perdas_seguidas
    mensagens = []
    if stop_perda:
        mensagens.append("Stop de perda do dia atingido. Encerre as operações por hoje.")
    if stop_ganho:
        mensagens.append("Stop de ganho do dia atingido. Proteja o resultado e encerre por hoje.")
    if pare:
        mensagens.append(f"Sequência de {perdas} perdas — pare por hoje.")
    return EstadoRisco(
        inicio, len(hoje), resultado, perdas, stop_perda, stop_ganho, pare or stop_perda, mensagens
    )
