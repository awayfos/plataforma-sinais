"""Gera as figuras didáticas das aulas (``conteudo/figuras/*.json``) de forma determinística.

Todas são séries **ilustrativas** (desenhadas para ensinar um conceito, com o selo
"Ilustrativo" na tela). Onde a aula explica um detector da plataforma, a anotação sai do
próprio detector: os pivôs, BOS e CHoCH de ``fig-estrutura-bos-choch`` vêm de
``sinais.analise.estrutura`` com o mesmo ``k = 3`` do painel.

Uso: ``python -m sinais.aprender.gerar_figuras`` (reescreve a pasta; o teste confere que o
resultado é idêntico ao que está no repositório).
"""

from __future__ import annotations

import json
import random
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from sinais.aprender.conteudo import PASTA_PADRAO

type Vela = list[float] | None


def _r(x: float) -> float:
    return round(x, 2)


def caminho(
    inicio: float,
    segmentos: Sequence[tuple[int, float]],
    semente: int,
    ruido: float = 0.35,
    pavio: float = 0.45,
    volume: float = 100.0,
) -> list[Vela]:
    """Candles que seguem ``segmentos`` = [(n candles, variação total do fechamento)]."""
    aleatorio = random.Random(semente)  # noqa: S311 - figura reproduzível, não é segurança
    velas: list[Vela] = []
    c = inicio
    for n, variacao in segmentos:
        passo = variacao / n
        for _ in range(n):
            o = c
            c = o + passo + aleatorio.uniform(-ruido, ruido)
            h = max(o, c) + abs(aleatorio.gauss(0, pavio))
            lo = min(o, c) - abs(aleatorio.gauss(0, pavio))
            v = volume * aleatorio.uniform(0.7, 1.3)
            velas.append([_r(o), _r(h), _r(lo), _r(c), _r(v)])
    return velas


def vela(o: float, h: float, lo: float, c: float, v: float = 100) -> Vela:
    return [_r(o), _r(h), _r(lo), _r(c), _r(v)]


def rsi_wilder(fech: Sequence[float], n: int = 14) -> list[float | None]:
    """Igual a ``rsi`` de ``frontend/src/lib/indicadores.ts`` (o painel que a figura desenha)."""
    saida: list[float | None] = [None] * len(fech)
    if len(fech) <= n:
        return saida
    ganho = sum(max(fech[i] - fech[i - 1], 0) for i in range(1, n + 1)) / n
    perda = sum(max(fech[i - 1] - fech[i], 0) for i in range(1, n + 1)) / n

    def valor(g: float, p: float) -> float:
        if p == 0:
            return 50.0 if g == 0 else 100.0
        return 100 - 100 / (1 + g / p)

    saida[n] = valor(ganho, perda)
    for i in range(n + 1, len(fech)):
        d = fech[i] - fech[i - 1]
        ganho = (ganho * (n - 1) + max(d, 0)) / n
        perda = (perda * (n - 1) + max(-d, 0)) / n
        saida[i] = valor(ganho, perda)
    return saida


def _fig(
    id_: str,
    titulo: str,
    legenda: str,
    candles: list[Vela],
    anotacoes: list[dict[str, Any]],
    **x: Any,
) -> dict[str, Any]:
    return {
        "id": id_,
        "titulo": titulo,
        "legenda": legenda,
        "origem": "ilustrativo",
        "candles": candles,
        "anotacoes": anotacoes,
        **x,
    }


def _fech(velas: Sequence[Vela], i: int) -> float:
    v = velas[i]
    assert v is not None  # noqa: S101 - só em índices com candle
    return v[3]


def _maxima(velas: Sequence[Vela], i: int) -> float:
    v = velas[i]
    assert v is not None  # noqa: S101 - só em índices com candle
    return v[1]


# --------------------------------------------------------------------- figuras
def operacao_binaria() -> dict[str, Any]:
    velas = caminho(100, [(14, -1.5), (16, 4.0)], semente=11)
    entrada = _fech(velas, 13)
    return _fig(
        "fig-operacao-binaria",
        "Uma operação de COMPRA de 15 minutos",
        "A entrada vale o preço do instante da compra; no vencimento só importa se o preço "
        "está acima (WIN), abaixo (LOSS) ou igual (empate, valor devolvido).",
        velas,
        [
            {"tipo": "linha", "preco": entrada, "rotulo": "Preço de entrada", "tracejada": True},
            {"tipo": "vertical", "i": 13, "rotulo": "Compra"},
            {"tipo": "vertical", "i": 28, "rotulo": "Vencimento (15 min)"},
            {"tipo": "seta", "i": 13, "direcao": "cima", "rotulo": "COMPRA", "cor": "alta"},
            {
                "tipo": "rotulo",
                "i": 28,
                "preco": _fech(velas, 28) + 1.2,
                "texto": "Acima da entrada: WIN",
                "cor": "alta",
            },
        ],
    )


def anatomia_candle() -> dict[str, Any]:
    velas: list[Vela] = [
        None,
        vela(100, 106, 98, 104.5),
        None,
        None,
        vela(104.5, 106.5, 99, 100.5),
        None,
    ]
    return _fig(
        "fig-anatomia-candle",
        "Anatomia de um candle de alta e de um de baixa",
        "Corpo = abertura até fechamento; pavios = máxima e mínima do período. Verde: fechou "
        "acima da abertura. Vermelho: fechou abaixo.",
        velas,
        [
            {"tipo": "rotulo", "i": 1, "preco": 106.6, "texto": "Máxima"},
            {"tipo": "rotulo", "i": 1, "preco": 104.5, "texto": "Fechamento", "cor": "alta"},
            {"tipo": "rotulo", "i": 1, "preco": 100, "texto": "Abertura", "cor": "alta"},
            {"tipo": "rotulo", "i": 1, "preco": 97.4, "texto": "Mínima"},
            {"tipo": "rotulo", "i": 4, "preco": 107.1, "texto": "Pavio superior"},
            {"tipo": "rotulo", "i": 4, "preco": 104.5, "texto": "Abertura", "cor": "baixa"},
            {"tipo": "rotulo", "i": 4, "preco": 100.5, "texto": "Fechamento", "cor": "baixa"},
            {"tipo": "rotulo", "i": 4, "preco": 98.4, "texto": "Pavio inferior"},
        ],
    )


def padroes_candle() -> dict[str, Any]:
    velas: list[Vela] = [
        vela(106, 106.5, 103.8, 104),
        vela(104, 104.3, 101.7, 102),
        vela(102, 102.4, 95.5, 101.6),  # martelo
        None,
        vela(98, 100.2, 97.8, 100),
        vela(100, 102.2, 99.8, 102),
        vela(102, 108, 101.7, 102.4),  # estrela cadente
        None,
        vela(103, 103.3, 100.6, 101),
        vela(100.6, 104.2, 100.3, 103.9),  # engolfo de alta
        None,
        vela(101, 103.5, 98.5, 101.05),  # doji
        None,
        vela(98.5, 104.5, 98.5, 104.5),  # marubozu
    ]
    return _fig(
        "fig-padroes-candle",
        "Cinco padrões de candle",
        "Martelo, estrela cadente, engolfo de alta, doji e marubozu. O padrão sozinho não "
        "decide nada: o contexto (região, tendência, volume) é que dá sentido a ele.",
        velas,
        [
            {"tipo": "rotulo", "i": 2, "preco": 94.4, "texto": "Martelo"},
            {"tipo": "rotulo", "i": 6, "preco": 109.1, "texto": "Estrela cadente"},
            {"tipo": "rotulo", "i": 9, "preco": 105.3, "texto": "Engolfo de alta"},
            {"tipo": "rotulo", "i": 11, "preco": 104.6, "texto": "Doji"},
            {"tipo": "rotulo", "i": 13, "preco": 105.6, "texto": "Marubozu"},
        ],
    )


def suporte_resistencia() -> dict[str, Any]:
    segs = [(8, 9), (7, -8), (8, 8.5), (7, -8.6), (8, 8.8), (7, -8.4), (6, 5)]
    velas = caminho(100.5, segs, semente=5, ruido=0.25, pavio=0.3)
    return _fig(
        "fig-suporte-resistencia",
        "Faixa com resistência e suporte tocados três vezes",
        "Cada toque é um pivô que parou o preço perto do mesmo nível. A plataforma funde "
        "pivôs a até 0,5 ATR num só nível e conta os toques.",
        velas,
        [
            {
                "tipo": "zona",
                "de": 108.8,
                "ate": 110.2,
                "rotulo": "Resistência · 3 toques",
                "cor": "baixa",
            },
            {
                "tipo": "zona",
                "de": 99.6,
                "ate": 101.0,
                "rotulo": "Suporte · 3 toques",
                "cor": "alta",
            },
            {"tipo": "pivo", "i": 7, "lado": "topo", "texto": "1"},
            {"tipo": "pivo", "i": 22, "lado": "topo", "texto": "2"},
            {"tipo": "pivo", "i": 37, "lado": "topo", "texto": "3"},
            {"tipo": "pivo", "i": 14, "lado": "fundo", "texto": "1"},
            {"tipo": "pivo", "i": 29, "lado": "fundo", "texto": "2"},
            {"tipo": "pivo", "i": 44, "lado": "fundo", "texto": "3"},
        ],
    )


def janela_15m() -> dict[str, Any]:
    velas = caminho(100, [(17, 2)], semente=21, ruido=0.4)
    return _fig(
        "fig-janela-15m",
        "Vencimento de 15 minutos na Exnova (alinhado ao relógio)",
        "Os vencimentos ficam em :00, :15, :30 e :45. Para vencer às 00:45 a compra precisa "
        "ser feita até 00:40; depois disso a mesma compra já vence às 01:00.",
        velas,
        [
            {"tipo": "vertical", "i": 0, "rotulo": "00:30"},
            {"tipo": "vertical", "i": 10, "rotulo": "00:40 · fim da compra", "cor": "alerta"},
            {"tipo": "vertical", "i": 15, "rotulo": "00:45 · vencimento", "cor": "ouro"},
        ],
    )


def painel_regioes() -> dict[str, Any]:
    velas = caminho(100, [(10, 6), (8, -3), (12, 5.2)], semente=8, ruido=0.25)
    c = _fech(velas, len(velas) - 1)
    return _fig(
        "fig-painel-regioes",
        "O que o painel quer dizer com 'a 0,4 ATR de uma resistência'",
        "O ATR é o tamanho médio do candle. 0,4 ATR é menos da metade de um candle típico: "
        "o preço está colado na região.",
        velas,
        [
            {
                "tipo": "linha",
                "preco": _r(c + 0.6),
                "rotulo": "Resistência · 5 toques",
                "cor": "baixa",
            },
            {"tipo": "linha", "preco": 101.2, "rotulo": "Suporte · 2 toques", "cor": "alta"},
            {
                "tipo": "segmento",
                "i1": len(velas) - 1,
                "p1": c,
                "i2": len(velas) - 1,
                "p2": _r(c + 0.6),
                "rotulo": "0,4 ATR",
            },
        ],
    )


def estrutura_bos_choch() -> dict[str, Any]:
    import pandas as pd

    from sinais.analise.estrutura import estrutura, pivos

    segs = [(6, 5), (4, -2.5), (6, 6), (4, -3), (6, 6), (4, -3), (5, 3), (6, -9), (4, 3), (6, -6)]
    velas = caminho(100, segs, semente=3, ruido=0.2, pavio=0.25)
    df = pd.DataFrame([v for v in velas if v is not None], columns=["o", "h", "l", "c", "v"])
    k = 3
    p = pivos(df, k)
    e = estrutura(df, k)
    anot: list[dict[str, Any]] = []
    for conf in range(len(df)):
        if p["topo"].iat[conf] == p["topo"].iat[conf]:
            rot = int(e["rotulo_topo"].iat[conf])
            anot.append(
                {
                    "tipo": "pivo",
                    "i": conf - k,
                    "lado": "topo",
                    "texto": {1: "HH", -1: "LH"}.get(rot, "T"),
                }
            )
        if p["fundo"].iat[conf] == p["fundo"].iat[conf]:
            rot = int(e["rotulo_fundo"].iat[conf])
            anot.append(
                {
                    "tipo": "pivo",
                    "i": conf - k,
                    "lado": "fundo",
                    "texto": {1: "HL", -1: "LL"}.get(rot, "F"),
                }
            )
    for i in range(1, len(df)):
        for coluna, texto in (("bos", "BOS"), ("choch", "CHoCH")):
            sentido = int(e[coluna].iat[i])
            if sentido == 0:
                continue
            nivel = float(e["ultimo_topo"].iat[i] if sentido > 0 else e["ultimo_fundo"].iat[i])
            alvo = "h" if sentido > 0 else "l"
            origem = max(j for j in range(i) if abs(float(df[alvo].iat[j]) - nivel) < 1e-9)
            anot.append(
                {
                    "tipo": "quebra",
                    "i_pivo": origem,
                    "i_rompe": i,
                    "preco": _r(nivel),
                    "texto": texto,
                    "cor": "alta" if sentido > 0 else "baixa",
                }
            )
    return _fig(
        "fig-estrutura-bos-choch",
        "Topos e fundos, BOS e CHoCH marcados pelo detector da plataforma",
        "Pivôs com k = 3 (só confirmados 3 candles depois). BOS: fechamento rompe o último "
        "pivô a favor da tendência. CHoCH: rompe contra ela, o primeiro aviso de virada.",
        velas,
        anot,
    )


def tendencia_medias() -> dict[str, Any]:
    velas = caminho(100, [(30, 12), (25, 0.5), (15, -5)], semente=13, ruido=0.45)
    return _fig(
        "fig-tendencia-medias",
        "Médias móveis EMA 9 e EMA 21 numa alta, numa lateral e no início de uma queda",
        "Na alta a EMA 9 fica acima da 21 e as duas sobem. Na lateral elas se cruzam várias "
        "vezes (sinais falsos). A ordem das médias descreve; não prevê.",
        velas,
        [
            {
                "tipo": "rotulo",
                "i": 15,
                "preco": 113.5,
                "texto": "Alta: EMA 9 > EMA 21",
                "cor": "alta",
            },
            {
                "tipo": "rotulo",
                "i": 42,
                "preco": 116.2,
                "texto": "Lateral: cruzamentos",
                "cor": "neutro",
            },
        ],
        indicadores=[{"tipo": "ema", "periodo": 9}, {"tipo": "ema", "periodo": 21}],
    )


def volume_pressao() -> dict[str, Any]:
    velas = caminho(100, [(30, 0.5)], semente=17, ruido=0.6, pavio=0.4)
    rompe = caminho(_fech(velas, 29), [(4, 6)], semente=18, ruido=0.2, volume=320)
    segue = caminho(rompe[-1][3] if rompe[-1] else 106, [(8, 2)], semente=19, volume=150)
    tudo = velas + rompe + segue
    return _fig(
        "fig-volume-pressao",
        "Rompimento com volume alto",
        "Na faixa o volume é normal. O rompimento vem com cerca de 3× o volume médio: mais "
        "participantes concordando com o movimento. Volume não garante continuação.",
        tudo,
        [
            {"tipo": "linha", "preco": 101.6, "rotulo": "Topo da faixa", "tracejada": True},
            {"tipo": "seta", "i": 31, "direcao": "cima", "rotulo": "Volume ~3×", "cor": "alta"},
        ],
        painel="volume",
    )


def rsi_sobrecompra() -> dict[str, Any]:
    velas = caminho(100, [(15, 0), (30, 15), (10, -2)], semente=23, ruido=0.3)
    return _fig(
        "fig-rsi-sobrecompra",
        "RSI acima de 70 por muito tempo numa tendência forte",
        "Sobrecomprado não é sinal de venda: numa alta forte o RSI pode ficar acima de 70 "
        "por dezenas de candles enquanto o preço continua subindo.",
        velas,
        [
            {
                "tipo": "linha",
                "preco": 70,
                "rotulo": "70",
                "cor": "baixa",
                "tracejada": True,
                "painel": "rsi",
            },
            {
                "tipo": "linha",
                "preco": 30,
                "rotulo": "30",
                "cor": "alta",
                "tracejada": True,
                "painel": "rsi",
            },
        ],
        painel="rsi",
    )


def bollinger() -> dict[str, Any]:
    velas = caminho(100, [(30, 0.3), (12, 7), (14, 1)], semente=29, ruido=0.15, pavio=0.15)
    return _fig(
        "fig-bollinger",
        "Bandas de Bollinger: compressão e expansão",
        "Bandas apertadas mostram volatilidade baixa; a expansão acompanha o movimento que "
        "sai da compressão. A direção não é dada pelas bandas.",
        velas,
        [
            {"tipo": "rotulo", "i": 20, "preco": 98.4, "texto": "Compressão"},
            {"tipo": "rotulo", "i": 40, "preco": 109.2, "texto": "Expansão"},
        ],
        indicadores=[{"tipo": "bollinger", "periodo": 20}],
    )


def fibonacci() -> dict[str, Any]:
    velas = caminho(100, [(4, 0), (18, 20), (12, -12.5), (8, 6)], semente=31, ruido=0.3)
    fundo, topo = 100.0, 120.0
    anot: list[dict[str, Any]] = []
    for nivel in (0.236, 0.382, 0.5, 0.618, 0.786):
        preco = _r(topo - (topo - fundo) * nivel)
        anot.append(
            {
                "tipo": "linha",
                "preco": preco,
                "rotulo": f"{nivel * 100:.1f}%".replace(".", ","),
                "cor": "info",
                "tracejada": True,
            }
        )
    anot.append(
        {
            "tipo": "segmento",
            "i1": 4,
            "p1": fundo,
            "i2": 21,
            "p2": topo,
            "rotulo": "Impulso",
            "cor": "alta",
        }
    )
    return _fig(
        "fig-fibonacci",
        "Retrações de Fibonacci sobre um impulso de alta",
        "Os níveis dividem o impulso em proporções (23,6% a 78,6%). São regiões de atenção, "
        "não pontos exatos de virada: aqui a correção passou do 50% e parou perto do 61,8%.",
        velas,
        anot,
    )


def falso_rompimento() -> dict[str, Any]:
    velas = caminho(100, [(10, 7), (6, -4), (8, 3.5)], semente=37, ruido=0.2, pavio=0.2)
    resistencia = _r(max(v[1] for v in velas if v is not None) + 0.1)
    c = _fech(velas, len(velas) - 1)
    fecha = _r(min(c, resistencia) - 0.8)
    velas.append(vela(c, resistencia + 2.2, min(c, fecha) - 0.3, fecha, 220))
    velas += caminho(fecha, [(8, -5)], semente=38, ruido=0.25)
    i = 24
    return _fig(
        "fig-falso-rompimento",
        "Falso rompimento: o pavio passa, o fechamento volta",
        "O candle sobe acima da resistência mas fecha de volta abaixo dela. Quem comprou o "
        "rompimento fica preso; a plataforma marca esse caso como falso rompimento.",
        velas,
        [
            {"tipo": "linha", "preco": resistencia, "rotulo": "Resistência", "cor": "baixa"},
            {"tipo": "seta", "i": i, "direcao": "baixo", "rotulo": "Fechou abaixo", "cor": "baixa"},
        ],
    )


def divergencia_rsi() -> dict[str, Any]:
    velas = caminho(
        100, [(15, 0), (12, 9), (6, -3.5), (10, 4.5), (8, -5)], semente=41, ruido=0.2, pavio=0.2
    )
    fech = [_fech(velas, i) for i in range(len(velas))]
    rsi = rsi_wilder(fech)
    t1 = max(range(20, 30), key=lambda i: fech[i])
    t2 = max(range(36, 45), key=lambda i: fech[i])
    r1, r2 = rsi[t1], rsi[t2]
    assert r1 is not None and r2 is not None  # noqa: S101
    assert _maxima(velas, t2) > _maxima(velas, t1) and r2 < r1, "não é divergência"  # noqa: S101
    return _fig(
        "fig-divergencia-rsi",
        "Divergência de baixa: preço com topo mais alto, RSI com topo mais baixo",
        "O preço faz um topo acima do anterior, mas o RSI não acompanha. Mostra perda de "
        "força, não o momento da virada: muitas divergências não viram nada.",
        velas,
        [
            {
                "tipo": "segmento",
                "i1": t1,
                "p1": _maxima(velas, t1),
                "i2": t2,
                "p2": _maxima(velas, t2),
                "rotulo": "Topo mais alto",
                "cor": "alta",
            },
            {
                "tipo": "segmento",
                "i1": t1,
                "p1": _r(r1),
                "i2": t2,
                "p2": _r(r2),
                "rotulo": "RSI mais baixo",
                "cor": "baixa",
                "painel": "rsi",
            },
        ],
        painel="rsi",
    )


FIGURAS = (
    operacao_binaria,
    anatomia_candle,
    padroes_candle,
    suporte_resistencia,
    janela_15m,
    painel_regioes,
    estrutura_bos_choch,
    tendencia_medias,
    volume_pressao,
    rsi_sobrecompra,
    bollinger,
    fibonacci,
    falso_rompimento,
    divergencia_rsi,
)


def texto(fig: dict[str, Any]) -> str:
    return json.dumps(fig, ensure_ascii=False, indent=1) + "\n"


def gerar(pasta: Path = PASTA_PADRAO / "figuras") -> list[Path]:
    pasta.mkdir(parents=True, exist_ok=True)
    escritos = []
    for f in FIGURAS:
        fig = f()
        arq = pasta / f"{fig['id']}.json"
        arq.write_text(texto(fig), "utf-8")
        escritos.append(arq)
    return escritos


if __name__ == "__main__":  # pragma: no cover
    for arq in gerar():
        print(arq.name)
