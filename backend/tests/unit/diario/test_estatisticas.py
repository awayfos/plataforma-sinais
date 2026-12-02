import pytest

from sinais.backtest.metricas import wilson
from sinais.core.dominio import Expiracao
from sinais.diario.estatisticas import relatorio_semanal, resumir
from sinais.diario.modelos import Preferencias
from sinais.diario.risco import estado_risco

from .apoio import SEG_12H, D, H, R, op


def test_resumo_com_wilson_lucro_equilibrio_e_sequencias() -> None:
    ops = [op(0, R.WIN), op(1, R.WIN), op(2, R.LOSS), op(3, R.EMPATE), op(4, R.LOSS),
           op(5, R.LOSS), op(6, R.SEM_DADO), op(7, None)]  # fmt: skip
    ops = [o.__class__(**{**{f: getattr(o, f) for f in o.__slots__}, "entrada_t": SEG_12H + i})
           for i, o in enumerate(ops)]  # fmt: skip
    r = resumir(ops)
    assert (r.win, r.loss, r.empate, r.sem_dado, r.pendentes) == (2, 3, 1, 1, 1)
    assert r.taxa == pytest.approx(0.4)
    assert (r.wilson_inf, r.wilson_sup) == pytest.approx(wilson(2, 5))
    assert r.lucro_centavos == 2 * 860 - 3 * 1000
    assert r.payout_medio == pytest.approx(0.86)
    assert r.equilibrio == pytest.approx(1 / 1.86)
    assert r.acima_do_equilibrio is False
    assert (r.maior_seq_win, r.maior_seq_loss, r.seq_atual) == (2, 3, -3)  # empate não quebra


def test_grupos_por_expiracao_hora_dia_e_setup_em_brasilia() -> None:
    ops = [
        op(0, R.WIN, expiracao=Expiracao.M1, setup="rompimento"),
        op(1, R.LOSS, t=SEG_12H + D + 2 * H, setup="rompimento"),
        op(2, R.WIN, t=SEG_12H + 13 * H),  # terça 01:00 em Brasília
    ]
    r = resumir(ops)
    assert {g.chave: (g.win, g.loss) for g in r.por_expiracao} == {"1m": (1, 0), "5m": (1, 1)}
    assert {g.chave: g.n for g in r.por_hora} == {"12": 1, "14": 1, "01": 1}
    assert {g.chave: g.n for g in r.por_dia_semana} == {"segunda": 1, "terça": 2}
    assert {g.chave: g.n for g in r.por_setup} == {"rompimento": 2, "(sem setup)": 1}


def test_relatorio_semanal_comeca_segunda_00h_de_brasilia() -> None:
    semana = [op(0, R.WIN, t=SEG_12H), op(1, R.LOSS, t=SEG_12H + 2 * D)]
    anterior = [op(2, R.WIN, t=SEG_12H - 13 * H)]  # domingo 23:00 em Brasília
    rel = relatorio_semanal(semana + anterior, agora=SEG_12H + 3 * D)
    assert rel.inicio == SEG_12H - 12 * H + 0 and rel.fim == rel.inicio + 7 * D
    assert rel.resumo.win == 1 and rel.resumo.loss == 1
    assert rel.anterior.win == 1 and rel.anterior.loss == 0


def test_risco_stop_de_perda_ganho_e_sequencia_de_perdas() -> None:
    prefs = Preferencias(stop_perda_centavos=2500, stop_ganho_centavos=5000, max_perdas_seguidas=3)
    hoje = [op(0, R.WIN, t=SEG_12H), op(1, R.LOSS, t=SEG_12H + 1),
            op(2, R.LOSS, t=SEG_12H + 2), op(3, R.LOSS, t=SEG_12H + 3)]  # fmt: skip
    ontem = [op(4, R.LOSS, t=SEG_12H - D)]
    e = estado_risco(hoje + ontem, prefs, agora=SEG_12H + H)
    assert e.resultado_dia_centavos == 860 - 3000 and e.operacoes_dia == 4
    assert e.perdas_seguidas == 3 and e.pare_por_hoje
    assert not e.stop_perda_atingido  # -21,40 > -25,00
    e2 = estado_risco([*hoje, op(5, R.LOSS, t=SEG_12H + 4)], prefs, agora=SEG_12H + H)
    assert e2.stop_perda_atingido and any("stop" in m.lower() for m in e2.mensagens)
    ganho = [op(i, R.WIN, t=SEG_12H + i) for i in range(6)]
    e3 = estado_risco(ganho, prefs, agora=SEG_12H + H)
    assert e3.stop_ganho_atingido and not e3.pare_por_hoje
    assert estado_risco([], Preferencias(), agora=SEG_12H).mensagens == []
