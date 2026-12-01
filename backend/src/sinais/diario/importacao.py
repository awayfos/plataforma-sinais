"""Importação do histórico colado da corretora (sem credenciais, nunca).

O usuário copia a tabela de histórico da corretora (Exnova, Polarium ou outra do mesmo tipo) e
cola. ``dividir_linha`` separa as colunas (tab, ``;`` ou dois ou mais espaços); o usuário mapeia as
colunas uma vez (salvo por corretora nas preferências) e vê a prévia com a validação de cada
linha e os duplicados (mesmo horário + ativo + direção + valor) antes de confirmar.

Horários lidos como horário de Brasília (UTC−3, sem horário de verão desde 2019).

TODO(exnova): o formato exato da tabela de histórico da Exnova ainda não foi visto (o cliente vai
enviar um print). Quando chegar, preencher ``ParserCorretora.mapeamento_padrao`` da Exnova e o
fixture ``tests/unit/diario/fixtures/exnova_historico.txt``. Até lá: parser genérico + mapeamento.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Literal, cast

from sinais.core.dominio import EXPIRACAO_POR_ROTULO, Direcao, Expiracao
from sinais.core.tempo import InstanteMs
from sinais.diario.modelos import FUSO_BRASILIA_MS, Operacao
from sinais.operacoes.liquidacao import ResultadoOperacao

R = ResultadoOperacao
CAMPOS = (
    "horario",
    "ativo",
    "direcao",
    "valor",
    "expiracao",
    "resultado",
    "payout",
    "preco_entrada",
)
OBRIGATORIOS = ("horario", "ativo", "direcao", "valor")
LIMITE_LINHAS = 2000
_ATIVOS = {"BTC": "BTCUSDT", "BTCUSD": "BTCUSDT", "BTCUSDT": "BTCUSDT",
           "ETH": "ETHUSDT", "ETHUSD": "ETHUSDT", "ETHUSDT": "ETHUSDT"}  # fmt: skip
_COMPRA = {"compra", "call", "alta", "up", "buy", "higher", "acima", "sobe", "↑"}
_VENDA = {"venda", "put", "baixa", "down", "sell", "lower", "abaixo", "desce", "↓"}
_WIN = {"win", "ganho", "ganhou", "lucro", "vitoria", "acerto", "gain"}
_LOSS = {"loss", "perda", "perdeu", "prejuizo", "derrota", "erro", "lose"}
_EMPATE = {"empate", "draw", "tie", "devolvido", "devolucao", "reembolso", "refund"}
_FORMATOS = tuple(
    f"{d} {h}"
    for d in ("%d/%m/%Y", "%Y-%m-%d", "%d.%m.%Y", "%d-%m-%Y")
    for h in ("%H:%M:%S", "%H:%M")
)


def _sem_acentos(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    )


def dividir_linha(linha: str) -> list[str]:
    if "\t" in linha:
        partes = linha.split("\t")
    elif ";" in linha:
        partes = linha.split(";")
    else:
        partes = re.split(r"\s{2,}", linha.strip())
    return [p.strip() for p in partes]


MAX_DIGITOS = 18
VALOR_MAXIMO = 100_000_000  # centavos: R$ 1 milhão por operação
PRECO_MAXIMO = Decimal(10) ** 9
_MS_ANO_2100 = 4_102_444_800_000


def _numero(texto: str) -> Decimal | None:
    t = re.sub(r"[^\d,.\-+]", "", texto[:64].replace("−", "-"))
    if not t or not re.search(r"\d", t) or sum(c.isdigit() for c in t) > MAX_DIGITOS:
        return None
    sinal = -1 if t.startswith("-") else 1
    t = t.lstrip("+-")
    if "," in t and "." in t:
        decimal = "," if t.rfind(",") > t.rfind(".") else "."
        milhar = "." if decimal == "," else ","
        t = t.replace(milhar, "").replace(decimal, ".")
    elif "," in t:
        t = t.replace(".", "").replace(",", ".") if t.count(",") == 1 else t.replace(",", "")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", t):
        t = t.replace(".", "")
    try:
        valor = sinal * Decimal(t)
    except InvalidOperation:
        return None
    return valor if valor.is_finite() else None


def ler_valor_centavos(texto: str) -> int | None:
    """Centavos, de R$ 0,01 até R$ 1 milhão (acima disso é erro de digitação)."""
    n = _numero(texto)
    if n is None or n == 0:
        return None
    centavos = int((abs(n) * 100).quantize(Decimal(1)))
    return centavos if 0 < centavos <= VALOR_MAXIMO else None


def ler_preco(texto: str) -> Decimal | None:
    n = _numero(texto)
    return n if n is not None and 0 < n <= PRECO_MAXIMO else None


def ler_horario(texto: str) -> InstanteMs | None:
    t = re.sub(r"\s+", " ", texto.strip())
    for formato in _FORMATOS:
        try:
            dt = datetime.strptime(t, formato).replace(tzinfo=UTC)  # noqa: DTZ007
        except ValueError:
            continue
        if not 1970 <= dt.year <= 2100:
            return None
        ms = int(dt.timestamp() * 1000) - FUSO_BRASILIA_MS
        return ms if 0 <= ms < _MS_ANO_2100 else None
    return None


def ler_ativo(texto: str) -> str | None:
    return _ATIVOS.get(re.sub(r"[^A-Z]", "", texto.upper()))


def ler_direcao(texto: str) -> Direcao | None:
    t = _sem_acentos(texto.strip().lower())
    if t in _COMPRA:
        return Direcao.COMPRA
    if t in _VENDA:
        return Direcao.VENDA
    return None


def ler_expiracao(texto: str) -> Expiracao | None:
    t = re.sub(r"\s+", "", texto.strip().lower())
    if sum(c.isdigit() for c in t) > 6:
        return None
    m = re.fullmatch(r"(\d{1,2}):(\d{2}):(\d{2})", t) or re.fullmatch(r"(\d{1,2}):(\d{2})", t)
    if m:
        partes = [int(x) for x in m.groups()]
        segundos = (
            partes[0] * 3600 + partes[1] * 60 + partes[2]
            if len(partes) == 3
            else partes[0] * 60 + partes[1]
        )
    elif m := re.fullmatch(r"m(\d+)|(\d+)(m|min|mins|minutos?)", t):
        segundos = int(m.group(1) or m.group(2)) * 60
    elif m := re.fullmatch(r"h(\d+)|(\d+)(h|hora|horas)", t):
        segundos = int(m.group(1) or m.group(2)) * 3600
    elif re.fullmatch(r"\d+", t):
        segundos = int(t)
    else:
        return EXPIRACAO_POR_ROTULO.get(t)
    try:
        return Expiracao(segundos)
    except ValueError:
        return None


type TipoResultado = Literal["lucro_liquido", "retorno_bruto"]


def ler_resultado(
    texto: str, tipo: TipoResultado | None = None, valor_centavos: int | None = None
) -> ResultadoOperacao | None:
    """Palavras (WIN, ganho, perda, empate…) valem sempre. Número só com o tipo da coluna:
    ``lucro_liquido`` (> 0 WIN, < 0 LOSS, 0 EMPATE) ou ``retorno_bruto`` (comparado ao valor
    apostado: maior WIN, igual EMPATE, menor LOSS). Sem o tipo, um número nunca vira resultado."""
    t = _sem_acentos(texto.strip().lower())
    if t in _WIN:
        return R.WIN
    if t in _LOSS:
        return R.LOSS
    if t in _EMPATE:
        return R.EMPATE
    n = _numero(t)
    if n is None or tipo is None:
        return None
    if tipo == "lucro_liquido":
        return R.WIN if n > 0 else R.LOSS if n < 0 else R.EMPATE
    if valor_centavos is None or n < 0:
        return None
    bruto = int((n * 100).quantize(Decimal(1)))
    return R.WIN if bruto > valor_centavos else R.EMPATE if bruto == valor_centavos else R.LOSS


PAYOUT_MINIMO = 0.10


def ler_payout(texto: str) -> float | None:
    """Fração (0,86) ou porcentagem (86, 86%): acima de 1 é porcentagem. Faixa aceita: 10% a
    100% (um "2" seria 2%, que não é payout de opção binária: erro, não 0,02)."""
    n = _numero(texto)
    if n is None or n <= 0:
        return None
    p = float(n / 100 if n > 1 or "%" in texto else n)
    return p if PAYOUT_MINIMO <= p <= 1 else None


@dataclass(frozen=True, slots=True)
class Mapeamento:
    """Campo → índice da coluna (0 = primeira)."""

    colunas: dict[str, int]
    cabecalho: bool = False
    expiracao_padrao: str | None = None
    # Coluna de resultado numérica: lucro líquido ou retorno bruto (None: só palavras).
    resultado_tipo: TipoResultado | None = None

    def __post_init__(self) -> None:
        for c in OBRIGATORIOS:
            if c not in self.colunas:
                raise ValueError(f"mapeamento sem a coluna obrigatória: {c}")
        for c, i in self.colunas.items():
            if c not in CAMPOS or not isinstance(i, int) or not 0 <= i < 50:
                raise ValueError(f"mapeamento inválido: {c}")
        if self.expiracao_padrao is not None and self.expiracao_padrao not in EXPIRACAO_POR_ROTULO:
            raise ValueError("expiração padrão inválida")
        if self.resultado_tipo not in (None, "lucro_liquido", "retorno_bruto"):
            raise ValueError("tipo do resultado inválido")

    def sem_cabecalho(self) -> Mapeamento:
        return replace(self, cabecalho=False)


@dataclass(frozen=True, slots=True)
class OperacaoImportada:
    simbolo: str
    direcao: Direcao
    expiracao: Expiracao
    entrada_t: InstanteMs
    valor_centavos: int
    resultado: ResultadoOperacao | None
    payout: float | None
    preco_entrada: Decimal | None


@dataclass(frozen=True, slots=True)
class LinhaPrevia:
    numero: int  # linha do texto, a partir de 1
    colunas: list[str]
    valida: bool
    erros: list[str] = field(default_factory=list)
    duplicada: bool = False
    dados: OperacaoImportada | None = None
    # Mesmo ativo, direção e expiração a até 5 s de uma operação já registrada (ex.: "Entrei"):
    # só entra se o usuário confirmar.
    possivel_duplicada: bool = False


def chave_duplicado(
    entrada_t: int, simbolo: str, direcao: Direcao, valor: int
) -> tuple[object, ...]:
    return (entrada_t // 1000, simbolo, direcao, valor)


def _ler_linha(colunas: list[str], m: Mapeamento) -> tuple[OperacaoImportada | None, list[str]]:
    erros: list[str] = []

    def ler(nome: str, f: Callable[[str], object], msg: str) -> object:
        i = m.colunas.get(nome)
        if i is None:
            return None
        if i >= len(colunas):
            erros.append(f"{nome}: coluna {i + 1} ausente")
            return None
        texto = colunas[i]
        try:
            valor = f(texto)
        except Exception:  # uma célula ruim nunca derruba a importação
            valor = None
        if valor is None:
            erros.append(f"{msg}: {texto[:40]!r}")
        return valor

    horario = ler("horario", ler_horario, "Horário inválido")
    ativo = ler("ativo", ler_ativo, "Ativo não suportado (V1: BTC e ETH)")
    direcao = ler("direcao", ler_direcao, "Direção não reconhecida")
    valor = ler("valor", ler_valor_centavos, "Valor inválido (até R$ 1 milhão)")
    expiracao = ler("expiracao", ler_expiracao, "Expiração não suportada")
    if "expiracao" not in m.colunas:
        expiracao = EXPIRACAO_POR_ROTULO.get(m.expiracao_padrao or "")
        if expiracao is None:
            erros.append("Expiração: mapeie a coluna ou escolha uma expiração padrão")
    stake = valor if isinstance(valor, int) else None
    msg_resultado = (
        "Resultado não reconhecido"
        if m.resultado_tipo
        else "Resultado numérico: informe se a coluna é lucro líquido ou retorno bruto"
    )
    resultado = ler("resultado", lambda t: ler_resultado(t, m.resultado_tipo, stake), msg_resultado)
    payout = ler("payout", ler_payout, "Payout inválido (10% a 100%)")
    preco = ler("preco_entrada", ler_preco, "Preço de entrada inválido")
    if erros:
        return None, erros
    return (
        OperacaoImportada(
            simbolo=cast(str, ativo),
            direcao=cast(Direcao, direcao),
            expiracao=cast(Expiracao, expiracao),
            entrada_t=cast(int, horario),
            valor_centavos=cast(int, valor),
            resultado=resultado if isinstance(resultado, ResultadoOperacao) else None,
            payout=payout if isinstance(payout, float) else None,
            preco_entrada=preco if isinstance(preco, Decimal) else None,
        ),
        [],
    )


JANELA_POSSIVEL_DUPLICADA_MS = 5000


def linhas_de_dados(texto: str, cabecalho: bool) -> tuple[list[tuple[int, str]], int]:
    """(linhas com dados e o número da linha no texto, quantas passaram do limite). Linhas em
    branco (inclusive antes do cabeçalho) são puladas; o cabeçalho é a primeira não vazia."""
    linhas = [(n, li) for n, li in enumerate(texto.splitlines(), start=1) if li.strip()]
    if cabecalho:
        linhas = linhas[1:]
    return linhas[:LIMITE_LINHAS], max(0, len(linhas) - LIMITE_LINHAS)


def _possivel_duplicada(d: OperacaoImportada, existentes: Sequence[Operacao]) -> bool:
    return any(
        abs(o.entrada_t - d.entrada_t) <= JANELA_POSSIVEL_DUPLICADA_MS
        and (o.simbolo, o.direcao, o.expiracao) == (d.simbolo, d.direcao, d.expiracao)
        for o in existentes
    )


def previa(
    texto: str,
    m: Mapeamento,
    existentes: Sequence[Operacao],
    confirmar: Collection[int] = (),
) -> list[LinhaPrevia]:
    """Uma linha por linha de dados. ``confirmar``: números das linhas "possível duplicada"
    que o usuário confirmou."""
    vistos = {
        chave_duplicado(o.entrada_t, o.simbolo, o.direcao, o.valor_centavos) for o in existentes
    }
    saida: list[LinhaPrevia] = []
    for numero, linha in linhas_de_dados(texto, m.cabecalho)[0]:
        colunas = dividir_linha(linha)
        dados, erros = _ler_linha(colunas, m)
        duplicada = possivel = False
        if dados is not None:
            chave = chave_duplicado(dados.entrada_t, dados.simbolo, dados.direcao,
                                    dados.valor_centavos)  # fmt: skip
            duplicada = chave in vistos
            vistos.add(chave)
            if duplicada:
                erros = ["Duplicada (mesmo horário, ativo, direção e valor)"]
            elif _possivel_duplicada(dados, existentes):
                possivel = True
                if numero not in confirmar:
                    erros = [
                        "Possível duplicada: há uma operação sua no mesmo ativo, direção e "
                        "expiração a até 5 s. Confirme para importar mesmo assim."
                    ]
        valida = dados is not None and not duplicada and not erros
        saida.append(LinhaPrevia(numero, colunas[:20], valida, erros, duplicada, dados, possivel))
    return saida


@dataclass(frozen=True)
class ParserCorretora:
    nome: str
    descricao: str
    # Mapeamento conhecido do formato da corretora (None: o usuário mapeia as colunas).
    padrao: Mapeamento | None = None

    def mapeamento_padrao(self) -> Mapeamento | None:
        return self.padrao


PARSERS: dict[str, ParserCorretora] = {
    "generico": ParserCorretora("generico", "Tabela separada por tab, ';' ou espaços"),
    # TODO(exnova): mapeamento exato quando o cliente enviar a amostra do histórico.
    "exnova": ParserCorretora("exnova", "Exnova (formato exato pendente: use o mapeamento)"),
    "polarium": ParserCorretora("polarium", "Polarium (formato exato pendente: use o mapeamento)"),
}
