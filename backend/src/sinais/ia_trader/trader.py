"""Decisão do trader mental: pensamento estruturado + ordens de paper trading.

Puro e determinístico: mesmas entradas e pesos, mesma saída. A entrada de preço ao vivo e a
liquidação ficam fora (ver ``processos.ia_trader`` e ``operacoes.liquidador``): aqui só se decide
e se explica. Horários dos textos em UTC."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Literal

from sinais.core.dominio import Direcao, Expiracao
from sinais.corretoras.regras import EXNOVA
from sinais.ia_trader.pesos import Contribuicao, Pesos, pontuar, prob_prevista
from sinais.ia_trader.razoes import extrair_razoes, leitura_do_momento, vetar
from sinais.operacoes.janela import plano_entrada

if TYPE_CHECKING:
    from sinais.api.esquemas import Analise, SituacoesAgora

ESTRATEGIA = "ia_trader"
EXPIRACOES = (Expiracao.M15, Expiracao.M5)  # 15m principal; 5m também


def _hhmm(t_ms: int) -> str:
    return datetime.fromtimestamp(t_ms / 1000, tz=UTC).strftime("%H:%M")


def _fmt(x: float) -> str:
    return f"{x:.2f}".replace(".", ",")


@dataclass(frozen=True, slots=True)
class Ordem:
    expiracao: Expiracao
    direcao: Direcao
    decisao_t: int
    entrada_t: int
    vencimento_t: int
    janela_ate: int
    preco_referencia: Decimal
    p_prevista: float


@dataclass(frozen=True, slots=True)
class Pensamento:
    t: int  # decisão (fechamento do candle de 1m)
    simbolo: str
    decisao: Literal["opera", "observa", "veta"]
    direcao: int  # −1 vender, +1 comprar, 0 nenhuma
    pontuacao: float
    limiar: float
    pesos_versao: int
    contexto: str
    razoes: tuple[dict[str, Any], ...]  # id, texto, sinal, forca, peso, contribuicao
    texto: str


_ROTULO = {Expiracao.M15: "15m", Expiracao.M5: "5m"}


def _textos(cs: list[Contribuicao], lado: int) -> list[str]:
    """Textos das razões de um lado; as tendências por tempo gráfico viram uma frase só."""
    if lado == 0:
        return []
    tempos = [
        c.razao.id.removeprefix("tendencia_")
        for c in cs
        if c.razao.id.startswith("tendencia_") and c.razao.sinal == lado
    ]
    saida = (
        [f"tendência de {'alta' if lado > 0 else 'baixa'} em {'/'.join(tempos)}"] if tempos else []
    )
    saida += [
        c.razao.texto
        for c in cs
        if c.razao.sinal == lado and not c.razao.id.startswith("tendencia_")
    ]
    return saida


class TraderMental:
    def __init__(self, pesos: Pesos, expiracoes: Sequence[Expiracao] = EXPIRACOES) -> None:
        self.pesos = pesos
        self._expiracoes = tuple(expiracoes)

    def avaliar(
        self,
        simbolo: str,
        decisao_t: int,
        preco: Decimal,
        analise: Analise,
        situacoes: SituacoesAgora | None,
        sombra: Sequence[tuple[str, int]] = (),
    ) -> tuple[Pensamento, list[Ordem]]:
        razoes = extrair_razoes(analise, situacoes, sombra)
        score, cs = pontuar(razoes, self.pesos)
        limiar = self.pesos.limiar
        lado = 1 if score > 0 else -1 if score < 0 else 0
        veto = vetar(analise)
        decisao: Literal["opera", "observa", "veta"] = (
            "veta" if veto else "opera" if lado != 0 and abs(score) >= limiar else "observa"
        )
        quando = _hhmm(decisao_t)
        contexto = leitura_do_momento(analise)
        ordens: list[Ordem] = []
        if decisao == "opera":
            p = prob_prevista(abs(score), limiar)
            for exp in self._expiracoes:
                plano = plano_entrada(decisao_t, EXNOVA.regras[exp])
                if not plano.valida:
                    continue
                ordens.append(
                    Ordem(
                        exp,
                        Direcao.COMPRA if lado > 0 else Direcao.VENDA,
                        decisao_t,
                        plano.entrada_t,
                        plano.vencimento_t,
                        plano.janela_ate,
                        preco,
                        p,
                    )
                )
            if not ordens:
                decisao = "observa"
        texto = self._texto(decisao, quando, lado, cs, score, limiar, ordens, veto, contexto)
        pens = Pensamento(
            decisao_t,
            simbolo,
            decisao,
            lado if decisao == "opera" else 0,
            round(score, 4),
            limiar,
            self.pesos.versao,
            contexto,
            tuple(
                {
                    "id": c.razao.id,
                    "texto": c.razao.texto,
                    "sinal": c.razao.sinal,
                    "forca": c.razao.forca,
                    "peso": round(c.peso, 4),
                    "contribuicao": round(c.contribuicao, 4),
                }
                for c in cs
            ),
            texto,
        )
        return pens, ordens

    @staticmethod
    def _texto(
        decisao: str,
        quando: str,
        lado: int,
        cs: list[Contribuicao],
        score: float,
        limiar: float,
        ordens: list[Ordem],
        veto: str | None,
        contexto: str,
    ) -> str:
        a_favor = _textos(cs, lado)
        contra = _textos(cs, -lado)
        if decisao == "veta":
            return f"{quando} — não opero: {veto}. Contexto: {contexto}"
        if decisao == "opera":
            verbo = "vender" if lado < 0 else "comprar"
            venc = " e ".join(f"{_hhmm(o.vencimento_t)} ({_ROTULO[o.expiracao]})" for o in ordens)
            frase = f"{quando} — vou {verbo} para {venc}: {'; '.join(a_favor)}"
            if contra:
                frase += f"; contra: {'; '.join(contra)}"
            return frase
        return (
            f"{quando} — observando: pontuação {_fmt(abs(score))} abaixo do limiar {_fmt(limiar)}"
            f" ({contexto})"
        )
