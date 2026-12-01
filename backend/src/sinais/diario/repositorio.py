"""Porta de persistência do diário + dublê em memória (mesmo contrato do PostgreSQL).

Toda leitura e escrita de cliente recebe o ``usuario_id`` da sessão e filtra por ele: a
operação de outro usuário se comporta como inexistente. ``pendentes_binance`` e
``operacoes_consentidas`` são de uso do sistema (liquidador e agregado anonimizado do admin).
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping
from dataclasses import replace
from decimal import Decimal
from typing import Any, Protocol

from sinais.core.tempo import InstanteMs
from sinais.diario.modelos import NovaOperacao, Operacao, Preferencias, Print, operacao_de
from sinais.operacoes.liquidacao import ResultadoOperacao

# Campos que ``atualizar`` aceita (o resto é fixo depois de criado).
CAMPOS_EDITAVEIS = frozenset({
    "simbolo", "direcao", "expiracao", "corretora", "entrada_t", "vencimento_t", "preco_entrada",
    "valor_centavos", "payout", "nota", "setup", "print_id", "resultado", "resultado_fonte",
    "preco_entrada_binance", "preco_final",
})  # fmt: skip


class RepositorioDiario(Protocol):
    async def inserir(self, nova: NovaOperacao) -> Operacao: ...

    async def obter(self, usuario_id: int, id_: int) -> Operacao | None: ...

    async def listar(
        self, usuario_id: int, inicio: InstanteMs | None = None, fim: InstanteMs | None = None
    ) -> list[Operacao]:
        """Do mais novo para o mais antigo por ``entrada_t``; ``fim`` exclusivo."""
        ...

    async def atualizar(
        self, usuario_id: int, id_: int, campos: Mapping[str, Any]
    ) -> Operacao | None: ...

    async def apagar(self, usuario_id: int, id_: int) -> bool:
        """Apaga a operação e o print dela quando nenhuma outra operação o usa."""
        ...

    async def inserir_lote_exclusivo(
        self, usuario_id: int, preparar: Callable[[list[Operacao]], list[NovaOperacao]]
    ) -> list[Operacao]:
        """Numa transação, com trava exclusiva por usuário: lê as operações do usuário, chama
        ``preparar`` (dedupe) e grava o lote inteiro (ou nada)."""
        ...

    async def apagar_print(self, usuario_id: int, id_: int) -> bool: ...

    async def uso_prints(self, usuario_id: int) -> tuple[int, int]:
        """(quantidade, bytes) dos prints do usuário."""
        ...

    async def apagar_prints_orfaos(self, antes_de: InstanteMs) -> int:
        """Apaga prints criados antes de ``antes_de`` que nenhuma operação usa."""
        ...

    async def apagar_tudo(self, usuario_id: int) -> int:
        """Apaga operações, prints e preferências do usuário (LGPD). Devolve as operações."""
        ...

    async def pendentes_binance(self, vencidas_ate: InstanteMs) -> list[Operacao]: ...

    async def liquidar(
        self,
        id_: int,
        preco_entrada_binance: Decimal | None,
        preco_final: Decimal | None,
        resultado: ResultadoOperacao,
    ) -> None:
        """Só grava se a operação ainda não tem resultado (nunca sobrescreve o manual)."""
        ...

    async def salvar_print(
        self, usuario_id: int, tipo: str, dados: bytes, agora: InstanteMs
    ) -> Print: ...

    async def obter_print(self, usuario_id: int, id_: int) -> tuple[Print, bytes] | None: ...

    async def listar_prints(self, usuario_id: int) -> list[Print]: ...

    async def preferencias(self, usuario_id: int) -> Preferencias: ...

    async def salvar_preferencias(self, usuario_id: int, p: Preferencias) -> None: ...

    async def operacoes_consentidas(self) -> list[Operacao]:
        """Operações de quem consentiu com o uso anonimizado (só para agregados)."""
        ...


class RepositorioDiarioMemoria:
    def __init__(self) -> None:
        self._ops: dict[int, Operacao] = {}
        self._prints: dict[int, tuple[Print, bytes]] = {}
        self._prefs: dict[int, Preferencias] = {}
        self._seq = 0
        self._seq_print = 0
        self._travas: dict[int, asyncio.Lock] = {}

    async def inserir(self, nova: NovaOperacao) -> Operacao:
        self._seq += 1
        o = operacao_de(self._seq, nova)
        self._ops[o.id] = o
        return o

    async def obter(self, usuario_id: int, id_: int) -> Operacao | None:
        o = self._ops.get(id_)
        return o if o is not None and o.usuario_id == usuario_id else None

    async def listar(
        self, usuario_id: int, inicio: InstanteMs | None = None, fim: InstanteMs | None = None
    ) -> list[Operacao]:
        lista = [
            o
            for o in self._ops.values()
            if o.usuario_id == usuario_id
            and (inicio is None or o.entrada_t >= inicio)
            and (fim is None or o.entrada_t < fim)
        ]
        return sorted(lista, key=lambda o: (o.entrada_t, o.id), reverse=True)

    async def atualizar(
        self, usuario_id: int, id_: int, campos: Mapping[str, Any]
    ) -> Operacao | None:
        o = await self.obter(usuario_id, id_)
        if o is None:
            return None
        invalidos = set(campos) - CAMPOS_EDITAVEIS
        if invalidos:
            raise ValueError(f"campos não editáveis: {sorted(invalidos)}")
        novo = replace(o, **campos)
        self._ops[id_] = novo
        return novo

    async def apagar(self, usuario_id: int, id_: int) -> bool:
        o = await self.obter(usuario_id, id_)
        if o is None:
            return False
        del self._ops[id_]
        if o.print_id is not None and not any(x.print_id == o.print_id for x in self._ops.values()):
            self._prints.pop(o.print_id, None)
        return True

    async def inserir_lote_exclusivo(
        self, usuario_id: int, preparar: Callable[[list[Operacao]], list[NovaOperacao]]
    ) -> list[Operacao]:
        async with self._travas.setdefault(usuario_id, asyncio.Lock()):
            existentes = await self.listar(usuario_id)
            await asyncio.sleep(0)  # deixa outra importação tentar entrar (teste de corrida)
            return [await self.inserir(n) for n in preparar(existentes)]

    async def apagar_print(self, usuario_id: int, id_: int) -> bool:
        if await self.obter_print(usuario_id, id_) is None:
            return False
        del self._prints[id_]
        for i, o in list(self._ops.items()):
            if o.print_id == id_:
                self._ops[i] = replace(o, print_id=None)
        return True

    async def uso_prints(self, usuario_id: int) -> tuple[int, int]:
        meus = [p for p, _ in self._prints.values() if p.usuario_id == usuario_id]
        return len(meus), sum(p.tamanho for p in meus)

    async def apagar_prints_orfaos(self, antes_de: InstanteMs) -> int:
        usados = {o.print_id for o in self._ops.values()}
        orfaos = [
            i for i, (p, _) in self._prints.items() if p.criado_em < antes_de and i not in usados
        ]
        for i in orfaos:
            del self._prints[i]
        return len(orfaos)

    async def apagar_tudo(self, usuario_id: int) -> int:
        ids = [i for i, o in self._ops.items() if o.usuario_id == usuario_id]
        for i in ids:
            del self._ops[i]
        for i in [i for i, (p, _) in self._prints.items() if p.usuario_id == usuario_id]:
            del self._prints[i]
        self._prefs.pop(usuario_id, None)
        return len(ids)

    async def pendentes_binance(self, vencidas_ate: InstanteMs) -> list[Operacao]:
        return sorted(
            (
                o
                for o in self._ops.values()
                if o.resultado is None and o.vencimento_t <= vencidas_ate
            ),
            key=lambda o: (o.vencimento_t, o.id),
        )

    async def liquidar(
        self,
        id_: int,
        preco_entrada_binance: Decimal | None,
        preco_final: Decimal | None,
        resultado: ResultadoOperacao,
    ) -> None:
        o = self._ops.get(id_)
        if o is not None and o.resultado is None:
            self._ops[id_] = replace(
                o,
                preco_entrada_binance=preco_entrada_binance,
                preco_final=preco_final,
                resultado=resultado,
                resultado_fonte="binance",
            )

    async def salvar_print(
        self, usuario_id: int, tipo: str, dados: bytes, agora: InstanteMs
    ) -> Print:
        self._seq_print += 1
        p = Print(self._seq_print, usuario_id, tipo, len(dados), agora)
        self._prints[p.id] = (p, bytes(dados))
        return p

    async def obter_print(self, usuario_id: int, id_: int) -> tuple[Print, bytes] | None:
        item = self._prints.get(id_)
        return item if item is not None and item[0].usuario_id == usuario_id else None

    async def listar_prints(self, usuario_id: int) -> list[Print]:
        return sorted(
            (p for p, _ in self._prints.values() if p.usuario_id == usuario_id),
            key=lambda p: p.id,
            reverse=True,
        )

    async def preferencias(self, usuario_id: int) -> Preferencias:
        return self._prefs.get(usuario_id, Preferencias())

    async def salvar_preferencias(self, usuario_id: int, p: Preferencias) -> None:
        self._prefs[usuario_id] = p

    async def operacoes_consentidas(self) -> list[Operacao]:
        return [
            o
            for o in self._ops.values()
            if self._prefs.get(o.usuario_id, Preferencias()).consentimento_dados
        ]
