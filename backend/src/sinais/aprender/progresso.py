"""Progresso por usuário: tentativas do quiz, aulas concluídas e certificados por trilha.

Regras: uma aula fica concluída na primeira tentativa com nota >= ``NOTA_MINIMA`` (70%). A nota
guardada é a melhor. O certificado da trilha sai quando todas as aulas dela estão concluídas, uma
vez só (idempotente). Toda consulta filtra pelo ``usuario_id`` da sessão.
"""

from __future__ import annotations

import secrets
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Protocol

from sinais.aprender.conteudo import Catalogo, Correcao, catalogo_padrao, corrigir
from sinais.core.tempo import InstanteMs, Relogio


@dataclass(frozen=True, slots=True)
class RegistroAula:
    usuario_id: int
    aula_id: str
    versao: int
    tentativas: int
    melhor_nota: float
    concluida_em: InstanteMs | None
    ultima_tentativa_em: InstanteMs


@dataclass(frozen=True, slots=True)
class Certificado:
    usuario_id: int
    trilha: str
    codigo: str
    emitido_em: InstanteMs


class RepositorioProgresso(Protocol):
    async def progresso(self, usuario_id: int) -> list[RegistroAula]: ...

    async def registrar_tentativa(
        self, usuario_id: int, aula_id: str, versao: int, nota: float, aprovada: bool, agora: int
    ) -> RegistroAula: ...

    async def certificados(self, usuario_id: int) -> list[Certificado]: ...

    async def emitir_certificado(
        self, usuario_id: int, trilha: str, codigo: str, agora: int
    ) -> tuple[Certificado, bool]:
        """(certificado, emitido agora). Se já existe, devolve o existente e ``False``."""
        ...


class RepositorioProgressoMemoria:
    def __init__(self) -> None:
        self._aulas: dict[tuple[int, str], RegistroAula] = {}
        self._certificados: dict[tuple[int, str], Certificado] = {}

    async def progresso(self, usuario_id: int) -> list[RegistroAula]:
        return sorted(
            (r for (u, _), r in self._aulas.items() if u == usuario_id), key=lambda r: r.aula_id
        )

    async def registrar_tentativa(
        self, usuario_id: int, aula_id: str, versao: int, nota: float, aprovada: bool, agora: int
    ) -> RegistroAula:
        atual = self._aulas.get((usuario_id, aula_id))
        if atual is None:
            novo = RegistroAula(
                usuario_id, aula_id, versao, 1, nota, agora if aprovada else None, agora
            )
        else:
            novo = replace(
                atual,
                versao=versao,
                tentativas=atual.tentativas + 1,
                melhor_nota=max(atual.melhor_nota, nota),
                concluida_em=atual.concluida_em
                if atual.concluida_em is not None
                else (agora if aprovada else None),
                ultima_tentativa_em=agora,
            )
        self._aulas[(usuario_id, aula_id)] = novo
        return novo

    async def certificados(self, usuario_id: int) -> list[Certificado]:
        return sorted(
            (c for (u, _), c in self._certificados.items() if u == usuario_id),
            key=lambda c: c.emitido_em,
        )

    async def emitir_certificado(
        self, usuario_id: int, trilha: str, codigo: str, agora: int
    ) -> tuple[Certificado, bool]:
        existente = self._certificados.get((usuario_id, trilha))
        if existente is not None:
            return existente, False
        c = Certificado(usuario_id, trilha, codigo, agora)
        self._certificados[(usuario_id, trilha)] = c
        return c, True


class AulaInexistente(Exception):
    pass


@dataclass(frozen=True, slots=True)
class ResultadoQuiz:
    correcao: Correcao
    registro: RegistroAula
    certificado_novo: Certificado | None


def novo_codigo() -> str:
    bruto = secrets.token_hex(6).upper()
    return "-".join(bruto[i : i + 4] for i in range(0, 12, 4))


class ServicoAprender:
    def __init__(
        self,
        repo: RepositorioProgresso,
        relogio: Relogio,
        catalogo: Catalogo | None = None,
    ) -> None:
        self._repo = repo
        self._relogio = relogio
        self._catalogo = catalogo

    @property
    def catalogo(self) -> Catalogo:
        return self._catalogo if self._catalogo is not None else catalogo_padrao()

    async def progresso(self, usuario_id: int) -> tuple[list[RegistroAula], list[Certificado]]:
        return await self._repo.progresso(usuario_id), await self._repo.certificados(usuario_id)

    async def responder(
        self, usuario_id: int, aula_id: str, respostas: Sequence[int]
    ) -> ResultadoQuiz:
        aula = self.catalogo.aulas.get(aula_id)
        if aula is None:
            raise AulaInexistente(aula_id)
        correcao = corrigir(aula, list(respostas))
        agora = self._relogio.agora_ms()
        registro = await self._repo.registrar_tentativa(
            usuario_id, aula_id, aula.cabecalho.versao, correcao.nota, correcao.aprovada, agora
        )
        certificado: Certificado | None = None
        if registro.concluida_em is not None:
            trilha = self.catalogo.trilha_da_aula(aula_id)
            concluidas = {
                r.aula_id for r in await self._repo.progresso(usuario_id) if r.concluida_em
            }
            if set(trilha.aulas) <= concluidas:
                c, novo = await self._repo.emitir_certificado(
                    usuario_id, trilha.id, novo_codigo(), agora
                )
                certificado = c if novo else None
        return ResultadoQuiz(correcao, registro, certificado)
