"""Direitos do titular (LGPD): exportação dos dados (JSON) e anonimização da conta.

- Exportação: tudo o que a plataforma guarda sobre a pessoa, sem segredos (hash de senha,
  segredo TOTP, hash de tokens) nem a imagem do QR code.
- Anonimização (pedido de exclusão): troca e-mail e nome por marcadores, desativa a conta,
  torna a senha inutilizável, revoga sessões e apaga IP/navegador dos acessos, layout salvo,
  tokens e QR codes. Pagamentos e assinaturas ficam (obrigação fiscal), já sem dado pessoal.
  A auditoria guarda só o id: registrar o e-mail nela desfaria a anonimização.
- ``fontes_extras``: outros módulos (ex.: diário de operações) registram aqui o que também é
  dado pessoal, para entrar na exportação.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import asdict
from typing import Any

from sinais.contas.contexto import Contexto
from sinais.contas.modelos import Papel, StatusUsuario
from sinais.contas.repositorio import RepositorioContas
from sinais.contas.seguranca import gerar_token
from sinais.contas.servico import ErroConta
from sinais.core.tempo import Relogio, para_iso
from sinais.negocio.repositorio import RepositorioNegocio

type FonteExtra = tuple[str, Callable[[int], Awaitable[Any]]]
type Apagador = Callable[[int], Awaitable[object]]
LIMITE_ACESSOS = 10_000


class ServicoLgpd:
    def __init__(
        self,
        repo: RepositorioNegocio,
        contas: RepositorioContas,
        relogio: Relogio,
        fontes_extras: Sequence[FonteExtra] = (),
        apagadores: Sequence[Apagador] = (),
    ) -> None:
        self._repo = repo
        self._contas = contas
        self._relogio = relogio
        self._extras = tuple(fontes_extras)
        self._apagadores = tuple(apagadores)

    async def _dados(self, usuario_id: int) -> dict[str, Any]:
        u = await self._contas.usuario_por_id(usuario_id)
        if u is None:
            raise ErroConta(404, "usuario_inexistente", "Usuário não encontrado.")
        cad = await self._repo.cadastro(u.id)
        pagamentos = await self._repo.pagamentos_do_usuario(u.id)
        dados: dict[str, Any] = {
            "gerado_em": para_iso(self._relogio.agora_ms()),
            "usuario": {
                "id": u.id,
                "email": u.email,
                "nome": u.nome,
                "papel": u.papel.value,
                "status": u.status.value,
                "criado_em": u.criado_em,
                "modo": u.modo.value,
                "layout": u.layout,
            },
            "cadastro": asdict(cad) if cad else None,
            "assinaturas": [asdict(a) for a in await self._repo.assinaturas_do_usuario(u.id)],
            "pagamentos": [
                {
                    "id": p.id,
                    "referencia": p.referencia,
                    "plano_id": p.plano_id,
                    "valor_centavos": p.valor_centavos,
                    "status": p.status.value,
                    "provedor": p.provedor,
                    "provedor_id": p.provedor_id,
                    "criado_em": p.criado_em,
                    "aprovado_em": p.aprovado_em,
                }
                for p in pagamentos
            ],
            "acessos": [
                {"evento": a.evento, "ip": a.ip, "user_agent": a.user_agent, "t": a.t}
                for a in await self._contas.listar_acessos(u.id, LIMITE_ACESSOS)
            ],
        }
        for nome, fonte in self._extras:
            dados[nome] = await fonte(u.id)
        return dados

    async def exportar(self, ctx: Contexto, usuario_id: int) -> dict[str, Any]:
        dados = await self._dados(usuario_id)
        await self._contas.registrar_auditoria(
            ctx.usuario.id,
            "lgpd.exportar",
            f"usuario:{usuario_id}",
            None,
            None,
            self._relogio.agora_ms(),
        )
        return dados

    async def exportar_proprios(self, ctx: Contexto) -> dict[str, Any]:
        dados = await self._dados(ctx.usuario.id)
        await self._contas.registrar_acesso(
            ctx.usuario.id,
            "lgpd_exportacao",
            ctx.sessao.ip,
            ctx.sessao.user_agent,
            self._relogio.agora_ms(),
        )
        return dados

    async def anonimizar(self, ctx: Contexto, usuario_id: int) -> None:
        u = await self._contas.usuario_por_id(usuario_id)
        if u is None:
            raise ErroConta(404, "usuario_inexistente", "Usuário não encontrado.")
        if u.papel is Papel.ADMIN:
            raise ErroConta(
                422, "acao_invalida", "Contas de administrador não podem ser anonimizadas aqui."
            )
        agora = self._relogio.agora_ms()
        await self._contas.atualizar_usuario(
            u.id,
            {
                "email": f"anonimizado-{u.id}@anonimizado.invalid",
                "nome": "Conta anonimizada",
                "status": StatusUsuario.DESATIVADO,
                # "!" nunca é um hash Argon2 válido: nenhuma senha confere.
                "senha_hash": "!" + gerar_token(),
                "totp_cifrado": None,
                "totp_ultimo_passo": None,
            },
        )
        await self._contas.revogar_sessoes(u.id, agora, "anonimizada")
        await self._repo.anonimizar_dados(u.id)
        for apagar in self._apagadores:
            await apagar(u.id)
        await self._contas.registrar_auditoria(
            ctx.usuario.id,
            "lgpd.anonimizar",
            f"usuario:{u.id}",
            {"id": u.id, "status": u.status.value},
            {"id": u.id, "status": StatusUsuario.DESATIVADO.value, "anonimizado": True},
            agora,
        )


def lgpd_do_diario(repo: Any) -> tuple[list[FonteExtra], list[Apagador]]:
    """Diário de operações (dado pessoal do titular): entra na exportação (operações, metadados
    dos prints e preferências, sem as imagens) e é apagado na anonimização."""

    def _json(obj: Any) -> Any:
        d = asdict(obj)
        return {k: (v.value if hasattr(v, "value") else v) for k, v in d.items()}

    async def operacoes(uid: int) -> list[Any]:
        return [_json(o) for o in await repo.listar(uid)]

    async def prints(uid: int) -> list[Any]:
        return [_json(p) for p in await repo.listar_prints(uid)]

    async def preferencias(uid: int) -> Any:
        return _json(await repo.preferencias(uid))

    fontes: list[FonteExtra] = [
        ("diario_operacoes", operacoes),
        ("diario_prints", prints),
        ("diario_preferencias", preferencias),
    ]
    return fontes, [repo.apagar_tudo]
