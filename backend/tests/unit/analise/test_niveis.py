from sinais.analise.regioes import Niveis


def test_funde_no_nivel_mais_proximo() -> None:
    n = Niveis(maximo=10, toques_max=10)
    n.adicionar(100.0, tolerancia=0.0, t=0)
    n.adicionar(101.0, tolerancia=0.0, t=1)
    n.adicionar(100.9, tolerancia=0.5, t=2)
    precos = sorted(round(p, 2) for p, _ in n.niveis())
    assert precos == [100.0, 100.95]


def test_toques_limitados() -> None:
    n = Niveis(maximo=10, toques_max=3)
    for t in range(6):
        n.adicionar(100.0, tolerancia=0.1, t=t)
    assert n.niveis() == [(100.0, 3)]


def test_descarta_o_tocado_ha_mais_tempo() -> None:
    n = Niveis(maximo=2, toques_max=10)
    n.adicionar(100.0, tolerancia=0.1, t=0)
    n.adicionar(200.0, tolerancia=0.1, t=1)
    n.adicionar(100.0, tolerancia=0.1, t=2)
    n.adicionar(300.0, tolerancia=0.1, t=3)
    assert sorted(p for p, _ in n.niveis()) == [100.0, 300.0]


def test_tolerancia_de_fusao_e_em_atr_de_1m_por_isso_a_faixa_vive_na_leitura() -> None:
    """Achado do painel: 7 toques em 47.429,54 e em 47.393,79 (≈ 0,8 ATR(1m)). A fusão usa
    ``tolerancia_atr`` (0,5) × ATR de 1m: acima disso os níveis são separados de propósito, e mudar
    isso alteraria as features fs-1 dos modelos congelados. A "faixa de consolidação" (0,5 ATR de
    15m) é calculada na Leitura (``analise.leitura.faixa_de``), sem tocar nas features."""
    atr1 = 1.0
    n = Niveis(maximo=10, toques_max=10)
    n.adicionar(100.0, tolerancia=0.5 * atr1, t=0)
    n.adicionar(100.8, tolerancia=0.5 * atr1, t=1)  # 0,8 ATR: nível novo
    n.adicionar(100.4, tolerancia=0.5 * atr1, t=2)  # 0,4 ATR do primeiro: funde
    assert len(n.niveis()) == 2
