# ruff: noqa: E501
"""Notificações aos usuários vinculados.

Honestidade: ``somente_publicos`` é o único filtro de sinais usado aqui; sinais em modo sombra,
não validados e trades da Mente da IA nunca passam por este módulo.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Any

from sinais.alertas.repositorio import DISPARO_UNICO, Alerta, RepositorioAlertas
from sinais.contas.modelos import StatusUsuario
from sinais.contas.repositorio import RepositorioContas
from sinais.core.dominio import ROTULOS_EXPIRACAO, Direcao
from sinais.operacoes.liquidacao import ResultadoOperacao
from sinais.operacoes.modelos import PUBLICO, SinalRegistrado
from sinais.operacoes.repositorio import RepositorioSinais
from sinais.telegram import textos as t
from sinais.telegram.acesso import Acesso, acesso_de
from sinais.telegram.comandos import BuscaRelatorio, texto_relatorio
from sinais.telegram.fila import Fila, Item
from sinais.telegram.modelos import TIPOS_URGENTES, Vinculo
from sinais.telegram.repositorio import RepositorioTelegram

TOQUES_REGIAO_FORTE = 3
DIA_MS = 86_400_000
AVISO_EXPIRA_DIAS = 3
EVENTOS = {
    "BOS_ALTA": "BOS de alta",
    "BOS_BAIXA": "BOS de baixa",
    "CHOCH_ALTA": "CHoCH de alta",
    "CHOCH_BAIXA": "CHoCH de baixa",
}
DECIDIDOS = (ResultadoOperacao.WIN, ResultadoOperacao.LOSS)


def somente_publicos(sinais: Sequence[SinalRegistrado]) -> list[SinalRegistrado]:
    return [s for s in sinais if s.modo == PUBLICO]


def fim_do_silencio(v: Vinculo, agora: int) -> int | None:
    """Instante em que o silêncio acaba (``None`` se não estamos em silêncio)."""
    if v.silencio is None:
        return None
    ini, fim = v.silencio
    local = datetime.fromtimestamp(agora / 1000, t.FUSO)
    h = local.hour
    dentro = ini <= h < fim if ini < fim else (h >= ini or h < fim)
    if not dentro:
        return None
    alvo = local.replace(hour=fim, minute=0, second=0, microsecond=0)
    if alvo <= local:
        alvo = alvo + timedelta(days=1)
    return int(alvo.timestamp() * 1000)


@dataclass
class Mercado:
    """Fotos do mercado para avaliar alertas (preço do último tick; análise e situações)."""

    preco: float | None = None
    analise: dict[str, Any] | None = None
    situacoes: dict[str, Any] | None = None


type LeitorMercado = Callable[[str], Awaitable[Mercado]]


def avaliar_alerta(a: Alerta, m: Mercado, anterior: float | None) -> list[tuple[str, str]]:
    """Port de ``frontend/src/lib/alertas.ts``: [(chave de fato, mensagem)]. Descritivo."""
    p, saida = a.parametros, []
    if not a.ativo:
        return []
    if a.tipo == "preco":
        nivel = float(p.get("nivel", 0))
        if m.preco is not None and anterior is not None:
            acima = p.get("sentido") == "acima"
            if (acima and anterior < nivel <= m.preco) or (
                not acima and anterior > nivel >= m.preco
            ):
                saida.append(
                    (
                        f"{nivel}",
                        f"{a.simbolo} cruzou {'acima' if acima else 'abaixo'} de {nivel:g}",
                    )
                )
    elif a.tipo == "situacao":
        var = p.get("variacao")
        for it in (m.situacoes or {}).get("itens", []):
            if var and it.get("variacao") != var:
                continue
            saida.append(
                (
                    f"{it['variacao']}:{it['decisao_t']}",
                    f"{a.simbolo}: situação detectada, {it['nome']} (aponta para {it['aponta_para']}; descritivo, não é sinal)",
                )
            )
    elif a.tipo == "regiao":
        margem = p.get("margem_atr", 0.5)
        reg = (m.analise or {}).get("regioes") or {}
        for nome, chave in (("resistência", "resistencia"), ("suporte", "suporte")):
            r = reg.get(chave)
            if r and r["toques"] >= TOQUES_REGIAO_FORTE and r["distancia_atr"] <= margem:
                saida.append(
                    (
                        f"{nome}:{r['preco']}",
                        f"{a.simbolo} chegando na {nome} {r['preco']:g} ({r['toques']} toques)",
                    )
                )
    elif a.tipo == "rompimento":
        an = m.analise or {}
        est = an.get("estrutura") or {}
        if est.get("ultimo_evento") and est.get("evento_ha_min") == 0:
            saida.append(
                (
                    f"{an.get('t')}",
                    f"{a.simbolo}: rompimento de estrutura, {EVENTOS.get(est['ultimo_evento'], est['ultimo_evento'])}",
                )
            )
    return saida[:1]


class ConferenciaEnvio:
    """Reconfere, na hora de enviar, o que valia ao enfileirar: vínculo (mesmo chat), conta ativa
    (não apagada nem anonimizada) e preferência. Itens sem dono (admin, canal, respostas) passam."""

    def __init__(self, repo: RepositorioTelegram, contas: RepositorioContas) -> None:
        self._repo, self._contas = repo, contas

    async def __call__(self, item: Item) -> bool:
        if item.usuario_id is None:
            return True
        v = await self._repo.vinculo_por_usuario(item.usuario_id)
        if v is None or v.chat_id != item.chat_id:
            return False
        if item.tipo is not None and not v.quer(item.tipo):
            return False
        u = await self._contas.usuario_por_id(item.usuario_id)
        return u is not None and u.status is StatusUsuario.ATIVO


class Notificador:
    def __init__(
        self,
        repo: RepositorioTelegram,
        contas: RepositorioContas,
        alertas: RepositorioAlertas,
        sinais: RepositorioSinais,
        fila: Fila,
        mercado: LeitorMercado,
        relatorio: BuscaRelatorio,
        simbolos: tuple[str, ...],
        negocio: Any = None,
    ) -> None:
        self._repo, self._contas, self._alertas, self._sinais = repo, contas, alertas, sinais
        self._fila, self._mercado, self._relatorio = fila, mercado, relatorio
        self._simbolos, self._negocio = simbolos, negocio
        self._anterior: dict[str, float] = {}

    async def _enviar(
        self, v: Vinculo, tipo: str, texto: str, agora: int, chave: str | None = None
    ) -> bool:
        """Respeita preferência, pausa, silêncio e deduplicação. ``True`` se enfileirou."""
        if not v.quer(tipo):
            return False
        quando = agora
        fim = fim_do_silencio(v, agora)
        if fim is not None:
            if tipo in TIPOS_URGENTES:
                return False  # chegaria atrasado: descarta
            quando = fim
        if chave is not None and not await self._repo.registrar_envio(chave, agora):
            return False
        await self._fila.empurrar(
            Item(v.chat_id, texto, usuario_id=v.usuario_id, tipo=tipo), quando
        )
        return True

    async def _vinculados(self, agora: int) -> list[tuple[Vinculo, Acesso]]:
        saida = []
        for v in await self._repo.listar_vinculos():
            a = await acesso_de(self._contas, v.usuario_id, agora)
            if a is not None and a.ativo:
                saida.append((v, a))
        return saida

    # ---- sinais públicos e resultados ----
    async def varrer_sinais(self, agora: int) -> int:
        cursor = await self._repo.estado("sinais:cursor")
        if cursor is None:  # primeira execução: não despeja o passado
            await self._repo.definir_estado("sinais:cursor", str(agora))
            return 0
        publicos = somente_publicos(
            await self._sinais.listar(
                PUBLICO, list(self._simbolos), agora - 3 * 3_600_000, None, 200
            )
        )
        vinculados = await self._vinculados(agora)
        n, maior = 0, int(cursor)
        for s in sorted(publicos, key=lambda x: x.decisao_t):
            exp = ROTULOS_EXPIRACAO[s.expiracao]
            direcao = "COMPRA" if s.direcao is Direcao.COMPRA else "VENDA"
            if s.resultado is None and s.decisao_t > int(cursor) and agora < s.vencimento_t:
                maior = max(maior, s.decisao_t)
                texto = t.sinal_publico(
                    s.simbolo, exp, direcao, s.estrategia, s.janela_ate, s.vencimento_t
                )
                for v, a in vinculados:
                    if a.pode_ativo(s.simbolo) and exp in a.expiracoes((exp,)):
                        n += await self._enviar(
                            v, "sinais", texto, agora, f"sinal:{s.id}:{v.usuario_id}"
                        )
            elif s.resultado in DECIDIDOS:
                texto = t.resultado_sinal(s.simbolo, exp, direcao, s.resultado.name)
                for v, _ in vinculados:
                    if await self._repo.ja_enviado(f"sinal:{s.id}:{v.usuario_id}"):
                        n += await self._enviar(
                            v, "resultados", texto, agora, f"res:{s.id}:{v.usuario_id}"
                        )
        await self._repo.definir_estado("sinais:cursor", str(maior))
        return n

    # ---- alertas do usuário ----
    async def varrer_alertas(self, agora: int) -> int:
        fotos: dict[str, Mercado] = {}
        for s in self._simbolos:
            fotos[s] = await self._mercado(s)
        n = 0
        for v, ac in await self._vinculados(agora):
            if not v.quer("alertas"):
                continue
            for a in await self._alertas.listar(v.usuario_id):
                if a.simbolo not in fotos or not ac.pode_ativo(a.simbolo):
                    continue
                if a.tipo == "situacao" and not ac.modo_avancado:
                    continue
                for fato, msg in avaliar_alerta(a, fotos[a.simbolo], self._anterior.get(a.simbolo)):
                    if await self._enviar(
                        v,
                        "alertas",
                        f"<b>Alerta</b>\n{t.e(msg)}\n\n{t.e(t.RODAPE_CURTO)}",
                        agora,
                        f"al:{a.id}:{fato}",
                    ):
                        n += 1
                        if a.tipo in DISPARO_UNICO:
                            await self._alertas.atualizar(
                                replace(a, ativo=False, disparado_em=agora)
                            )
                        else:
                            await self._alertas.atualizar(replace(a, disparado_em=agora))
        for s, f in fotos.items():
            if f.preco is not None:
                self._anterior[s] = f.preco
        return n

    # ---- relatório semanal (segunda, 09:00 Brasília) ----
    async def varrer_semanal(self, agora: int) -> int:
        local = datetime.fromtimestamp(agora / 1000, t.FUSO)
        if local.weekday() != 0 or local.hour < 9:
            return 0
        ano, semana, _ = local.isocalendar()
        n = 0
        for v, _ in await self._vinculados(agora):
            if v.quer("relatorio"):
                texto = await texto_relatorio(self._relatorio, v.usuario_id)
                n += await self._enviar(
                    v, "relatorio", texto, agora, f"semanal:{ano}-{semana}:{v.usuario_id}"
                )
        return n

    # ---- eventos da conta ----
    async def varrer_conta(self, agora: int) -> int:
        n = 0
        for v in await self._repo.listar_vinculos():
            if not v.quer("conta"):
                continue
            a = await self._contas.assinatura_atual(v.usuario_id, agora)
            if a is not None and 0 < a.fim - agora <= AVISO_EXPIRA_DIAS * DIA_MS:
                texto = f"<b>Sua assinatura vence em {t.data(a.fim)}.</b>\nRenove na RAVORA para continuar recebendo os avisos."
                n += await self._enviar(v, "conta", texto, agora, f"expira:{a.id}")
            if self._negocio is not None:
                for p in await self._negocio.pagamentos_do_usuario(v.usuario_id):
                    if (
                        p.status.value == "aprovado"
                        and p.aprovado_em
                        and agora - p.aprovado_em < DIA_MS
                    ):
                        n += await self._enviar(
                            v,
                            "conta",
                            "<b>Pagamento confirmado.</b>\nSua assinatura está ativa. Obrigado!",
                            agora,
                            f"pag:{p.id}",
                        )
        return n

    async def desvincular_chat(self, chat_id: int) -> None:
        v = await self._repo.vinculo_por_chat(chat_id)
        if v is not None:
            await self._repo.desvincular(v.usuario_id)
