"""Contêiner das dependências da API: a fábrica do app recebe tudo pronto (testes injetam
dublês em memória; o processo de produção liga PostgreSQL e Redis)."""

from __future__ import annotations

from collections.abc import Callable, Coroutine
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from sinais.alertas.repositorio import RepositorioAlertas, RepositorioAlertasMemoria
from sinais.api.derivativos import LeitorDerivativos, LeitorDerivativosMemoria
from sinais.api.livro_ws import EstadoLivro
from sinais.api.sinais_ao_vivo import BuscaCampeao
from sinais.api.velas import GestorVelas
from sinais.api.ws_canais import Distribuidor, RedeIp
from sinais.aprender.progresso import RepositorioProgressoMemoria, ServicoAprender
from sinais.contas.admin import ServicoAdmin
from sinais.contas.servico import ServicoContas
from sinais.core.dominio import ATIVOS_V1, Ativo
from sinais.core.tempo import RelogioSistema
from sinais.diario.repositorio import RepositorioDiarioMemoria
from sinais.diario.servico import ServicoDiario
from sinais.ia_trader.armazem import RepositorioIA, RepositorioIAMemoria
from sinais.ia_trader.servico import FeedMemoria, LeitorFeed
from sinais.operacoes.repositorio import RepositorioSinais, RepositorioSinaisMemoria
from sinais.persistencia.analises import ArmazemAnalises, ArmazemAnalisesMemoria
from sinais.persistencia.consultas_mercado import ConsultasMercado
from sinais.treino.servico import ServicoTreino

if TYPE_CHECKING:
    from sinais.negocio.servicos import ServicosNegocio

NOMES_ATIVOS = {"BTCUSDT": "Bitcoin", "ETHUSDT": "Ethereum"}


async def _sem_payout(corretora: str, simbolo: str, expiracao: object) -> float | None:
    return None


def _diario_memoria() -> ServicoDiario:
    return ServicoDiario(RepositorioDiarioMemoria(), RelogioSistema(), lambda s: None, _sem_payout)


def _aprender_memoria() -> ServicoAprender:
    return ServicoAprender(RepositorioProgressoMemoria(), RelogioSistema())


type FonteEventos = Callable[["Servicos"], Coroutine[Any, Any, None]]


@dataclass
class Servicos:
    contas: ServicoContas
    admin: ServicoAdmin
    mercado: ConsultasMercado
    analises: ArmazemAnalises
    campeao: BuscaCampeao
    cookie_seguro: bool = True
    # Alertas do usuário e "Mente da IA" (admin): memória por padrão; PostgreSQL/Redis na API.
    alertas: RepositorioAlertas = field(default_factory=RepositorioAlertasMemoria)
    ia: RepositorioIA = field(default_factory=RepositorioIAMemoria)
    feed_ia: LeitorFeed = field(default_factory=FeedMemoria)
    # Painel "Situação agora" (última por símbolo); só plano com modo avançado.
    situacoes: ArmazemAnalises = field(default_factory=ArmazemAnalisesMemoria)
    # Livro de ofertas e negócios recentes (canais livro:/negocios:, modo avançado).
    livro: EstadoLivro = field(
        default_factory=lambda: EstadoLivro(tuple(a.simbolo for a in ATIVOS_V1))
    )
    # Derivativos da Binance Futures (GET /api/derivativos, modo avançado). Vazio = "sem dados".
    derivativos: LeitorDerivativos = field(default_factory=LeitorDerivativosMemoria)
    ws_verificacao_s: float = 5.0
    origens_permitidas: tuple[str, ...] = ()
    proxies_confiaveis: tuple[RedeIp, ...] = ()
    documentacao: bool = False
    ativos: tuple[Ativo, ...] = ATIVOS_V1
    distribuidor: Distribuidor = field(default_factory=Distribuidor)
    fonte_eventos: FonteEventos | None = None
    # Velas em formação (ticks) e tarefas de fundo supervisionadas pelo app.
    velas: GestorVelas | None = None
    tarefas: list[tuple[str, Callable[[], Coroutine[Any, Any, None]]]] = field(default_factory=list)
    # Sinais ao vivo (modo sombra e públicos) e diário de operações.
    sinais: RepositorioSinais = field(default_factory=RepositorioSinaisMemoria)
    diario: ServicoDiario = field(default_factory=_diario_memoria)
    # Respostas guardadas por pouco tempo (ex.: estatísticas públicas): chave → (instante, valor).
    cache: dict[str, tuple[float, Any]] = field(default_factory=dict)
    # Educação (Fase 12): cursos e modo treino. Sem ``treino``, as rotas de treino respondem 503.
    aprender: ServicoAprender = field(default_factory=_aprender_memoria)
    treino: ServicoTreino | None = None
    # Negócio (cadastro, pagamentos, LGPD, saúde). None: rotas do negócio respondem 503.
    negocio: ServicosNegocio | None = None
    # Telegram (Fase 19): ligação de conta, preferências e canal. None: rotas respondem 503.
    telegram: Any = None

    @property
    def simbolos(self) -> tuple[str, ...]:
        return tuple(a.simbolo for a in self.ativos)
