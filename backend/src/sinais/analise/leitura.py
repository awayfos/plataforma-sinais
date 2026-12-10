"""Leitura da IA: síntese **descritiva** e determinística de uma ``Analise``.

Não é sinal nem probabilidade de acerto. Transforma a lista de fatos do painel (que podem se
contradizer) numa leitura curta: viés, contexto, pontos a favor e contra, o que esperar e quão
concordantes são os sinais. Tudo por regra e por template; todo número do texto vem da própria
``Analise`` (ADR-10). Os pesos e limiares abaixo são **de exibição, não validados**: nenhum
backtest os escolheu, e por isso o painel mostra "Leitura descritiva — não é sinal".

Pontuação de confluência (``pontuacao``, de -1 a +1; + = comprador)::

    pontuacao = 0,35·T + 0,25·E + 0,20·P + 0,20·R

- **T, tendência:** média ponderada do sinal de cada tempo gráfico (1m 0,1; 5m 0,2; 15m 0,3;
  1h 0,4: o tempo maior pesa mais). Multiplicada por 0,7 se há "impulso forte perdendo força".
- **E, estrutura:** direção do último BOS/CHoCH × frescor (1 até 15 min, caindo linearmente a 0
  em 120 min; 0,5 se a idade é desconhecida) × 0,5 se o evento contraria 15m e 1h juntos.
- **P, pressão:** saldo da agressão (-1..1); abaixo de 0,1 em módulo vale 0.
- **R, posição entre S/R:** (dist. à resistência − dist. ao suporte) / soma: perto do suporte é
  positivo, perto da resistência negativo; 0 numa zona de decisão ou sem as duas regiões.

``|pontuacao|`` < 0,15: neutro; < 0,35: fraco; < 0,6: moderado; senão forte.

Contexto, nesta ordem: **zona de decisão** (faixa de consolidação com as duas regiões de ≥ 3
toques), **exaustão** (impulso forte perdendo força com RSI extremo na direção do movimento ou
pressão contra ele), **lateral** (marcado lateral e ADX < 25, ou tudo sem tendência com ADX < 20),
senão **tendência**.

**Hierarquia top-down (só descritiva).** Com o contexto 4h/1D (``analise.mtf``), ``alinhamento`` diz
se o viés da leitura é a favor, contra ou neutro em relação ao 4h/1D, e ``contra_tendencia_maior``
marca a leitura que contraria o 4h/1D. **Nada disso altera a pontuação, o viés nem a confiança:** a
etapa exploratória do pré-registro não achou diferença de taxa entre a favor e contra, então
nenhum peso é justificado (``docs/pesquisa/resultado-exploratoria-pullback-mtf.md``).

Nível de confiança da leitura: concordância entre T, E, P e R (os que não valem 0) com o viés,
menos um degrau por contradição declarada. **Não é probabilidade de acerto.**
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal

from sinais.analise.mtf import alinhamento_de
from sinais.api.esquemas import FaixaConsolidacao, Leitura

if TYPE_CHECKING:
    from sinais.api.esquemas import Analise, PriceAction, PullbackAnalise, Regioes

AVISO = "Leitura descritiva — não é sinal"

PESOS_TEMPO: dict[Literal["1m", "5m", "15m", "1h"], float] = {
    "1m": 0.1,
    "5m": 0.2,
    "15m": 0.3,
    "1h": 0.4,
}
PESO_T, PESO_E, PESO_P, PESO_R = 0.35, 0.25, 0.20, 0.20
LIMIAR_NEUTRO, LIMIAR_FRACO, LIMIAR_MODERADO = 0.15, 0.35, 0.6
FAIXA_ATR_15M = 0.5  # S/R a menos de 0,5 ATR(15m) um do outro formam uma faixa só
TOQUES_FORTE = 3  # "difícil de romper" (o mesmo corte do painel)
IMPULSO_FORTE = 0.5
ADX_FORTE, ADX_FRACO = 25.0, 20.0
RSI_ALTO, RSI_BAIXO = 70.0, 30.0
PRESSAO_MINIMA = 0.1
FRESCO_MIN, VENCIDO_MIN = 15, 120
NIVEIS_FIBONACCI = (0.236, 0.382, 0.5, 0.618, 0.786)  # os mesmos de ``analise.pullback``
FIB_PERTO = 0.05  # "perto" de um nível de Fibonacci: a menos de 5 pontos percentuais de recuo

_EVENTO_TEXTO = {
    "BOS_ALTA": ("BOS de alta", 1),
    "BOS_BAIXA": ("BOS de baixa", -1),
    "CHOCH_ALTA": ("CHoCH de alta", 1),
    "CHOCH_BAIXA": ("CHoCH de baixa", -1),
}


# ------------------------------------------------------------------ formatação
def _decimal(x: float, casas: int) -> str:
    texto = f"{x:,.{casas}f}"
    return texto.replace(",", "\0").replace(".", ",").replace("\0", ".")


def _preco(x: float) -> str:
    return _decimal(x, 2)


def _fmt(x: float) -> str:
    texto = _decimal(x, 2)
    return texto.rstrip("0").rstrip(",") if "," in texto else texto


def _lista(itens: list[str]) -> str:
    return itens[0] if len(itens) == 1 else ", ".join(itens[:-1]) + " e " + itens[-1]


def _sinal(x: float) -> int:
    return 1 if x > 0 else -1 if x < 0 else 0


# ---------------------------------------------------------- peças compartilhadas
def faixa_de(regioes: Regioes, atr_15m: float | None) -> FaixaConsolidacao | None:
    """Faixa de consolidação: resistência acima de suporte a no máximo 0,5 ATR(15m)."""
    r, s = regioes.resistencia, regioes.suporte
    if r is None or s is None or atr_15m is None or atr_15m <= 0 or r.preco <= s.preco:
        return None
    largura = (r.preco - s.preco) / atr_15m
    if largura > FAIXA_ATR_15M:
        return None
    return FaixaConsolidacao(
        inferior=s.preco,
        superior=r.preco,
        largura_atr_15m=round(largura, 2),
        toques_inferior=s.toques,
        toques_superior=r.toques,
    )


def fase_price_action(pa: PriceAction) -> str | None:
    """Impulso e desaceleração numa frase só. ``desaceleracao`` < 0: o impulso encolheu em
    relação a 7 candles atrás (``analise.price_action``)."""
    if pa.impulso is None:
        return None
    forte = pa.impulso >= IMPULSO_FORTE
    perdendo = pa.desaceleracao is not None and pa.desaceleracao < 0
    if forte:
        return "Impulso forte perdendo força" if perdendo else "Impulso forte"
    return "Impulso fraco perdendo força" if perdendo else "Impulso fraco"


# ------------------------------------------------------------------ componentes
def _tendencia(a: Analise) -> float:
    return sum(PESOS_TEMPO.get(tg, 0.0) * _sinal(v) for tg, v in a.tendencia.items())


def _frescor(idade: int | None) -> float:
    if idade is None:
        return 0.5
    if idade <= FRESCO_MIN:
        return 1.0
    if idade >= VENCIDO_MIN:
        return 0.0
    return (VENCIDO_MIN - idade) / (VENCIDO_MIN - FRESCO_MIN)


def _contra_tendencia_maior(a: Analise, direcao: int) -> bool:
    soma = _sinal(a.tendencia.get("15m", 0)) + _sinal(a.tendencia.get("1h", 0))
    return soma * direcao < 0


def _posicao(a: Analise, zona: bool) -> float:
    r, s = a.regioes.resistencia, a.regioes.suporte
    if zona or r is None or s is None:
        return 0.0
    total = r.distancia_atr + s.distancia_atr
    return 0.0 if total <= 0 else (r.distancia_atr - s.distancia_atr) / total


def _forca(valor: float) -> Literal["fraco", "moderado", "forte"]:
    v = abs(valor)
    return "fraco" if v < LIMIAR_FRACO else "moderado" if v < LIMIAR_MODERADO else "forte"


def _tempos(a: Analise, sinal: int) -> list[str]:
    return [tg for tg in PESOS_TEMPO if _sinal(a.tendencia.get(tg, 0)) == sinal]


def ler(a: Analise) -> Leitura:
    faixa = faixa_de(a.regioes, a.indicadores.atr_15m)
    zona = (
        faixa is not None
        and a.regioes.resistencia is not None
        and a.regioes.suporte is not None
        and a.regioes.resistencia.toques >= TOQUES_FORTE
        and a.regioes.suporte.toques >= TOQUES_FORTE
    )
    fase = fase_price_action(a.price_action)
    impulso_forte = a.price_action.impulso is not None and a.price_action.impulso >= IMPULSO_FORTE
    perdendo = impulso_forte and fase == "Impulso forte perdendo força"
    adx, tempo_adx = a.forca_tendencia, a.forca_tendencia_tempo
    contradicoes = 0

    # --- componentes
    t = _tendencia(a) * (0.7 if perdendo else 1.0)
    e_dir, e_val, e_contra = 0, 0.0, False
    evento = a.estrutura.ultimo_evento
    if evento is not None:
        e_dir = _EVENTO_TEXTO[evento][1]
        e_contra = _contra_tendencia_maior(a, e_dir)
        e_val = e_dir * _frescor(a.estrutura.evento_ha_min) * (0.5 if e_contra else 1.0)
    saldo = a.volume.pressao_compradora
    p = 0.0 if saldo is None or abs(saldo) < PRESSAO_MINIMA else max(-1.0, min(1.0, saldo))
    r_ = _posicao(a, bool(zona))
    pontuacao = PESO_T * t + PESO_E * e_val + PESO_P * p + PESO_R * r_
    pontuacao = max(-1.0, min(1.0, pontuacao))
    d0 = 0 if abs(pontuacao) < LIMIAR_NEUTRO else _sinal(pontuacao)
    ctx = a.contexto_maior
    alinhamento = alinhamento_de(d0, ctx.vies) if ctx is not None else None
    contra_maior = alinhamento == "contra"
    d = 0 if abs(pontuacao) < LIMIAR_NEUTRO else _sinal(pontuacao)
    vies: Literal["comprador", "vendedor", "neutro"] = (
        "comprador" if d > 0 else "vendedor" if d < 0 else "neutro"
    )
    forca = "fraco" if d == 0 else _forca(pontuacao)

    # --- pontos (cada um com o lado para o qual aponta)
    itens: list[tuple[int, str]] = []
    alta, baixa = _tempos(a, 1), _tempos(a, -1)
    if alta:
        itens.append((1, f"Tendência de alta em {_lista(alta)}"))
    if baixa:
        itens.append((-1, f"Tendência de baixa em {_lista(baixa)}"))
    if evento is not None and e_val != 0:
        nome = _EVENTO_TEXTO[evento][0]
        quando = a.estrutura.evento_ha_min
        texto = f"{nome} há {quando} min" if quando is not None else nome
        if e_contra:
            lado = "alta" if e_dir < 0 else "baixa"
            texto += f" contra a tendência de {lado} em 15m e 1h: reversão não confirmada"
            contradicoes += 1
        itens.append((e_dir, texto))
    if p != 0:
        itens.append(
            (
                _sinal(p),
                "Agressão compradora predominante" if p > 0 else "Agressão vendedora predominante",
            )
        )
    r_ref, s_ref = a.regioes.resistencia, a.regioes.suporte
    if abs(r_) >= 0.2 and r_ref is not None and s_ref is not None:
        if r_ > 0:
            itens.append(
                (
                    1,
                    (
                        f"Preço mais perto do suporte ({_preco(s_ref.preco)}) "
                        f"que da resistência ({_preco(r_ref.preco)})"
                    ),
                )
            )
        else:
            itens.append(
                (
                    -1,
                    (
                        f"Preço mais perto da resistência ({_preco(r_ref.preco)}) "
                        f"que do suporte ({_preco(s_ref.preco)})"
                    ),
                )
            )

    a_favor: list[str] = []
    contra: list[str] = []
    for lado_item, texto_item in itens:
        (a_favor if d != 0 and lado_item == d else contra).append(texto_item)

    if ctx is not None and alinhamento is not None and ctx.vies in ("alta", "baixa"):
        if contra_maior:
            contra.append(f"Leitura contra a tendência maior (4h/1D em {ctx.vies})")
        elif alinhamento == "a_favor":
            a_favor.append(f"A favor da tendência maior: 4h/1D em {ctx.vies}")
    nota_pb = _nota_pullback(a, d)
    if nota_pb is not None:
        (a_favor if nota_pb[0] else contra).append(nota_pb[1])

    # --- notas que não apontam para um lado
    lateral_com_adx = a.price_action.lateral and adx is not None and adx >= ADX_FORTE
    if lateral_com_adx and adx is not None:
        contra.append(
            f"Mercado marcado como lateral, mas o ADX ({tempo_adx}) está em {_fmt(adx)}: "
            "sinais divergentes"
        )
        contradicoes += 1
    elif adx is not None and adx >= ADX_FORTE and d != 0:
        a_favor.append(f"Força de tendência: ADX {_fmt(adx)} no {tempo_adx}")
    elif adx is not None and adx < ADX_FRACO and not a.price_action.lateral and d != 0:
        contra.append(f"Força de tendência baixa: ADX {_fmt(adx)} no {tempo_adx}")
    if perdendo and fase is not None:
        contra.append(fase)
        contradicoes += 1
    rsi = a.indicadores.rsi
    if rsi is not None and rsi >= RSI_ALTO and d >= 0:
        contra.append(f"RSI em {_fmt(rsi)}: região de sobrecompra")
    elif rsi is not None and rsi <= RSI_BAIXO and d <= 0:
        contra.append(f"RSI em {_fmt(rsi)}: região de sobrevenda")

    # --- contexto
    direcao_mov = _sinal(t) or _sinal(a.tendencia.get("1m", 0))
    rsi_extremo = rsi is not None and (
        (rsi >= RSI_ALTO and direcao_mov > 0) or (rsi <= RSI_BAIXO and direcao_mov < 0)
    )
    pressao_contra = p != 0 and direcao_mov != 0 and _sinal(p) != direcao_mov
    sem_tendencia = all(_sinal(v) == 0 for v in a.tendencia.values())
    contexto: Literal["tendencia", "lateral", "zona_de_decisao", "exaustao"]
    if zona:
        contexto = "zona_de_decisao"
    elif perdendo and (rsi_extremo or pressao_contra):
        contexto = "exaustao"
    elif (a.price_action.lateral and not lateral_com_adx) or (
        sem_tendencia and adx is not None and adx < ADX_FRACO
    ):
        contexto = "lateral"
    else:
        contexto = "tendencia"

    # --- confiança (concordância, não probabilidade)
    valores = [x for x in (t, e_val, p, r_) if x != 0]
    concordantes = sum(1 for x in valores if d != 0 and _sinal(x) == d)
    considerados = len(valores)
    if d == 0 or considerados == 0:
        nivel = 0
    else:
        razao = concordantes / considerados
        nivel = (
            2
            if considerados >= 3 and razao >= 0.75
            else 1
            if considerados >= 2 and razao >= 0.5
            else 0
        )
        nivel = max(0, nivel - contradicoes)
    confianca: Literal["baixa", "media", "alta"] = (
        "alta" if nivel >= 2 else "media" if nivel == 1 else "baixa"
    )

    return Leitura(
        vies=vies,
        forca=forca,
        contexto=contexto,
        pontuacao=round(pontuacao, 2),
        pontos_a_favor=a_favor,
        pontos_contra=contra,
        o_que_esperar=_o_que_esperar(a, contexto, vies),
        nivel_de_confianca_da_leitura=confianca,
        sinais_concordantes=concordantes,
        sinais_considerados=considerados,
        aviso=AVISO,
        alinhamento=alinhamento,
        contra_tendencia_maior=contra_maior,
    )


def descricao_recuo(pb: PullbackAnalise) -> str:
    """Recuo medido em palavras. Só diz "perto de" um nível de Fibonacci quando está mesmo perto
    (a menos de ``FIB_PERTO``); recuo raso, entre níveis ou fundo é dito como tal."""
    pct = _decimal(pb.retracao * 100, 0)
    if abs(pb.fib_distancia) <= FIB_PERTO:
        return f"recuo perto de {_fmt(pb.fib_proxima * 100)}% de Fibonacci"
    if pb.retracao < NIVEIS_FIBONACCI[0]:
        return f"recuo raso ({pct}%), abaixo de {_fmt(NIVEIS_FIBONACCI[0] * 100)}%"
    if pb.retracao > NIVEIS_FIBONACCI[-1]:
        return f"recuo fundo ({pct}%), acima de {_fmt(NIVEIS_FIBONACCI[-1] * 100)}%"
    abaixo = max(f for f in NIVEIS_FIBONACCI if f <= pb.retracao)
    acima = min(f for f in NIVEIS_FIBONACCI if f > pb.retracao)
    return f"recuo de {pct}%, entre {_fmt(abaixo * 100)}% e {_fmt(acima * 100)}%"


def _nota_pullback(a: Analise, d: int) -> tuple[bool, str] | None:
    """Frase descritiva do pullback mais relevante (15m, depois 5m, depois 1m): (a favor?, texto).
    Sem probabilidade: só o recuo medido, o nível de Fibonacci mais perto e o estado."""
    for tempo in ("15m", "5m", "1m"):
        for pb in a.pullbacks:
            if pb.tempo != tempo or pb.estado not in ("em_pullback", "gatilho"):
                continue
            lado = 1 if pb.direcao == "alta" else -1
            texto = f"{pb.rotulo[0].upper()}{pb.rotulo[1:]} no {pb.tempo}: {descricao_recuo(pb)}"
            if pb.estado == "gatilho":
                texto += "; retomada do impulso acabou de romper a microestrutura"
            else:
                texto += "; aguardando estabilizar e retomar"
            if pb.alinhamento == "contra":
                texto += " (contra a tendência maior)"
            return d != 0 and lado == d, texto
    return None


def _o_que_esperar(a: Analise, contexto: str, vies: str) -> str:
    r, s = a.regioes.resistencia, a.regioes.suporte
    if contexto == "zona_de_decisao" and r is not None and s is not None:
        toques = (
            f"{r.toques} toques cada"
            if r.toques == s.toques
            else f"{r.toques} toques na resistência e {s.toques} no suporte"
        )
        return (
            f"Zona de decisão: preço entre resistência ({_preco(r.preco)}) e suporte "
            f"({_preco(s.preco)}) com {toques} — aguardar rompimento com volume"
        )
    if contexto == "exaustao":
        return (
            "Exaustão: impulso forte perdendo força — aguardar um fechamento contra o movimento "
            "antes de ler reversão; até lá, a leitura é só descritiva"
        )
    if contexto == "lateral":
        if r is not None and s is not None:
            return (
                f"Mercado lateral: aguardar rompimento da resistência ({_preco(r.preco)}) "
                f"ou do suporte ({_preco(s.preco)})"
            )
        return "Mercado lateral: aguardar rompimento da faixa antes de ler direção"
    if vies == "neutro":
        return "Sinais em conflito: aguardar alinhamento entre os tempos gráficos"
    if vies == "comprador":
        base = "Viés comprador em tendência: acompanhar se o preço se mantém acima do suporte"
        return f"{base} ({_preco(s.preco)})" if s is not None else base
    base = "Viés vendedor em tendência: acompanhar se o preço se mantém abaixo da resistência"
    return f"{base} ({_preco(r.preco)})" if r is not None else base
