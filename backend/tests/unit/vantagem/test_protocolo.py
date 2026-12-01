from sinais.vantagem.protocolo import Teste, poder, verificar_limiares

CONG = [{"ativo": "ETHUSDT", "exp": "15m", "limiares": {"B": {"5%": 0.1519371, "10%": 0.12}}}]


def test_verificar_limiares() -> None:
    reg = {("ETHUSDT", "15m", "B", "5%"): 0.1519371}
    assert verificar_limiares(CONG, reg) == []
    assert verificar_limiares(CONG, {("ETHUSDT", "15m", "B", "5%"): 0.15194}) != []
    assert verificar_limiares(CONG, {("ETHUSDT", "30m", "B", "2%"): 0.2}) != []
    assert verificar_limiares(CONG, {}) == ["nenhum limiar registrado"]


def test_poder_cresce_com_a_taxa_e_o_prazo() -> None:
    p_eq = 1 / 1.86
    fraco = poder([Teste("t", 0.545, 10.0)], 6, p_eq, simulacoes=400)
    forte = poder([Teste("t", 0.60, 10.0)], 6, p_eq, simulacoes=400)
    longo = poder([Teste("t", 0.57, 10.0)], 12, p_eq, simulacoes=400)
    curto = poder([Teste("t", 0.57, 10.0)], 6, p_eq, simulacoes=400)
    assert fraco["t"] < 0.1 < 0.9 < forte["t"]
    assert longo["t"] > curto["t"]


def test_registro_cobre_exatamente_a_familia_confirmatoria() -> None:
    from sinais.vantagem.protocolo import LIMIARES_REGISTRADOS
    from sinais.vantagem.relatorio import REGISTRADAS

    assert {(a, e, c, n) for e, c, a, n in REGISTRADAS} == set(LIMIARES_REGISTRADOS)
