"""Canais do WebSocket: mensagens do cliente, distribuição (fan-out) e tradução de eventos.

Uma única leitura do Redis Streams por processo da API alimenta todos os assinantes.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from ipaddress import IPv4Address, IPv4Network, IPv6Address, IPv6Network, ip_address
from typing import Any, Literal
from urllib.parse import urlsplit

from sinais.api.esquemas import decimal_texto
from sinais.api.sinais_ao_vivo import EXPIRACOES, BuscaCampeao, sinais_para
from sinais.core.dominio import TempoGrafico
from sinais.eventos.contratos import STREAM_ANALISE_ATUALIZADA, STREAM_CANDLE_FECHADO

type TipoCanal = Literal[
    "candles", "analise", "sinais", "preco", "ticker", "situacoes", "livro", "negocios"
]
TAMANHO_MAXIMO = 512
_POR_DURACAO = {tg.duracao_ms: tg.value for tg in TempoGrafico}


class ErroMensagem(ValueError):
    """Mensagem do cliente fora do formato."""


@dataclass(frozen=True, slots=True)
class Canal:
    tipo: TipoCanal
    simbolo: str
    tg: str | None

    @property
    def nome(self) -> str:
        base = f"{self.tipo}:{self.simbolo}"
        return f"{base}:{self.tg}" if self.tg else base


def interpretar(
    texto: str, simbolos: Sequence[str]
) -> tuple[Literal["assinar", "cancelar"], Canal]:
    if len(texto) > TAMANHO_MAXIMO:
        raise ErroMensagem("mensagem grande demais")
    try:
        msg = json.loads(texto)
    except ValueError:
        raise ErroMensagem("JSON inválido") from None
    if not isinstance(msg, dict):
        raise ErroMensagem("esperado um objeto")
    acao, nome = msg.get("acao"), msg.get("canal")
    if acao not in ("assinar", "cancelar") or not isinstance(nome, str):
        raise ErroMensagem("use {acao: assinar|cancelar, canal}")
    partes = nome.split(":")
    tipo = partes[0]
    if len(partes) < 2 or partes[1] not in simbolos:
        raise ErroMensagem("canal ou ativo desconhecido")
    if tipo == "candles" and len(partes) == 3 and partes[2] in _POR_DURACAO.values():
        return acao, Canal("candles", partes[1], partes[2])
    if (
        tipo in ("analise", "sinais", "preco", "ticker", "situacoes", "livro", "negocios")
        and len(partes) == 2
    ):
        return acao, Canal(tipo, partes[1], None)  # type: ignore[arg-type]
    raise ErroMensagem("canal desconhecido")


def origem_permitida(
    origem: str | None,
    permitidas: Sequence[str],
    host_encaminhado: str | None = None,
    proxy_confiavel: bool = False,
) -> bool:
    """Defesa contra sequestro de WebSocket entre sites: a sessão vai no cookie, então só se
    aceitam as origens de ``SINAIS_ORIGENS_PERMITIDAS`` ou, quando a conexão vem de um proxy
    confiável, a do ``X-Forwarded-Host`` que ele informou. Sem ``Origin`` (cliente que não é
    navegador) é aceito: o cookie continua sendo exigido."""
    if origem is None:
        return True
    if origem in permitidas:
        return True
    if proxy_confiavel and host_encaminhado:
        return urlsplit(origem).netloc == host_encaminhado.split(",")[0].strip()
    return False


# Mensagem na fila de um assinante: texto JSON já pronto (publicação para muitos, codificada
# uma vez só) ou objeto (mensagens da própria conexão e sinais, filtrados por plano no envio).
type Mensagem = str | dict[str, Any]


def codificar(mensagem: dict[str, Any]) -> str:
    """JSON compacto, igual ao ``send_json`` do Starlette."""
    return json.dumps(mensagem, ensure_ascii=False, separators=(",", ":"))


@dataclass(eq=False)
class Assinante:
    fila: asyncio.Queue[Mensagem]
    canais: set[str] = field(default_factory=set)


class Distribuidor:
    def __init__(self, tamanho_fila: int = 256) -> None:
        self._tamanho = tamanho_fila
        self._por_canal: dict[str, set[Assinante]] = {}

    def novo_assinante(self) -> Assinante:
        return Assinante(asyncio.Queue(self._tamanho))

    def assinar(self, a: Assinante, canal: str) -> None:
        a.canais.add(canal)
        self._por_canal.setdefault(canal, set()).add(a)

    def cancelar(self, a: Assinante, canal: str) -> None:
        a.canais.discard(canal)
        grupo = self._por_canal.get(canal)
        if grupo is not None:
            grupo.discard(a)
            if not grupo:
                del self._por_canal[canal]

    def remover(self, a: Assinante) -> None:
        for canal in list(a.canais):
            self.cancelar(a, canal)

    @staticmethod
    def entregar(a: Assinante, mensagem: Mensagem) -> None:
        """Cliente lento perde a mensagem mais antiga, nunca trava os outros."""
        if a.fila.full():
            a.fila.get_nowait()
        a.fila.put_nowait(mensagem)

    def tem_assinantes(self, canal: str) -> bool:
        return bool(self._por_canal.get(canal))

    def publicar(self, canal: str, dados: Any) -> int:
        """Entrega a todos os assinantes do canal com um único ``json.dumps`` (os sinais seguem
        como objeto: cada conexão filtra as expirações do próprio plano)."""
        grupo = self._por_canal.get(canal)
        if not grupo:
            return 0
        objeto = {"canal": canal, "dados": dados}
        mensagem: Mensagem = objeto if canal.startswith("sinais:") else codificar(objeto)
        for a in grupo:
            self.entregar(a, mensagem)
        return len(grupo)


def _texto_decimal(valor: str) -> str:
    return decimal_texto(Decimal(valor))


def traduzir_evento(
    stream: str, campos: Mapping[str, str], campeao: BuscaCampeao | None = None
) -> list[tuple[str, Any]]:
    """Evento do Redis Streams → [(canal, dados)] no formato do contrato."""
    try:
        if stream == STREAM_CANDLE_FECHADO:
            # Só o 1m oficial: 3m..1w fechados saem do GestorVelas (mesma regra do REST, com n).
            if int(campos["intervalo_ms"]) != TempoGrafico.M1.duracao_ms:
                return []
            dados: dict[str, Any] = {"t": int(campos["abertura"])}
            dados.update({k: _texto_decimal(campos[k]) for k in ("o", "h", "l", "c", "v")})
            fechado = {**dados, "fechado": True, "n": 1, "parcial": False}
            return [(f"candles:{campos['simbolo']}:1m", fechado)]
        if stream == STREAM_ANALISE_ATUALIZADA:
            simbolo = campos["simbolo"]
            busca = campeao or (lambda s, e: None)
            sinais = [s.model_dump() for s in sinais_para(simbolo, EXPIRACOES, busca)]
            saida: list[tuple[str, Any]] = [
                (f"analise:{simbolo}", json.loads(campos["analise"])),
                (f"sinais:{simbolo}", sinais),
            ]
            if "situacoes" in campos:
                saida.append((f"situacoes:{simbolo}", json.loads(campos["situacoes"])))
            return saida
    except (KeyError, ValueError, InvalidOperation):
        return []
    return []


type RedeIp = IPv4Network | IPv6Network


def _endereco(texto: str | None) -> IPv4Address | IPv6Address | None:
    """Endereço lido do texto; IPv4 mapeado em IPv6 (``::ffff:1.2.3.4``, comum em sockets
    dual-stack) vira o IPv4, para casar com as redes de proxy e com os contadores de limite."""
    try:
        ip = ip_address((texto or "").strip())
    except ValueError:
        return None
    if isinstance(ip, IPv6Address) and ip.ipv4_mapped is not None:
        return ip.ipv4_mapped
    return ip


def _normalizado(texto: str | None) -> str | None:
    ip = _endereco(texto)
    return str(ip) if ip is not None else texto


def de_proxy_confiavel(conexao: str | None, proxies: Sequence[RedeIp]) -> bool:
    ip = _endereco(conexao)
    return ip is not None and any(ip in rede for rede in proxies)


def ip_do_cliente(conexao: str | None, encaminhado: str | None, proxies: Sequence[RedeIp]) -> str:
    """IP para limites e logs. Só se lê ``X-Forwarded-For`` quando a conexão vem de um proxy
    de ``SINAIS_PROXIES_CONFIAVEIS``; então anda da direita para a esquerda pulando os proxies
    confiáveis (Next, nginx) e fica com o primeiro endereço de fora. O que está à esquerda dele
    veio do cliente e pode ser forjado."""
    if not de_proxy_confiavel(conexao, proxies) or not encaminhado:
        return (_normalizado(conexao) or "desconhecido")[:64]
    entradas = [e.strip() for e in encaminhado.split(",") if e.strip()]
    for entrada in reversed(entradas):
        ip = _endereco(entrada)
        if ip is None or not any(ip in rede for rede in proxies):
            return (str(ip) if ip is not None else entrada)[:64]
    primeiro = _normalizado(entradas[0]) if entradas else _normalizado(conexao)
    return (primeiro or "desconhecido")[:64]
