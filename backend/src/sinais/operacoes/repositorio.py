"""Porta de persistência dos sinais ao vivo + dublê em memória (mesmo contrato do PostgreSQL)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from decimal import Decimal
from typing import Protocol

from sinais.core.dominio import Expiracao
from sinais.core.tempo import InstanteMs
from sinais.operacoes.liquidacao import DECIDIDOS, ResultadoOperacao
from sinais.operacoes.modelos import (
    PUBLICO,
    Alerta,
    Contagem,
    EstadoEstrategia,
    EstatisticaPublica,
    Modo,
    NivelAlerta,
    NovoSinal,
    SinalRegistrado,
    novo_id,
    registrado,
)


class RepositorioSinais(Protocol):
    async def inserir(self, novo: NovoSinal) -> SinalRegistrado | None:
        """Grava; ``None`` se já há um sinal não liquidado da mesma estratégia × ativo ×
        expiração (um sinal ativo por combinação, design §12.7)."""
        ...

    async def publico_ativo(self, simbolo: str, expiracao: Expiracao) -> bool:
        """Existe sinal público não liquidado para o ativo × expiração (qualquer estratégia)."""
        ...

    async def pendentes(self, entrada_ate: InstanteMs) -> list[SinalRegistrado]:
        """Não liquidados cuja entrada simulada já passou (``entrada_t <= entrada_ate``)."""
        ...

    async def liquidar(
        self,
        id_: str,
        preco_entrada: Decimal | None,
        preco_final: Decimal | None,
        resultado: ResultadoOperacao,
        agora: InstanteMs,
    ) -> None: ...

    async def listar(
        self,
        modo: Modo | None,
        simbolos: Sequence[str] | None,
        inicio: InstanteMs | None,
        fim: InstanteMs | None,
        limite: int,
    ) -> list[SinalRegistrado]:
        """Do mais novo para o mais antigo (por ``decisao_t``); ``fim`` exclusivo."""
        ...

    async def resultados(
        self,
        estrategia: str,
        simbolo: str,
        expiracao: Expiracao,
        modo: Modo,
        n: int,
        desde: InstanteMs | None = None,
    ) -> list[ResultadoOperacao]:
        """Últimos ``n`` liquidados (decisão ``>= desde``), em ordem cronológica."""
        ...

    async def resumo(self) -> list[Contagem]:
        """Contagens por estratégia × ativo × expiração × modo e os últimos 100 decididos
        (agregado no banco: nada é truncado)."""
        ...

    async def estatisticas_publicas(self) -> list[EstatisticaPublica]:
        """Por ativo × expiração: sinais públicos decididos (WIN + LOSS)."""
        ...

    async def estado(
        self, estrategia: str, simbolo: str, expiracao: Expiracao
    ) -> EstadoEstrategia | None: ...

    async def definir_estado(self, estado: EstadoEstrategia) -> None: ...

    async def alertar(
        self,
        t: InstanteMs,
        nivel: NivelAlerta,
        estrategia: str,
        simbolo: str,
        expiracao: Expiracao,
        mensagem: str,
    ) -> None: ...

    async def alertas(self, limite: int) -> list[Alerta]:
        """Do mais novo para o mais antigo."""
        ...


class RepositorioSinaisMemoria:
    def __init__(self) -> None:
        self._sinais: dict[str, SinalRegistrado] = {}
        self._estados: dict[tuple[str, str, Expiracao], EstadoEstrategia] = {}
        self._alertas: list[Alerta] = []

    async def inserir(self, novo: NovoSinal) -> SinalRegistrado | None:
        for s in self._sinais.values():
            if novo.resultado is not None or s.resultado is not None:
                continue
            if (s.estrategia, s.simbolo, s.expiracao) == (
                novo.estrategia,
                novo.simbolo,
                novo.expiracao,
            ):
                return None
            if novo.modo == PUBLICO and s.modo == PUBLICO:
                if (s.simbolo, s.expiracao) == (novo.simbolo, novo.expiracao):
                    return None
        r = registrado(novo_id(novo.decisao_t), novo)
        self._sinais[r.id] = r
        return r

    async def publico_ativo(self, simbolo: str, expiracao: Expiracao) -> bool:
        return any(
            s.resultado is None
            and s.modo == PUBLICO
            and s.simbolo == simbolo
            and s.expiracao == expiracao
            for s in self._sinais.values()
        )

    async def pendentes(self, entrada_ate: InstanteMs) -> list[SinalRegistrado]:
        return sorted(
            (
                s
                for s in self._sinais.values()
                if s.resultado is None and s.entrada_t <= entrada_ate
            ),
            key=lambda s: (s.vencimento_t, s.id),
        )

    async def liquidar(
        self,
        id_: str,
        preco_entrada: Decimal | None,
        preco_final: Decimal | None,
        resultado: ResultadoOperacao,
        agora: InstanteMs,
    ) -> None:
        s = self._sinais[id_]
        if s.resultado is None:
            self._sinais[id_] = replace(
                s,
                preco_entrada=preco_entrada,
                preco_final=preco_final,
                resultado=resultado,
                liquidado_em=agora,
            )

    async def listar(
        self,
        modo: Modo | None,
        simbolos: Sequence[str] | None,
        inicio: InstanteMs | None,
        fim: InstanteMs | None,
        limite: int,
    ) -> list[SinalRegistrado]:
        lista = [
            s
            for s in self._sinais.values()
            if (modo is None or s.modo == modo)
            and (simbolos is None or s.simbolo in simbolos)
            and (inicio is None or s.decisao_t >= inicio)
            and (fim is None or s.decisao_t < fim)
        ]
        lista.sort(key=lambda s: (s.decisao_t, s.id), reverse=True)
        return lista[:limite]

    async def resultados(
        self,
        estrategia: str,
        simbolo: str,
        expiracao: Expiracao,
        modo: Modo,
        n: int,
        desde: InstanteMs | None = None,
    ) -> list[ResultadoOperacao]:
        lista = sorted(
            (
                s
                for s in self._sinais.values()
                if s.resultado is not None
                and (desde is None or s.decisao_t >= desde)
                and (s.estrategia, s.simbolo, s.expiracao, s.modo)
                == (estrategia, simbolo, expiracao, modo)
            ),
            key=lambda s: (s.vencimento_t, s.id),
        )
        return [s.resultado for s in lista[-n:] if s.resultado is not None]

    async def resumo(self) -> list[Contagem]:
        grupos: dict[tuple[str, str, Expiracao, Modo], list[SinalRegistrado]] = {}
        for s in self._sinais.values():
            grupos.setdefault((s.estrategia, s.simbolo, s.expiracao, s.modo), []).append(s)
        saida = []
        for (estrategia, simbolo, expiracao, modo), lista in sorted(grupos.items()):
            por: dict[str, int] = {}
            for s in lista:
                chave = s.resultado.value if s.resultado is not None else "PENDENTE"
                por[chave] = por.get(chave, 0) + 1
            decididos = sorted(
                (s for s in lista if s.resultado in DECIDIDOS), key=lambda s: (s.vencimento_t, s.id)
            )[-100:]
            win = sum(1 for s in decididos if s.resultado is ResultadoOperacao.WIN)
            saida.append(Contagem(estrategia, simbolo, expiracao, modo, por, len(decididos), win))
        return saida

    async def estatisticas_publicas(self) -> list[EstatisticaPublica]:
        grupos: dict[tuple[str, Expiracao], list[SinalRegistrado]] = {}
        for s in self._sinais.values():
            if s.modo == PUBLICO and s.resultado in DECIDIDOS:
                grupos.setdefault((s.simbolo, s.expiracao), []).append(s)
        return [
            EstatisticaPublica(
                simbolo,
                expiracao,
                len(g),
                sum(1 for s in g if s.resultado is ResultadoOperacao.WIN),
                min(s.decisao_t for s in g),
                max(s.decisao_t for s in g),
            )  # fmt: skip
            for (simbolo, expiracao), g in sorted(grupos.items())
        ]

    async def estado(
        self, estrategia: str, simbolo: str, expiracao: Expiracao
    ) -> EstadoEstrategia | None:
        return self._estados.get((estrategia, simbolo, expiracao))

    async def definir_estado(self, estado: EstadoEstrategia) -> None:
        self._estados[(estado.estrategia, estado.simbolo, estado.expiracao)] = estado

    async def alertar(
        self,
        t: InstanteMs,
        nivel: NivelAlerta,
        estrategia: str,
        simbolo: str,
        expiracao: Expiracao,
        mensagem: str,
    ) -> None:
        self._alertas.append(
            Alerta(len(self._alertas) + 1, t, nivel, estrategia, simbolo, expiracao, mensagem)
        )

    async def alertas(self, limite: int) -> list[Alerta]:
        return sorted(self._alertas, key=lambda a: (a.t, a.id), reverse=True)[:limite]
