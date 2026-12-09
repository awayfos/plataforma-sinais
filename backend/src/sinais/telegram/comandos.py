# ruff: noqa: E501
"""Comandos do bot e teclados inline. Toda resposta sai pela fila (respeita os limites)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from typing import Any

from sinais.alertas.repositorio import Alerta, RepositorioAlertas
from sinais.api.sinais_ao_vivo import EXPIRACOES, BuscaCampeao, sinais_para
from sinais.contas.repositorio import RepositorioContas
from sinais.diario.estatisticas import RelatorioSemanal
from sinais.operacoes.modelos import PUBLICO
from sinais.operacoes.repositorio import RepositorioSinais
from sinais.telegram import textos as t
from sinais.telegram.acesso import acesso_de
from sinais.telegram.fila import Fila, Item, Teclado
from sinais.telegram.ligacao import ServicoLigacao
from sinais.telegram.modelos import ROTULOS_TIPOS, TIPOS, Vinculo
from sinais.telegram.repositorio import RepositorioTelegram

COMANDOS = [
    ("start", "Começar e conectar sua conta"),
    ("status", "Plano, validade e alertas"),
    ("alertas", "Listar e ligar/desligar alertas"),
    ("relatorio", "Resumo semanal do seu diário"),
    ("sinais", "Estado atual por expiração"),
    ("preferencias", "Tipos de aviso e silêncio"),
    ("parar", "Pausar notificações"),
    ("ajuda", "Lista de comandos"),
]
LIMITE_ENTRADA = 20  # comandos por minuto por chat
JANELA_PUBLICOS_MS = 2 * 3_600_000
SILENCIO_PADRAO = (22, 7)

type Relogio = Callable[[], int]
type BuscaRelatorio = Callable[[int], Awaitable[RelatorioSemanal]]


@dataclass
class Dependencias:
    repo: RepositorioTelegram
    ligacao: ServicoLigacao
    contas: RepositorioContas
    alertas: RepositorioAlertas
    sinais: RepositorioSinais
    campeao: BuscaCampeao
    relatorio: BuscaRelatorio
    fila: Fila
    agora_ms: Relogio
    simbolos: tuple[str, ...]


def teclado_menu() -> Teclado:
    return [
        [
            {"text": "Status", "callback_data": "m:status"},
            {"text": "Alertas", "callback_data": "m:alertas"},
        ],
        [
            {"text": "Sinais", "callback_data": "m:sinais"},
            {"text": "Preferências", "callback_data": "m:prefs"},
        ],
    ]


class Bot:
    def __init__(self, d: Dependencias) -> None:
        self._d = d

    async def _dizer(self, chat_id: int, texto: str, teclado: Teclado | None = None) -> None:
        await self._d.fila.empurrar(Item(chat_id, texto, teclado), self._d.agora_ms())

    async def tratar(self, update: dict[str, Any]) -> str | None:
        """Trata uma atualização; devolve o comando/ação tratada (útil nos testes)."""
        cb = update.get("callback_query")
        if cb:
            chat = (cb.get("message") or {}).get("chat", {}).get("id")
            if chat is None or (cb.get("message") or {}).get("chat", {}).get("type") != "private":
                return None
            return await self._callback(int(chat), str(cb.get("data", "")))
        msg = update.get("message")
        if not msg or msg.get("chat", {}).get("type") != "private":
            return None  # o bot só conversa em privado
        texto = str(msg.get("text", "")).strip()
        if not texto.startswith("/"):
            return None
        chat_id = int(msg["chat"]["id"])
        n = await self._d.fila.contar_entrada(chat_id, 60)
        if n > LIMITE_ENTRADA:
            if n == LIMITE_ENTRADA + 1:
                await self._dizer(chat_id, t.LIMITE_COMANDOS)
            return "limitado"
        comando, _, arg = texto.partition(" ")
        comando = comando[1:].split("@", 1)[0].lower()
        return await self._comando(chat_id, comando, arg.strip())

    async def _comando(self, chat_id: int, comando: str, arg: str) -> str:
        v = await self._d.repo.vinculo_por_chat(chat_id)
        if comando == "start":
            if arg:
                await self._ligar(chat_id, arg)
            else:
                await self._dizer(
                    chat_id, t.boas_vindas(v is not None), teclado_menu() if v else None
                )
            return "start"
        if comando == "ajuda":
            await self._dizer(chat_id, t.AJUDA)
            return "ajuda"
        if v is None:
            await self._dizer(chat_id, t.NAO_CONECTADO)
            return "nao_conectado"
        if comando == "parar":
            await self._pausar(v, True)
        elif comando == "desvincular":
            await self._dizer(
                chat_id,
                "Desconectar esta conta do Telegram?",
                [
                    [
                        {"text": "Sim, desconectar", "callback_data": "d:sim"},
                        {"text": "Cancelar", "callback_data": "d:nao"},
                    ]
                ],
            )
        elif comando == "status":
            await self._status(v)
        elif comando == "alertas":
            await self._alertas(v)
        elif comando == "sinais":
            await self._sinais(v)
        elif comando == "relatorio":
            await self._relatorio(v)
        elif comando == "preferencias":
            await self._prefs(v)
        else:
            await self._dizer(chat_id, t.AJUDA)
            return "desconhecido"
        return comando

    async def _ligar(self, chat_id: int, token: str) -> None:
        uid = await self._d.ligacao.concluir(token, chat_id, self._d.agora_ms())
        if uid is None:
            await self._dizer(chat_id, t.LIGACAO_INVALIDA)
            return
        u = await self._d.contas.usuario_por_id(uid)
        nome = u.nome.split()[0] if u and u.nome else ""
        await self._dizer(
            chat_id, t.LIGADO.format(nome=t.e(nome)) + "\n\n" + t.e(t.AVISO_RISCO), teclado_menu()
        )

    async def _pausar(self, v: Vinculo, pausar: bool) -> None:
        await self._d.repo.salvar_preferencias(replace(v, pausado=pausar))
        if pausar:
            await self._dizer(
                v.chat_id, t.PAUSADO, [[{"text": "Retomar", "callback_data": "p:retomar"}]]
            )
        else:
            await self._dizer(v.chat_id, t.RETOMADO)

    async def _ativo(self, v: Vinculo) -> bool:
        """Conta com assinatura ativa (ou admin); senão responde \"assinatura inativa\"."""
        a = await acesso_de(self._d.contas, v.usuario_id, self._d.agora_ms())
        if a is None or not a.ativo:
            await self._dizer(v.chat_id, t.ASSINATURA_INATIVA)
            return False
        return True

    async def _status(self, v: Vinculo) -> None:
        if not await self._ativo(v):
            return
        a = await acesso_de(self._d.contas, v.usuario_id, self._d.agora_ms())
        if a is None:
            return
        ativos = sum(1 for x in await self._d.alertas.listar(v.usuario_id) if x.ativo)
        fim = a.assinatura.fim if a.assinatura else None
        dias = None if fim is None else (fim - self._d.agora_ms()) // 86_400_000
        await self._dizer(
            v.chat_id,
            t.status(a.plano.nome if a.plano else None, fim, dias, ativos, v.pausado),
            teclado_menu(),
        )

    @staticmethod
    def _descricao_alerta(a: Alerta) -> str:
        p = a.parametros
        if a.tipo == "preco":
            return f"{a.simbolo} preço {p.get('sentido')} de {p.get('nivel')}"
        return {"regiao": "região forte", "rompimento": "rompimento", "situacao": "situação"}[
            a.tipo
        ] + f" {a.simbolo}"

    async def _alertas(self, v: Vinculo, editar_de: None = None) -> None:
        if not await self._ativo(v):
            return
        lista = await self._d.alertas.listar(v.usuario_id)
        if not lista:
            await self._dizer(v.chat_id, "Você não tem alertas. Crie no terminal da RAVORA.")
            return
        linhas = ["<b>Seus alertas</b> (toque para ligar/desligar)"]
        teclado: Teclado = []
        for a in lista[:20]:
            marca = "ligado" if a.ativo else "desligado"
            linhas.append(f"{marca} - {t.e(self._descricao_alerta(a))}")
            teclado.append(
                [
                    {
                        "text": f"{'Desligar' if a.ativo else 'Ligar'}: {self._descricao_alerta(a)}"[
                            :60
                        ],
                        "callback_data": f"al:{a.id}",
                    }
                ]
            )
        await self._dizer(v.chat_id, "\n".join(linhas), teclado)

    async def _alternar_alerta(self, v: Vinculo, id_: str) -> str:
        a = await self._d.alertas.obter(v.usuario_id, id_)
        if a is None:
            return "Alerta não encontrado."
        if not a.ativo and a.tipo == "situacao":
            ac = await acesso_de(self._d.contas, v.usuario_id, self._d.agora_ms())
            if ac is None or not ac.modo_avancado:
                return "As situações não estão incluídas no seu plano."
        await self._d.alertas.atualizar(replace(a, ativo=not a.ativo))
        return "Alerta ligado." if not a.ativo else "Alerta desligado."

    async def _sinais(self, v: Vinculo) -> None:
        agora = self._d.agora_ms()
        a = await acesso_de(self._d.contas, v.usuario_id, agora)
        if a is None or not a.ativo:
            await self._dizer(v.chat_id, t.ASSINATURA_INATIVA)
            return
        exp = a.expiracoes(tuple(EXPIRACOES))
        linhas = ["<b>Sinais agora</b> (só estratégias públicas aprovadas)"]
        for simbolo in self._d.simbolos:
            if not a.pode_ativo(simbolo):
                continue
            publicos = await self._d.sinais.listar(
                PUBLICO, [simbolo], agora - JANELA_PUBLICOS_MS, None, 50
            )
            linhas.append(f"\n<b>{t.e(simbolo)}</b>")
            for s in sinais_para(simbolo, exp, self._d.campeao, publicos, agora):  # type: ignore[arg-type]
                if s.direcao == "AGUARDAR":
                    linhas.append(f"{s.expiracao}: ESPERAR - {t.e(s.motivo)}")
                else:
                    linhas.append(
                        f"{s.expiracao}: <b>{s.direcao}</b> - entrada até {t.hora(s.janela_ate or 0)}, "
                        f"vence {t.hora(s.vencimento_t or 0)}"
                    )
        linhas.append("\n" + t.e(t.RODAPE_CURTO))
        await self._dizer(v.chat_id, "\n".join(linhas))

    async def _relatorio(self, v: Vinculo) -> None:
        if not await self._ativo(v):
            return
        await self._dizer(v.chat_id, await texto_relatorio(self._d.relatorio, v.usuario_id))

    async def _prefs(self, v: Vinculo) -> None:
        teclado: Teclado = [
            [
                {
                    "text": f"{'Desligar' if v.tipos.get(x, True) else 'Ligar'}: {ROTULOS_TIPOS[x]}",
                    "callback_data": f"t:{x}",
                }
            ]
            for x in TIPOS
        ]
        teclado.append(
            [
                {
                    "text": "Silêncio desligado" if v.silencio is None else "Desligar silêncio",
                    "callback_data": "s:off",
                },
                {"text": "Silêncio 22h-7h", "callback_data": "s:on"},
            ]
        )
        await self._dizer(v.chat_id, t.preferencias(v.tipos, v.silencio, v.pausado), teclado)

    async def _callback(self, chat_id: int, dados: str) -> str | None:
        v = await self._d.repo.vinculo_por_chat(chat_id)
        if v is None:
            await self._dizer(chat_id, t.NAO_CONECTADO)
            return None
        acao, _, resto = dados.partition(":")
        if acao == "m":
            await {
                "status": self._status,
                "alertas": self._alertas,
                "sinais": self._sinais,
                "prefs": self._prefs,
            }.get(resto, self._status)(v)
        elif acao == "al":
            await self._dizer(chat_id, await self._alternar_alerta(v, resto))
            await self._alertas(v)
        elif acao == "t" and resto in TIPOS:
            novo = replace(v, tipos={**v.tipos, resto: not v.tipos.get(resto, True)})
            await self._d.repo.salvar_preferencias(novo)
            await self._prefs(novo)
        elif acao == "s":
            novo = replace(v, silencio=SILENCIO_PADRAO if resto == "on" else None)
            await self._d.repo.salvar_preferencias(novo)
            await self._prefs(novo)
        elif acao == "p":
            await self._pausar(v, resto != "retomar")
        elif acao == "d" and resto == "sim":
            await self._d.repo.desvincular(v.usuario_id)
            await self._dizer(chat_id, t.DESVINCULADO)
        else:
            return None
        return dados


async def texto_relatorio(busca: BuscaRelatorio, usuario_id: int) -> str:
    r = await busca(usuario_id)
    s, a = r.resumo, r.anterior
    taxa = "-" if s.taxa is None else f"{s.taxa * 100:.0f}%"
    antes = "-" if a.taxa is None else f"{a.taxa * 100:.0f}%"
    return (
        "<b>Seu relatório semanal</b> (do seu diário de operações)\n"
        f"Operações liquidadas: {s.n} · WIN {s.win} · LOSS {s.loss} · empates {s.empate}\n"
        f"Taxa de acerto: {taxa} (semana anterior: {antes})\n"
        "Números do seu próprio registro; não indicam resultado futuro.\n\n" + t.e(t.RODAPE_CURTO)
    )
