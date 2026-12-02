"""Conteúdo dos cursos: trilhas, aulas (Markdown com cabeçalho JSON) e figuras (JSON).

Formato de uma aula (``conteudo/aulas/<id>.md``)::

    ---
    {"id": "...", "trilha": "iniciante", "ordem": 1, "titulo": "...", "versao": 1, ...}
    ---
    ## Texto em Markdown (subconjunto: títulos, parágrafos, listas, tabelas, citações)

    [[figura:id-da-figura]]

O cabeçalho traz objetivos, resumo (cartão), fontes e quiz com gabarito. O gabarito **nunca** sai
na versão pública da aula (``aula_publica``): o quiz é corrigido no servidor.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

PASTA_PADRAO = Path(__file__).resolve().parent / "conteudo"
NIVEIS = ("iniciante", "intermediario", "avancado")
type Nivel = Literal["iniciante", "intermediario", "avancado"]
NOTA_MINIMA = 0.7
_FIGURA = re.compile(r"^\[\[figura:([a-z0-9-]+)\]\]$", re.MULTILINE)
_ID = r"^[a-z0-9]+(-[a-z0-9]+)*$"


class ErroConteudo(Exception):
    """Conteúdo malformado: o arquivo e o motivo vão na mensagem."""


class _Modelo(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# ------------------------------------------------------------------ figuras
type Cor = Literal["alta", "baixa", "ouro", "neutro", "info", "alerta"]
type Painel = Literal["preco", "rsi", "volume"]


class Linha(_Modelo):
    tipo: Literal["linha"]
    preco: float
    rotulo: str = ""
    cor: Cor = "ouro"
    tracejada: bool = False
    painel: Painel = "preco"


class Zona(_Modelo):
    tipo: Literal["zona"]
    de: float
    ate: float
    rotulo: str = ""
    cor: Cor = "ouro"


class Vertical(_Modelo):
    tipo: Literal["vertical"]
    i: int
    rotulo: str = ""
    cor: Cor = "neutro"


class Seta(_Modelo):
    tipo: Literal["seta"]
    i: int
    direcao: Literal["cima", "baixo"]
    rotulo: str = ""
    cor: Cor | None = None


class Rotulo(_Modelo):
    tipo: Literal["rotulo"]
    i: int
    preco: float
    texto: str
    cor: Cor = "neutro"
    painel: Painel = "preco"


class Pivo(_Modelo):
    tipo: Literal["pivo"]
    i: int
    lado: Literal["topo", "fundo"]
    texto: str = ""


class Segmento(_Modelo):
    tipo: Literal["segmento"]
    i1: int
    p1: float
    i2: int
    p2: float
    rotulo: str = ""
    cor: Cor = "ouro"
    tracejada: bool = False
    painel: Painel = "preco"


class Quebra(_Modelo):
    """Rompimento de estrutura: linha do pivô (``i_pivo``) até o candle que rompe."""

    tipo: Literal["quebra"]
    i_pivo: int
    i_rompe: int
    preco: float
    texto: Literal["BOS", "CHoCH"]
    cor: Cor = "ouro"


type Anotacao = Annotated[
    Linha | Zona | Vertical | Seta | Rotulo | Pivo | Segmento | Quebra,
    Field(discriminator="tipo"),
]


class Indicador(_Modelo):
    tipo: Literal["ema", "bollinger", "vwap"]
    periodo: int = Field(default=20, ge=2, le=200)


class OrigemReal(_Modelo):
    fonte: Literal["Binance"]
    simbolo: str
    tg: str
    inicio_utc: str


class Figura(_Modelo):
    id: Annotated[str, Field(pattern=_ID)]
    titulo: str = Field(min_length=3)
    legenda: str = Field(min_length=10)
    origem: Literal["ilustrativo"] | OrigemReal
    # [o, h, l, c, v] por candle; ``None`` = espaço vazio (separa exemplos lado a lado).
    candles: list[tuple[float, float, float, float, float] | None] = Field(min_length=2)
    anotacoes: list[Anotacao] = []
    indicadores: list[Indicador] = []
    painel: Literal["rsi", "volume"] | None = None

    @model_validator(mode="after")
    def _coerente(self) -> Figura:
        n = len(self.candles)
        for i, c in enumerate(self.candles):
            if c is None:
                continue
            o, h, lo, f, v = c
            if not (h >= max(o, f) and lo <= min(o, f) and lo > 0 and v >= 0):
                raise ValueError(f"candle {i} incoerente (h ≥ máx(o,c), l ≤ mín(o,c), l > 0)")
        for a in self.anotacoes:
            nomes = ("i", "i1", "i2", "i_pivo", "i_rompe")
            indices = [getattr(a, nome) for nome in nomes if hasattr(a, nome)]
            if any(not 0 <= i < n for i in indices):
                raise ValueError(f"anotação {a.tipo} fora do gráfico (0..{n - 1})")
            painel = getattr(a, "painel", "preco")
            if painel != "preco" and painel != self.painel:
                raise ValueError(f"anotação {a.tipo} num painel que a figura não tem")
        return self


# -------------------------------------------------------------------- aulas
class Fonte(_Modelo):
    titulo: str = Field(min_length=3)
    editora: str = Field(min_length=2)
    url: Annotated[str, Field(pattern=r"^https://[^\s]+$")]


class Pergunta(_Modelo):
    pergunta: str = Field(min_length=10)
    alternativas: list[str] = Field(min_length=3, max_length=5)
    correta: int
    explicacao: str = Field(min_length=20)

    @model_validator(mode="after")
    def _gabarito(self) -> Pergunta:
        if not 0 <= self.correta < len(self.alternativas):
            raise ValueError("índice da alternativa correta fora das alternativas")
        if len(set(self.alternativas)) != len(self.alternativas):
            raise ValueError("alternativas repetidas")
        return self


class Cabecalho(_Modelo):
    id: Annotated[str, Field(pattern=_ID)]
    trilha: Nivel
    ordem: int = Field(ge=1)
    titulo: str = Field(min_length=5)
    descricao: str = Field(min_length=20)
    versao: int = Field(ge=1)
    atualizado_em: Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}$")]
    minutos: int = Field(ge=3, le=60)
    objetivos: list[str] = Field(min_length=2)
    termos: list[str] = []
    resumo: list[str] = Field(min_length=3, max_length=8)
    fontes: list[Fonte] = Field(min_length=2)
    quiz: list[Pergunta] = Field(min_length=4, max_length=8)

    @field_validator("fontes")
    @classmethod
    def _fontes_unicas(cls, v: list[Fonte]) -> list[Fonte]:
        if len({f.url for f in v}) != len(v):
            raise ValueError("fonte repetida")
        return v


@dataclass(frozen=True, slots=True)
class Aula:
    cabecalho: Cabecalho
    corpo: str
    figuras: tuple[str, ...]

    @property
    def id(self) -> str:
        return self.cabecalho.id


class Trilha(_Modelo):
    id: Nivel
    titulo: str
    descricao: str
    aulas: list[str] = Field(min_length=1)


class Trilhas(_Modelo):
    trilhas: list[Trilha] = Field(min_length=3, max_length=3)


@dataclass(frozen=True)
class Catalogo:
    trilhas: tuple[Trilha, ...]
    aulas: dict[str, Aula]
    figuras: dict[str, Figura]

    def trilha_da_aula(self, aula_id: str) -> Trilha:
        return next(t for t in self.trilhas if aula_id in t.aulas)

    def vizinhas(self, aula_id: str) -> tuple[str | None, str | None]:
        ordem = [a for t in self.trilhas for a in t.aulas]
        i = ordem.index(aula_id)
        return (ordem[i - 1] if i > 0 else None, ordem[i + 1] if i + 1 < len(ordem) else None)


def ler_aula(texto: str, nome: str = "?") -> Aula:
    if not texto.startswith("---\n"):
        raise ErroConteudo(f"{nome}: falta o cabeçalho (--- JSON ---)")
    fim = texto.find("\n---\n", 4)
    if fim < 0:
        raise ErroConteudo(f"{nome}: cabeçalho sem fechamento (---)")
    try:
        cab = Cabecalho.model_validate(json.loads(texto[4:fim]))
    except (json.JSONDecodeError, ValidationError) as erro:
        raise ErroConteudo(f"{nome}: cabeçalho inválido: {erro}") from None
    corpo = texto[fim + 5 :].strip() + "\n"
    if "## Erros comuns" not in corpo:
        raise ErroConteudo(f"{nome}: falta a seção '## Erros comuns'")
    if len(corpo.split()) < 300:
        raise ErroConteudo(f"{nome}: aula curta demais (mínimo 300 palavras)")
    return Aula(cab, corpo, tuple(_FIGURA.findall(corpo)))


def carregar_catalogo(pasta: Path = PASTA_PADRAO) -> Catalogo:
    """Lê e valida todo o conteúdo. Qualquer inconsistência levanta ``ErroConteudo``."""
    try:
        trilhas = Trilhas.model_validate_json((pasta / "trilhas.json").read_text("utf-8"))
    except (OSError, ValidationError) as erro:
        raise ErroConteudo(f"trilhas.json: {erro}") from None
    figuras: dict[str, Figura] = {}
    for arq in sorted((pasta / "figuras").glob("*.json")):
        try:
            fig = Figura.model_validate_json(arq.read_text("utf-8"))
        except ValidationError as erro:
            raise ErroConteudo(f"{arq.name}: {erro}") from None
        if arq.stem != fig.id:
            raise ErroConteudo(f"{arq.name}: o nome do arquivo deve ser o id ({fig.id})")
        figuras[fig.id] = fig
    aulas: dict[str, Aula] = {}
    for arq in sorted((pasta / "aulas").glob("*.md")):
        aula = ler_aula(arq.read_text("utf-8"), arq.name)
        if arq.stem != aula.id:
            raise ErroConteudo(f"{arq.name}: o nome do arquivo deve ser o id ({aula.id})")
        faltando = [f for f in aula.figuras if f not in figuras]
        if faltando:
            raise ErroConteudo(f"{arq.name}: figuras inexistentes {faltando}")
        aulas[aula.id] = aula
    listadas = [a for t in trilhas.trilhas for a in t.aulas]
    if len(set(listadas)) != len(listadas):
        raise ErroConteudo("trilhas.json: aula repetida")
    if set(listadas) != set(aulas):
        raise ErroConteudo(
            f"trilhas.json não bate com as aulas: sem arquivo {set(listadas) - set(aulas)}, "
            f"fora das trilhas {set(aulas) - set(listadas)}"
        )
    if [t.id for t in trilhas.trilhas] != list(NIVEIS):
        raise ErroConteudo("trilhas.json: a ordem deve ser iniciante, intermediario, avancado")
    for t in trilhas.trilhas:
        for posicao, aula_id in enumerate(t.aulas, start=1):
            cab = aulas[aula_id].cabecalho
            if cab.trilha != t.id or cab.ordem != posicao:
                raise ErroConteudo(f"{aula_id}: trilha/ordem não batem com trilhas.json")
    return Catalogo(tuple(trilhas.trilhas), aulas, figuras)


@cache
def catalogo_padrao() -> Catalogo:
    return carregar_catalogo()


# ---------------------------------------------------------------- correção
@dataclass(frozen=True, slots=True)
class Correcao:
    acertos: int
    total: int
    gabarito: tuple[int, ...]
    explicacoes: tuple[str, ...]

    @property
    def nota(self) -> float:
        return self.acertos / self.total

    @property
    def aprovada(self) -> bool:
        return self.nota >= NOTA_MINIMA


def corrigir(aula: Aula, respostas: list[int]) -> Correcao:
    quiz = aula.cabecalho.quiz
    if len(respostas) != len(quiz):
        raise ValueError(f"esperadas {len(quiz)} respostas")
    for r, p in zip(respostas, quiz, strict=True):
        if not 0 <= r < len(p.alternativas):
            raise ValueError("alternativa inexistente")
    acertos = sum(r == p.correta for r, p in zip(respostas, quiz, strict=True))
    return Correcao(
        acertos, len(quiz), tuple(p.correta for p in quiz), tuple(p.explicacao for p in quiz)
    )
