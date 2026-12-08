"""Sinais por expiração para ``/api/sinais``.

Enquanto nenhum modelo estiver aprovado (sem campeão no registro de modelos), toda expiração
devolve AGUARDAR com ``probabilidade: null`` (contrato v1). Com campeão registrado, continua
AGUARDAR até o motor de sinais ao vivo existir: nunca se mostra uma probabilidade que não
saiu do motor validado.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import cast

from sinais.api.esquemas import ExpiracaoRotulo, Sinal
from sinais.core.dominio import ROTULOS_EXPIRACAO, Direcao
from sinais.dados.modelos import decimal_texto
from sinais.logs import obter_logger
from sinais.operacoes.modelos import PUBLICO, SinalRegistrado

_log = obter_logger(__name__)

EXPIRACOES = cast(tuple[ExpiracaoRotulo, ...], tuple(ROTULOS_EXPIRACAO.values()))
MOTIVO_SEM_MODELO = "Nenhum modelo validado para esta expiração"
MOTIVO_SEM_MOTOR = "Modelo validado, mas o motor de sinais ao vivo ainda não está ativo"

type BuscaCampeao = Callable[[str, str], str | None]


def sinais_para(
    simbolo: str,
    expiracoes: Sequence[ExpiracaoRotulo],
    campeao: BuscaCampeao,
    publicos: Sequence[SinalRegistrado] = (),
    agora: int = 0,
) -> list[Sinal]:
    """Uma linha por expiração. Um sinal **público** não liquidado, ainda antes do vencimento,
    vira COMPRA/VENDA com a janela de entrada; sem ele, AGUARDAR. Sinais em modo sombra nunca
    chegam aqui (o chamador só passa ``modo == publico``)."""
    ativos = {
        ROTULOS_EXPIRACAO[s.expiracao]: s
        for s in publicos
        if s.modo == PUBLICO and s.resultado is None and s.simbolo == simbolo
        and agora < s.vencimento_t
    }  # fmt: skip
    saida = []
    for e in expiracoes:
        p = ativos.get(e)
        if p is not None:
            saida.append(
                Sinal(
                    expiracao=e,
                    direcao="COMPRA" if p.direcao is Direcao.COMPRA else "VENDA",
                    probabilidade=None,
                    n_validacao=None,
                    motivo=f"Sinal da estratégia aprovada {p.estrategia}",
                    janela_ate=p.janela_ate,
                    invalidacao=None,
                    modelo=p.estrategia,
                    tolerancia_preco=None if p.tolerancia is None else float(p.tolerancia),
                    preco_referencia=decimal_texto(p.preco_referencia),
                    vencimento_t=p.vencimento_t,
                )
            )
            continue
        versao = campeao(simbolo, e)
        saida.append(
            Sinal(
                expiracao=e,
                direcao="AGUARDAR",
                probabilidade=None,
                n_validacao=None,
                motivo=MOTIVO_SEM_MODELO if versao is None else MOTIVO_SEM_MOTOR,
                janela_ate=None,
                invalidacao=None,
                modelo=versao,
            )
        )
    return saida


def campeao_do_registro(pasta: str) -> BuscaCampeao:
    """Versão do campeão de ``sinais.modelos.registro`` (``None`` sem campeão ou sem pasta)."""
    from sinais.modelos.registro import Registro

    registro = Registro(pasta)

    def buscar(simbolo: str, expiracao: str) -> str | None:
        # Qualquer defeito no registro (arquivo ilegível, JSON quebrado ou fora do formato)
        # cai para AGUARDAR: nunca um sinal por engano, nunca um 500.
        try:
            dados = registro.campeao(simbolo, expiracao)
            versao = dados.get("versao") if isinstance(dados, dict) else None
            if dados is not None and not versao:
                raise ValueError("campeao.json sem versão")
        except Exception as erro:
            _log.error(
                "sinais.campeao_invalido",
                extra={
                    "campos": {
                        "simbolo": simbolo,
                        "expiracao": expiracao,
                        "erro": type(erro).__name__,
                    }
                },
            )
            return None
        return str(versao) if versao else None

    return buscar
