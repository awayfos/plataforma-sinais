"""Semáforo de condição: o estado do painel "Leitura da IA", derivado **por regra** dos campos que a
``Analise`` e a ``Leitura`` já têm. É o único lugar onde o estado, o checklist e os textos do cartão
são decididos; o frontend só mostra o que a API devolve.

Não é sinal, não traz probabilidade, taxa de acerto nem promessa de resultado. Os limiares abaixo
são **de exibição, não validados** (nenhum backtest os escolheu).

Direção de referência (``d_ref``): a do contexto 4h/1D (``analise.contexto_maior``); sem ela, a da
tendência do 15m; sem ela, o viés da leitura; 0 se nada aponta direção.

Checklist "o que falta para uma condição clara" (cada item é ✓, ✗ ou "sem dados"):

1. **Contexto maior:** o viés do 4h/1D é igual a ``d_ref``. Sem 4h/1D → sem dados.
2. **Tendência 15m:** a tendência do 15m é igual a ``d_ref``. Sem o 15m → sem dados.
3. **Rompimento confirmado:** o último BOS/CHoCH é na direção ``d_ref`` e tem no máximo
   ``FRESCO_MIN`` (15) minutos. Sem evento recente → ✗ (é um fato, não falta de dado).
4. **Volume:** volume relativo acima de 1,0 (acima da média). Sem volume → sem dados.
5. **5m alinhado ao 15m:** tendência do 5m igual à do 15m e a ``d_ref``. Sem 5m ou 15m → sem dados.

Estado, nesta ordem:

1. **SEM CONDIÇÃO** — só para dados insuficientes: sem contexto 4h/1D, ou sem a tendência do 5m
   ou do 15m. Nenhum outro caso cai aqui.
2. **CONDIÇÃO DE ALTA / DE BAIXA** — os cinco itens ✓ (``d_ref`` ≠ 0) e a leitura não é contra o
   4h/1D (``Leitura.contra_tendencia_maior``).
3. **ESPERAR** — todo o resto: conflito entre tempos, direção só parcial, itens faltando ou sem
   direção clara. ESPERAR é um resultado válido, apresentado como tal.

**Níveis de referência** (descritivos, de estrutura; nunca sinal, probabilidade nem "melhor
entrada"), arredondados às casas do ativo; nível ausente é omitido; sem nenhum → "sem dados":

- **CONDIÇÃO DE BAIXA:** *zona de referência* = o candidato mais perto acima do preço entre a
  resistência, o topo da faixa, o nível do último BOS/CHoCH de baixa e a zona de Fibonacci
  (38,2%–61,8%) de um pullback de baixa; *confirmação* = o suporte (ou base da faixa) mais perto
  abaixo do preço; *invalidação* = o nível estrutural mais perto acima da zona (resistência, topo
  da faixa, início do impulso do pullback ou topo da estrutura).
- **CONDIÇÃO DE ALTA:** o espelho (zona abaixo do preço, confirmação na resistência acima,
  invalidação abaixo da zona).
- **ESPERAR:** "acima de X: condição de alta" (resistência/topo da faixa mais perto acima) e
  "abaixo de Y: condição de baixa" (suporte/base da faixa mais perto abaixo).
- **SEM CONDIÇÃO:** nenhum nível.

Cada nível traz a distância ao preço (em preço e em ATR 1m), os toques e, só para o nível de um
BOS/CHoCH, há quantos minutos foi rompido. A API não guarda o instante do último toque de
regiões e Fibonacci: esse campo é null e o painel mostra "sem dados".

**Dica de amplitude (só no ESPERAR):** se a amplitude mediana esperada do próximo candle de 5m
(``analise.amplitude``) é de até 2× o empate próximo do ativo (US$ 5 no BTC, US$ 0,50 no ETH), o
motivo ganha "Movimento esperado pequeno — fechamento perto da entrada." (limiar de exibição, não
validado; só magnitude, nunca direção).

A linha de expiração de 5–15 min repete o estado (sem regra própria). A barra de preço usa a
resistência e o suporte de ``Analise.regioes`` (a faixa de consolidação quando existe).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from sinais.analise.amplitude import movimento_pequeno
from sinais.analise.leitura import (
    _EVENTO_TEXTO,
    AVISO,
    FRESCO_MIN,
    _fmt,
    _lista,
    _preco,
    descricao_recuo,
)
from sinais.api.esquemas import (
    Condicao,
    DetalhesLeitura,
    ExpiracaoCondicao,
    FaixaPreco,
    ItemChecklist,
    NiveisReferencia,
    NivelReferencia,
    TempoRegua,
)

if TYPE_CHECKING:
    from sinais.api.esquemas import Analise, Leitura, PullbackAnalise

Estado = Literal["condicao_de_alta", "condicao_de_baixa", "esperar", "sem_condicao"]

VOLUME_ACIMA_DA_MEDIA = 1.0
FOLGA_BARRA = 0.3  # folga de cada lado da barra, em fração da largura suporte–resistência
PRESSAO_MINIMA = 0.1  # igual à da leitura: abaixo disso a agressão é "equilibrada"
SEM_DADOS = "sem dados"
DICA_MOVIMENTO_PEQUENO = "Movimento esperado pequeno — fechamento perto da entrada."
_TEMPOS_MENORES: tuple[Literal["1m", "5m", "15m", "1h"], ...] = ("1m", "5m", "15m", "1h")

ROTULO: dict[Estado, str] = {
    "condicao_de_alta": "CONDIÇÃO DE ALTA",
    "condicao_de_baixa": "CONDIÇÃO DE BAIXA",
    "esperar": "ESPERAR",
    "sem_condicao": "SEM CONDIÇÃO",
}
SUBTITULO: dict[Estado, str] = {
    "condicao_de_alta": "Condições favoráveis à alta",
    "condicao_de_baixa": "Condições favoráveis à baixa",
    "esperar": "Sem direção clara — melhor esperar",
    "sem_condicao": "Sem dados suficientes para ler a condição",
}
TEXTO_EXPIRACAO: dict[Estado, str] = {
    "condicao_de_alta": "condição de alta",
    "condicao_de_baixa": "condição de baixa",
    "esperar": "ESPERAR",
    "sem_condicao": "sem dados suficientes",
}
NOTA: dict[Estado, str] = {
    "condicao_de_alta": (
        "Condição favorável não é garantia: o preço pode voltar para a faixa. "
        "Esperar continua sendo uma decisão válida."
    ),
    "condicao_de_baixa": (
        "Condição favorável não é garantia: o preço pode voltar para a faixa. "
        "Esperar continua sendo uma decisão válida."
    ),
    "esperar": (
        "Esperar agora é uma boa decisão: sem direção clara, ficar de fora também é uma "
        "escolha válida."
    ),
    "sem_condicao": (
        "Sem dados suficientes, não há condição a ler. "
        "Esperar os dados chegarem é uma decisão válida."
    ),
}


def _sinal(x: float) -> int:
    return 1 if x > 0 else -1 if x < 0 else 0


def _dir_vies(vies: str) -> int:
    return 1 if vies == "alta" else -1 if vies == "baixa" else 0


def _palavra(d: int) -> str:
    return "alta" if d > 0 else "baixa"


def _toques(n: int) -> str:
    return f"{n} {'toque' if n == 1 else 'toques'}"


def _dir_regua(valor: int | None) -> Literal["alta", "baixa", "lateral", "sem_dados"]:
    if valor is None:
        return "sem_dados"
    return "alta" if valor > 0 else "baixa" if valor < 0 else "lateral"


def _dir_maior(vies: str | None) -> Literal["alta", "baixa", "lateral", "sem_dados"]:
    if vies in ("alta", "baixa"):
        return vies  # type: ignore[return-value]
    return "lateral" if vies == "neutro" else "sem_dados"


def _regua(a: Analise) -> list[TempoRegua]:
    ctx = a.contexto_maior
    h4 = ctx.h4.vies if ctx is not None and ctx.h4 is not None else None
    d1 = ctx.d1.vies if ctx is not None and ctx.d1 is not None else None
    menores = [
        TempoRegua(tempo=tg, direcao=_dir_regua(a.tendencia.get(tg)), peso="menor")
        for tg in _TEMPOS_MENORES
    ]
    return [
        *menores,
        TempoRegua(tempo="4h", direcao=_dir_maior(h4), peso="maior"),
        TempoRegua(tempo="1D", direcao=_dir_maior(d1), peso="maior"),
    ]


def _faixa_preco(a: Analise) -> FaixaPreco | None:
    r, s = a.regioes.resistencia, a.regioes.suporte
    if r is None or s is None or r.preco <= s.preco:
        return None
    try:
        p = float(a.preco)
    except ValueError:
        return None
    folga = (r.preco - s.preco) * FOLGA_BARRA
    inferior = min(s.preco, p) - folga
    superior = max(r.preco, p) + folga
    largura = superior - inferior

    def pct(x: float) -> float:
        return round((x - inferior) / largura * 100, 1)

    situacao: Literal["dentro", "acima", "abaixo"] = (
        "acima" if p > r.preco else "abaixo" if p < s.preco else "dentro"
    )
    return FaixaPreco(
        suporte=s.preco,
        resistencia=r.preco,
        suporte_toques=s.toques,
        resistencia_toques=r.toques,
        preco_pct=pct(p),
        suporte_pct=pct(s.preco),
        resistencia_pct=pct(r.preco),
        situacao=situacao,
    )


def _checklist(a: Analise, d_ref: int, dir_evento: int, evento_fresco: bool) -> list[ItemChecklist]:
    ctx = a.contexto_maior
    t5, t15 = a.tendencia.get("5m"), a.tendencia.get("15m")
    maior: bool | None = None
    if ctx is not None and ctx.vies != "sem_dados":
        maior = d_ref != 0 and _dir_vies(ctx.vies) == d_ref
    vol = a.volume.relativo
    return [
        ItemChecklist(
            id="contexto_maior",
            rotulo=f"4h/1D de {_palavra(d_ref)}" if d_ref else "4h/1D com direção",
            ok=maior,
        ),
        ItemChecklist(
            id="tendencia_15m",
            rotulo="Tendência 15m",
            ok=None if t15 is None else (d_ref != 0 and t15 == d_ref),
        ),
        ItemChecklist(
            id="rompimento",
            rotulo="Rompimento confirmado",
            ok=bool(d_ref != 0 and evento_fresco and dir_evento == d_ref),
        ),
        ItemChecklist(
            id="volume",
            rotulo="Volume",
            ok=None if vol is None else vol > VOLUME_ACIMA_DA_MEDIA,
        ),
        ItemChecklist(
            id="cinco_alinhado",
            rotulo="5m alinhado ao 15m",
            ok=None if t5 is None or t15 is None else (d_ref != 0 and t5 == t15 == d_ref),
        ),
    ]


def _motivo(
    estado: Estado,
    d_ref: int,
    votos: list[tuple[str, int]],
    faltam_dados: list[str],
    contra_maior: bool,
) -> str:
    if estado == "sem_condicao":
        return f"Sem dados suficientes de {_lista(faltam_dados)}."
    if estado != "esperar":
        return (
            f"4h/1D, 15m e 5m em {_palavra(d_ref)}, com rompimento recente e volume acima da média."
        )
    if contra_maior:
        return "Todos os itens estão ✓, mas a leitura aponta contra o 4h/1D."
    altas = [n for n, d in votos if d > 0]
    baixas = [n for n, d in votos if d < 0]
    if altas and baixas:
        (maior, lado_maior), (menor, lado_menor) = sorted(
            [(altas, "alta"), (baixas, "baixa")], key=lambda x: -len(x[0])
        )
        texto = _lista(maior)
        return (
            f"{texto[0].upper()}{texto[1:]} em {lado_maior}, mas {_lista(menor)} em {lado_menor}."
        )
    if altas or baixas:
        grupo, lado = (altas, "alta") if altas else (baixas, "baixa")
        return f"Sem direção clara: só {_lista(grupo)} em {lado}; faltam confirmações."
    return "Sem direção clara nos tempos gráficos."


def _o_que_esperar(a: Analise, estado: Estado) -> str:
    r, s = a.regioes.resistencia, a.regioes.suporte
    if estado == "condicao_de_alta":
        if s is None:
            return "Acompanhar se os tempos maiores seguem em alta; suporte: sem dados."
        return (
            f"Acompanhar se o preço se mantém acima de {_preco(s.preco)}. "
            "Fechamento de 1m abaixo desse nível desfaz a leitura."
        )
    if estado == "condicao_de_baixa":
        if r is None:
            return "Acompanhar se os tempos maiores seguem em baixa; resistência: sem dados."
        return (
            f"Acompanhar se o preço se mantém abaixo de {_preco(r.preco)}. "
            "Fechamento de 1m acima desse nível desfaz a leitura."
        )
    if estado == "sem_condicao":
        return "Aguardar os dados dos tempos gráficos: sem dados suficientes por enquanto."
    if r is not None and s is not None:
        return (
            f"Rompimento de {_preco(r.preco)} com volume — ou perda de {_preco(s.preco)} com volume"
        )
    return "Aguardar alinhamento entre os tempos gráficos; regiões de preço: sem dados."


def _detalhes(a: Analise) -> DetalhesLeitura:
    r, s = a.regioes.resistencia, a.regioes.suporte
    res = f"resistência {_preco(r.preco)} ({_toques(r.toques)})" if r else "resistência: sem dados"
    sup = f"suporte {_preco(s.preco)} ({_toques(s.toques)})" if s else "suporte: sem dados"
    prefixo = "faixa de consolidação" if a.regioes.faixa else "regiões"
    regioes = f"{prefixo} — {res}; {sup}."

    ev = a.estrutura.ultimo_evento
    if ev is None:
        estrutura = "sem BOS/CHoCH recente."
    else:
        quando = a.estrutura.evento_ha_min
        estrutura = f"{_EVENTO_TEXTO[ev][0]}{f' há {quando} min' if quando is not None else ''}."

    p = a.volume.pressao_compradora
    if p is None:
        fluxo = "agressão: sem dados"
    elif abs(p) < PRESSAO_MINIMA:
        fluxo = "agressão equilibrada"
    else:
        fluxo = "agressão compradora predominante" if p > 0 else "agressão vendedora predominante"
    v = a.volume.relativo
    if v is None:
        vol = "volume: sem dados"
    else:
        vol = (
            "volume acima da média"
            if v > VOLUME_ACIMA_DA_MEDIA
            else "volume abaixo da média"
            if v < VOLUME_ACIMA_DA_MEDIA
            else "volume na média"
        )

    pullback = "sem pullback em andamento."
    for tempo in ("15m", "5m", "1m"):
        achado = next(
            (
                pb
                for pb in a.pullbacks
                if pb.tempo == tempo and pb.estado in ("em_pullback", "gatilho")
            ),
            None,
        )
        if achado is not None:
            pullback = f"de {achado.direcao} no {tempo} — {descricao_recuo(achado)}."
            break
    return DetalhesLeitura(
        regioes=regioes, estrutura=estrutura, volume_fluxo=f"{fluxo}; {vol}.", pullback=pullback
    )


# ------------------------------------------------------------------ níveis de referência
AVISO_NIVEIS = "Níveis de estrutura — não são sinal nem garantia"
FIB_ZONA = (0.382, 0.618)  # zona de Fibonacci do pullback: de 38,2% a 61,8% do impulso


@dataclass(frozen=True)
class _Cand:
    de: float
    ate: float
    origem: str
    toques: int | None = None
    rompido_ha_min: int | None = None


def _pullback_ativo(a: Analise, direcao: Literal["alta", "baixa"]) -> PullbackAnalise | None:
    """Pullback em andamento na ``direcao`` do impulso (15m, depois 5m, depois 1m)."""
    for tempo in ("15m", "5m", "1m"):
        for pb in a.pullbacks:
            if (
                pb.tempo == tempo
                and pb.direcao == direcao
                and pb.estado in ("em_pullback", "gatilho")
            ):
                return pb
    return None


def _nivel_bos(a: Analise, sentido: int) -> _Cand | None:
    """Nível do último BOS/CHoCH (linha rompida, de ``camadas.eventos``) se for no ``sentido``."""
    ev = a.estrutura.ultimo_evento
    if a.camadas is None or ev is None or _EVENTO_TEXTO[ev][1] != sentido or not a.camadas.eventos:
        return None
    ultimo = a.camadas.eventos[-1]
    if ultimo.sentido != sentido:
        return None
    return _Cand(
        ultimo.preco, ultimo.preco, "nível do BOS/CHoCH rompido", None, a.estrutura.evento_ha_min
    )


def _estruturais(a: Analise) -> tuple[list[_Cand], list[_Cand]]:
    """(suportes, resistências) disponíveis: regiões e bordas da faixa de consolidação."""
    sup: list[_Cand] = []
    res: list[_Cand] = []
    f = a.regioes.faixa
    if f is not None:
        sup.append(
            _Cand(f.inferior, f.inferior, "base da faixa de consolidação", f.toques_inferior)
        )
        res.append(
            _Cand(f.superior, f.superior, "topo da faixa de consolidação", f.toques_superior)
        )
    if a.regioes.suporte is not None:
        s = a.regioes.suporte
        sup.append(_Cand(s.preco, s.preco, "suporte", s.toques))
    if a.regioes.resistencia is not None:
        r = a.regioes.resistencia
        res.append(_Cand(r.preco, r.preco, "resistência", r.toques))
    return sup, res


def _zona_fib(pb: PullbackAnalise) -> _Cand:
    topo = [pb.preco_fim + f * (pb.preco_inicio - pb.preco_fim) for f in FIB_ZONA]
    return _Cand(
        min(topo),
        max(topo),
        f"zona de Fibonacci {_fmt(FIB_ZONA[0] * 100)}%–{_fmt(FIB_ZONA[1] * 100)}% do pullback",
    )


def _nivel(
    c: _Cand, papel: str, rotulo: str, texto: str, p: float, atr: float | None, casas: int
) -> NivelReferencia:
    de, ate = round(c.de, casas), round(c.ate, casas)
    distancia = min(abs(p - de), abs(p - ate))
    return NivelReferencia(
        papel=papel,  # type: ignore[arg-type]
        rotulo=rotulo,
        de=de,
        ate=None if ate == de else ate,
        origem=c.origem,
        texto=texto.format(de=_preco(de), ate=_preco(ate)),
        distancia=round(distancia, casas),
        distancia_atr=round(distancia / atr, 2) if atr is not None and atr > 0 else None,
        toques=c.toques,
        rompido_ha_min=c.rompido_ha_min,
    )


def _niveis(a: Analise, estado: Estado, casas: int) -> NiveisReferencia:
    """Níveis de referência por estado (regras na documentação do módulo). Nível ausente é
    omitido; nada é inventado. Distância ao preço em preço e em ATR(1m)."""
    itens: list[NivelReferencia] = []
    try:
        p = float(a.preco)
    except ValueError:
        return NiveisReferencia(itens=[], sem_dados=True, aviso=AVISO_NIVEIS)
    atr = a.indicadores.atr
    sup, res = _estruturais(a)
    sup_abaixo = sorted((c for c in sup if c.ate < p), key=lambda c: -c.ate)
    res_acima = sorted((c for c in res if c.de > p), key=lambda c: c.de)

    def montar(c: _Cand, papel: str, rotulo: str, texto: str) -> None:
        itens.append(_nivel(c, papel, rotulo, texto, p, atr, casas))

    if estado == "condicao_de_baixa":
        candidatos = list(res_acima)
        bos = _nivel_bos(a, -1)
        pb = _pullback_ativo(a, "baixa")
        if bos is not None:
            candidatos.append(bos)
        if pb is not None:
            candidatos.append(_zona_fib(pb))
        zona = min((c for c in candidatos if c.de > p), key=lambda c: c.de, default=None)
        if zona is not None:
            montar(
                zona,
                "zona",
                "Zona de referência",
                "{de}" if zona.de == zona.ate else "{de} – {ate}",
            )
        if sup_abaixo:
            montar(
                sup_abaixo[0],
                "confirmacao",
                "Confirmação",
                "perda de {de} confirma a condição de baixa",
            )
        acima = [c for c in res if zona is not None and c.de > zona.ate]
        if pb is not None and zona is not None and pb.preco_inicio > zona.ate:
            acima.append(_Cand(pb.preco_inicio, pb.preco_inicio, "início do impulso do pullback"))
        topo = a.estrutura.topo
        if topo is not None and zona is not None and topo > zona.ate:
            acima.append(_Cand(topo, topo, "topo da estrutura"))
        if acima:
            inval = min(acima, key=lambda c: c.de)
            montar(
                inval,
                "invalidacao",
                "Invalidação",
                "acima de {de} a condição de baixa deixa de valer",
            )
    elif estado == "condicao_de_alta":
        candidatos = list(sup_abaixo)
        bos = _nivel_bos(a, 1)
        pb = _pullback_ativo(a, "alta")
        if bos is not None:
            candidatos.append(bos)
        if pb is not None:
            candidatos.append(_zona_fib(pb))
        zona = max((c for c in candidatos if c.ate < p), key=lambda c: c.ate, default=None)
        if zona is not None:
            montar(
                zona,
                "zona",
                "Zona de referência",
                "{de}" if zona.de == zona.ate else "{de} – {ate}",
            )
        if res_acima:
            montar(
                res_acima[0],
                "confirmacao",
                "Confirmação",
                "rompimento de {de} confirma a condição de alta",
            )
        abaixo = [c for c in sup if zona is not None and c.ate < zona.de]
        if pb is not None and zona is not None and pb.preco_inicio < zona.de:
            abaixo.append(_Cand(pb.preco_inicio, pb.preco_inicio, "início do impulso do pullback"))
        fundo = a.estrutura.fundo
        if fundo is not None and zona is not None and fundo < zona.de:
            abaixo.append(_Cand(fundo, fundo, "fundo da estrutura"))
        if abaixo:
            inval = max(abaixo, key=lambda c: c.ate)
            montar(
                inval,
                "invalidacao",
                "Invalidação",
                "abaixo de {de} a condição de alta deixa de valer",
            )
    elif estado == "esperar":
        if res_acima:
            montar(res_acima[0], "acima", "Acima", "acima de {de}: condição de alta")
        if sup_abaixo:
            montar(sup_abaixo[0], "abaixo", "Abaixo", "abaixo de {de}: condição de baixa")
    return NiveisReferencia(itens=itens, sem_dados=not itens, aviso=AVISO_NIVEIS)


def derivar_condicao(a: Analise, leitura: Leitura, casas: int = 2) -> Condicao:
    """Estado, motivo, checklist, níveis e textos do cartão "Leitura da IA" (regras no topo do
    módulo). ``casas``: casas decimais do tick do ativo, para arredondar os níveis."""
    ctx = a.contexto_maior
    maior = 0 if ctx is None else _dir_vies(ctx.vies)
    t5, t15 = a.tendencia.get("5m"), a.tendencia.get("15m")
    vies_leitura = {"comprador": 1, "vendedor": -1, "neutro": 0}[leitura.vies]
    d_ref = maior or _sinal(t15 or 0) or vies_leitura

    ev = a.estrutura.ultimo_evento
    dir_evento = _EVENTO_TEXTO[ev][1] if ev is not None else 0
    idade = a.estrutura.evento_ha_min
    evento_fresco = ev is not None and idade is not None and idade <= FRESCO_MIN

    itens = _checklist(a, d_ref, dir_evento, evento_fresco)
    faltam_dados = [
        nome
        for nome, ausente in (
            ("4h/1D", ctx is None or ctx.vies == "sem_dados"),
            ("15m", t15 is None),
            ("5m", t5 is None),
        )
        if ausente
    ]
    contra_maior = bool(leitura.contra_tendencia_maior)
    estado: Estado
    if faltam_dados:
        estado = "sem_condicao"
    elif d_ref != 0 and all(i.ok is True for i in itens) and not contra_maior:
        estado = "condicao_de_alta" if d_ref > 0 else "condicao_de_baixa"
    else:
        estado = "esperar"

    votos = [
        (nome, d)
        for nome, d in (
            ("contexto 4h/1D", maior),
            ("15m", _sinal(t15 or 0)),
            ("5m", _sinal(t5 or 0)),
            ("estrutura recente", dir_evento if evento_fresco else 0),
        )
        if d != 0
    ]
    falta = [
        i.rotulo if i.ok is False else f"{i.rotulo} ({SEM_DADOS})"
        for i in itens
        if i.ok is not True
    ]
    motivo = _motivo(
        estado, d_ref, votos, faltam_dados, contra_maior and all(i.ok is True for i in itens)
    )
    if estado == "esperar" and movimento_pequeno(a.amplitude):
        motivo = f"{motivo} {DICA_MOVIMENTO_PEQUENO}"
    return Condicao(
        estado=estado,
        rotulo=ROTULO[estado],
        subtitulo=SUBTITULO[estado],
        motivo=motivo,
        o_que_esperar=_o_que_esperar(a, estado),
        faixa_preco=_faixa_preco(a),
        regua=_regua(a),
        expiracao=ExpiracaoCondicao(faixa="5–15 min", estado=estado, texto=TEXTO_EXPIRACAO[estado]),
        checklist=itens,
        falta=falta,
        niveis=_niveis(a, estado, casas),
        nota=NOTA[estado],
        detalhes=_detalhes(a),
        aviso=AVISO,
    )


__all__ = ["Estado", "derivar_condicao"]
