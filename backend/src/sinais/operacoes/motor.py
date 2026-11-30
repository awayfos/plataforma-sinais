"""Motor de sinais ao vivo: roda as estratégias no fechamento de cada 1m e grava **todo**
candidato (design §12.5–§12.7).

Modo ``publico`` só quando a estratégia não é só-sombra, está aprovada (registro) e não foi
desligada pelo monitor, e ainda não há outro público ativo no mesmo ativo × expiração; senão
``sombra`` (visível só para o admin). Janela de entrada pela regra da corretora; tolerância de
preço = 0,5 × ATR(14) de 1m (Fase 6b §7).
"""

from __future__ import annotations

import asyncio
import math
from collections.abc import Callable, Sequence
from decimal import Decimal

from sinais.analise.indicadores import atr
from sinais.analise.quadro import para_quadro
from sinais.core.dominio import ROTULOS_EXPIRACAO, Expiracao
from sinais.corretoras.regras import EXNOVA, PerfilCorretora
from sinais.dados.modelos import Candle
from sinais.logs import obter_logger
from sinais.operacoes.estrategias import Estrategia
from sinais.operacoes.janela import janela_do_sinal
from sinais.operacoes.modelos import PUBLICO, SOMBRA, Modo, NovoSinal, SinalRegistrado
from sinais.operacoes.repositorio import RepositorioSinais

_log = obter_logger(__name__)
_M = 60_000
K_TOLERANCIA = 0.5
N_ATR = 14

# (estratégia, símbolo, rótulo da expiração) → aprovada para sinal público
type Aprovada = Callable[[str, str, str], bool]


def tolerancia_atr(velas: Sequence[Candle], k: float = K_TOLERANCIA) -> Decimal | None:
    if len(velas) <= N_ATR:
        return None
    valor = float(atr(para_quadro(list(velas)[-(N_ATR * 10) :]), N_ATR).iloc[-1])
    if not math.isfinite(valor) or valor <= 0:
        return None
    return Decimal(str(round(k * valor, 8)))


class MotorSinais:
    def __init__(
        self,
        estrategias: Sequence[Estrategia],
        repo: RepositorioSinais,
        aprovada: Aprovada,
        perfil: PerfilCorretora = EXNOVA,
    ) -> None:
        self._estrategias = list(estrategias)
        self._repo = repo
        self._aprovada = aprovada
        self._perfil = perfil

    async def processar(self, simbolo: str, velas: Sequence[Candle]) -> list[SinalRegistrado]:
        if not velas:
            return []
        decisao = velas[-1].abertura + _M
        preco = velas[-1].fechamento
        tolerancia = tolerancia_atr(velas)
        gravados: list[SinalRegistrado] = []
        for est in self._estrategias:
            try:
                candidatos = await asyncio.to_thread(est.avaliar, simbolo, velas)
            except Exception as erro:
                _log.error(
                    "motor_sinais.estrategia_falhou",
                    extra={"campos": {"estrategia": est.nome, "erro": type(erro).__name__}},
                )
                continue
            for c in candidatos:
                janela = janela_do_sinal(decisao, c.expiracao, self._perfil.regras[c.expiracao])
                if janela is None:
                    continue
                modo = await self._modo(est, c.estrategia, simbolo, c.expiracao)
                r = await self._repo.inserir(
                    NovoSinal(
                        estrategia=c.estrategia,
                        simbolo=simbolo,
                        direcao=c.direcao,
                        expiracao=c.expiracao,
                        decisao_t=decisao,
                        janela_ate=janela.janela_ate,
                        preco_referencia=preco,
                        tolerancia=tolerancia,
                        vencimento_t=janela.vencimento_t,
                        modo=modo,
                    )
                )
                if r is not None:
                    gravados.append(r)
        return gravados

    async def _modo(self, est: Estrategia, nome: str, simbolo: str, expiracao: Expiracao) -> Modo:
        if est.so_sombra or not self._aprovada(nome, simbolo, ROTULOS_EXPIRACAO[expiracao]):
            return SOMBRA
        estado = await self._repo.estado(nome, simbolo, expiracao)
        if estado is not None and not estado.ligada:
            return SOMBRA
        if await self._repo.publico_ativo(simbolo, expiracao):
            return SOMBRA
        return PUBLICO
