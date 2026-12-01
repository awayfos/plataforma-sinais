"""Regras do diário: "Entrei" com um toque, lançamento manual, edição, importação, prints,
preferências, estatísticas e o agregado anonimizado do admin.

Erros saem como ``ErroConta`` (status HTTP, código curto, mensagem), como o resto da API.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Collection, Mapping
from dataclasses import asdict, dataclass, replace
from decimal import Decimal
from typing import Any

from sinais.backtest.metricas import wilson
from sinais.contas.servico import ErroConta
from sinais.core.dominio import ATIVOS_V1, ROTULOS_EXPIRACAO, Direcao, Expiracao
from sinais.core.tempo import InstanteMs, Relogio
from sinais.corretoras.regras import PERFIS
from sinais.diario.csv import gerar_csv
from sinais.diario.estatisticas import RelatorioSemanal, Resumo, relatorio_semanal, resumir
from sinais.diario.imagens import ErroPrint, validar_print
from sinais.diario.importacao import LinhaPrevia, Mapeamento, linhas_de_dados, previa
from sinais.diario.modelos import (
    CORRETORAS,
    EDICAO_TOQUE_MS,
    NovaOperacao,
    Operacao,
    Preferencias,
    Print,
)
from sinais.diario.repositorio import RepositorioDiario
from sinais.diario.risco import EstadoRisco, estado_risco
from sinais.operacoes.liquidacao import ResultadoOperacao, liquidar_operacao
from sinais.operacoes.liquidador import FOLGA_MS, preco_1s, preco_no_vencimento
from sinais.persistencia.repositorio import RepositorioCandles

SIMBOLOS = tuple(a.simbolo for a in ATIVOS_V1)
VALOR_MAXIMO = 100_000_000  # R$ 1 milhão por operação: acima disso é erro de digitação
MINIMO_USUARIOS_AGREGADO = 5
COTA_PRINTS = (200, 200 * 1024 * 1024)  # por usuário: quantidade e bytes
LIMITE_PRINTS_HORA = 30
# Registrados pelo servidor no "Entrei": travados depois de 5 min. O resto (resultado, nota,
# setup, print, corretora, valor, payout) o usuário corrige quando quiser.
CAMPOS_DO_SERVIDOR = frozenset({"entrada_t", "preco_entrada", "direcao", "simbolo", "expiracao"})
# Mudar estes invalida o resultado calculado pela Binance (a operação é liquidada de novo).
CAMPOS_DA_LIQUIDACAO = frozenset({"direcao", "entrada_t", "expiracao", "simbolo", "corretora"})
_FUTURO_TOLERADO_MS = 60_000

type PrecoAoVivo = Callable[[str], Decimal | None]
type PayoutVigente = Callable[[str, str, Expiracao], Awaitable[float | None]]
# (chave, janela em s) → quantas vezes nesta janela (contador do Redis em produção)
type Limitador = Callable[[str, int], Awaitable[int]]


@dataclass(frozen=True, slots=True)
class EntradaManual:
    simbolo: str
    direcao: Direcao
    expiracao: Expiracao
    corretora: str
    entrada_t: InstanteMs
    valor_centavos: int
    payout: float
    resultado: ResultadoOperacao | None = None
    preco_entrada: Decimal | None = None
    nota: str = ""
    setup: str = ""
    print_id: int | None = None
    sinal_id: str | None = None


@dataclass(frozen=True, slots=True)
class ResultadoImportacao:
    importadas: int
    ignoradas: int


@dataclass(frozen=True, slots=True)
class GrupoAgregado:
    simbolo: str
    expiracao: str
    usuarios: int
    n: int
    win: int
    loss: int
    taxa: float | None
    wilson_inf: float | None
    wilson_sup: float | None


@dataclass(frozen=True, slots=True)
class Agregado:
    usuarios_consentidos: int | None  # None com menos de 5 (não revela um total pequeno)
    grupos: list[GrupoAgregado]
    ocultos: int  # grupos com menos de 5 usuários (não mostrados)


def _422(mensagem: str, codigo: str = "validacao") -> ErroConta:
    return ErroConta(422, codigo, mensagem)


def _404() -> ErroConta:
    return ErroConta(404, "nao_encontrado", "Operação não encontrada.")


class ServicoDiario:
    def __init__(
        self,
        repo: RepositorioDiario,
        relogio: Relogio,
        preco_ao_vivo: PrecoAoVivo,
        payout_vigente: PayoutVigente,
        limitar: Limitador | None = None,
        limite_prints_hora: int = LIMITE_PRINTS_HORA,
    ) -> None:
        self.repo = repo
        self._relogio = relogio
        self._preco = preco_ao_vivo
        self._payout_vigente = payout_vigente
        self._limitar = limitar
        self._limite_prints_hora = limite_prints_hora
        self._cota = COTA_PRINTS

    # ------------------------------------------------------------ validações
    def _validar(
        self, simbolo: str, corretora: str, valor: int, payout: float, entrada_t: int | None
    ) -> None:
        if simbolo not in SIMBOLOS:
            raise ErroConta(422, "ativo_desconhecido", "Ativo não suportado.")
        if corretora not in CORRETORAS:
            raise _422("Corretora não suportada.", "corretora_invalida")
        if not 0 <= valor <= VALOR_MAXIMO:
            raise _422("Valor da operação inválido.")
        if not 0 < payout <= 1:
            raise _422("O payout deve estar entre 0% e 100%.")
        if entrada_t is not None and entrada_t > self._relogio.agora_ms() + _FUTURO_TOLERADO_MS:
            raise _422("O horário de entrada não pode estar no futuro.")

    async def _payout(self, prefs: Preferencias, simbolo: str, e: Expiracao) -> float:
        if prefs.payout is not None:
            return prefs.payout
        vigente = await self._payout_vigente(prefs.corretora, simbolo, e)
        return vigente if vigente is not None else PERFIS[prefs.corretora].payout[e]

    def _vencimento(self, corretora: str, e: Expiracao, entrada_t: int) -> int:
        return PERFIS[corretora].regras[e].vencimento_para(entrada_t)

    @staticmethod
    def _valor_padrao(prefs: Preferencias) -> int:
        if prefs.valor_centavos is not None:
            return prefs.valor_centavos
        if prefs.banca_centavos is not None:
            return round(prefs.banca_centavos * prefs.risco_pct / 100)
        return 0

    # --------------------------------------------------------------- criação
    async def entrei(
        self,
        usuario_id: int,
        simbolo: str,
        direcao: Direcao,
        expiracao: Expiracao,
        sinal_id: str | None = None,
    ) -> Operacao:
        """Um toque: instante = relógio do servidor; preço = último preço ao vivo (Binance);
        corretora, payout e valor das preferências. Editável por 5 minutos."""
        if simbolo not in SIMBOLOS:
            raise ErroConta(422, "ativo_desconhecido", "Ativo não suportado.")
        if direcao not in (Direcao.COMPRA, Direcao.VENDA):
            raise _422("Direção inválida.")
        preco = self._preco(simbolo)
        if preco is None:
            raise ErroConta(
                409, "preco_indisponivel", "Preço ao vivo indisponível agora. Tente de novo."
            )
        prefs = await self.repo.preferencias(usuario_id)
        agora = self._relogio.agora_ms()
        return await self.repo.inserir(
            NovaOperacao(
                usuario_id=usuario_id, simbolo=simbolo, direcao=direcao, expiracao=expiracao,
                corretora=prefs.corretora, entrada_t=agora,
                vencimento_t=self._vencimento(prefs.corretora, expiracao, agora),
                preco_entrada=preco, valor_centavos=self._valor_padrao(prefs),
                payout=await self._payout(prefs, simbolo, expiracao), origem="toque",
                criado_em=agora, sinal_id=sinal_id,
            )
        )  # fmt: skip

    async def criar(self, usuario_id: int, d: EntradaManual) -> Operacao:
        self._validar(d.simbolo, d.corretora, d.valor_centavos, d.payout, d.entrada_t)
        await self._conferir_print(usuario_id, d.print_id)
        return await self.repo.inserir(
            NovaOperacao(
                usuario_id=usuario_id, simbolo=d.simbolo, direcao=d.direcao,
                expiracao=d.expiracao, corretora=d.corretora, entrada_t=d.entrada_t,
                vencimento_t=self._vencimento(d.corretora, d.expiracao, d.entrada_t),
                preco_entrada=d.preco_entrada, valor_centavos=d.valor_centavos, payout=d.payout,
                origem="manual", criado_em=self._relogio.agora_ms(), nota=d.nota, setup=d.setup,
                sinal_id=d.sinal_id, print_id=d.print_id, resultado=d.resultado,
                resultado_fonte="manual" if d.resultado is not None else None,
            )
        )  # fmt: skip

    async def _conferir_print(self, usuario_id: int, print_id: int | None) -> None:
        if print_id is not None and await self.repo.obter_print(usuario_id, print_id) is None:
            raise ErroConta(404, "nao_encontrado", "Print não encontrado.")

    # --------------------------------------------------------- edição e leitura
    async def obter(self, usuario_id: int, id_: int) -> Operacao:
        o = await self.repo.obter(usuario_id, id_)
        if o is None:
            raise _404()
        return o

    async def editar(self, usuario_id: int, id_: int, campos: Mapping[str, Any]) -> Operacao:
        """Resultado, nota, setup, print, corretora, valor e payout: sempre. Os campos que o
        servidor registrou no "Entrei" (horário, preço, direção, ativo, expiração) travam 5 min
        depois do toque. Mudar o que define a liquidação apaga o resultado da Binance (a
        operação é liquidada de novo); ``resultado: None`` volta ao automático."""
        o = await self.obter(usuario_id, id_)
        agora = self._relogio.agora_ms()
        novos = {
            k: v for k, v in campos.items() if getattr(o, k, object()) != v or k == "resultado"
        }
        travados = CAMPOS_DO_SERVIDOR & novos.keys()
        if o.origem == "toque" and travados and agora > o.criado_em + EDICAO_TOQUE_MS:
            raise ErroConta(
                409,
                "edicao_encerrada",
                "Horário, preço, direção, ativo e expiração do toque só mudam por 5 minutos; "
                "o resultado, a nota e o setup você corrige quando quiser.",
            )
        alvo = replace(o, **{k: v for k, v in novos.items() if k in o.__slots__})
        self._validar(alvo.simbolo, alvo.corretora, alvo.valor_centavos, alvo.payout,
                      alvo.entrada_t)  # fmt: skip
        if "print_id" in novos:
            await self._conferir_print(usuario_id, novos["print_id"])
        if {"entrada_t", "expiracao", "corretora"} & novos.keys():
            novos["vencimento_t"] = self._vencimento(alvo.corretora, alvo.expiracao, alvo.entrada_t)
        limpar = {"resultado": None, "resultado_fonte": None, "preco_final": None,
                  "preco_entrada_binance": None}  # fmt: skip
        if "resultado" in novos:
            if novos["resultado"] is None:
                novos.update(limpar)
            else:
                novos["resultado_fonte"] = "manual"
        elif CAMPOS_DA_LIQUIDACAO & novos.keys() and o.resultado_fonte == "binance":
            novos.update(limpar)
        r = await self.repo.atualizar(usuario_id, id_, novos)
        if r is None:
            raise _404()
        return r

    async def apagar(self, usuario_id: int, id_: int) -> None:
        if not await self.repo.apagar(usuario_id, id_):
            raise _404()

    async def listar(
        self, usuario_id: int, inicio: int | None = None, fim: int | None = None
    ) -> list[Operacao]:
        if inicio is not None and fim is not None and fim < inicio:
            raise _422("O fim deve ser posterior ao início.", "periodo_invalido")
        return await self.repo.listar(usuario_id, inicio, fim)

    async def estatisticas(
        self, usuario_id: int, inicio: int | None = None, fim: int | None = None
    ) -> Resumo:
        return resumir(await self.listar(usuario_id, inicio, fim))

    async def relatorio_semanal(self, usuario_id: int) -> RelatorioSemanal:
        return relatorio_semanal(await self.repo.listar(usuario_id), self._relogio.agora_ms())

    async def risco(self, usuario_id: int) -> EstadoRisco:
        agora = self._relogio.agora_ms()
        ops = await self.repo.listar(usuario_id, agora - 2 * 86_400_000, None)
        return estado_risco(ops, await self.repo.preferencias(usuario_id), agora)

    async def csv(self, usuario_id: int) -> str:
        return gerar_csv(await self.repo.listar(usuario_id))

    async def apagar_tudo(self, usuario_id: int) -> int:
        return await self.repo.apagar_tudo(usuario_id)

    # ----------------------------------------------------------------- prints
    async def salvar_print(self, usuario_id: int, dados: bytes, tipo_declarado: str) -> Print:
        """PNG/JPEG pelos bytes mágicos, igual ao tipo declarado; limite por hora e cota."""
        try:
            tipo = validar_print(dados)
        except ErroPrint as e:
            raise ErroConta(422, e.codigo, e.mensagem) from None
        if tipo != tipo_declarado.split(";")[0].strip().lower():
            raise ErroConta(422, "print_invalido", "O tipo do arquivo não confere com a imagem.")
        if self._limitar is not None:
            n = await self._limitar(f"diario:prints:{usuario_id}", 3600)
            if n > self._limite_prints_hora:
                raise ErroConta(
                    429, "muitas_tentativas", "Muitos prints em pouco tempo. Tente mais tarde."
                )
        quantos, bytes_ = await self.repo.uso_prints(usuario_id)
        if quantos + 1 > self._cota[0] or bytes_ + len(dados) > self._cota[1]:
            raise ErroConta(
                422,
                "cota_prints",
                "Limite de prints atingido (200 prints ou 200 MB). Apague alguns.",
            )
        return await self.repo.salvar_print(usuario_id, tipo, dados, self._relogio.agora_ms())

    async def apagar_print(self, usuario_id: int, id_: int) -> None:
        if not await self.repo.apagar_print(usuario_id, id_):
            raise ErroConta(404, "nao_encontrado", "Print não encontrado.")

    async def obter_print(self, usuario_id: int, id_: int) -> tuple[Print, bytes]:
        item = await self.repo.obter_print(usuario_id, id_)
        if item is None:
            raise ErroConta(404, "nao_encontrado", "Print não encontrado.")
        return item

    # ------------------------------------------------------------- preferências
    async def preferencias(self, usuario_id: int) -> Preferencias:
        return await self.repo.preferencias(usuario_id)

    async def salvar_preferencias(self, usuario_id: int, p: Preferencias) -> Preferencias:
        """Preferências do usuário. O consentimento registra o instante (LGPD); revogar apaga."""
        if p.corretora not in CORRETORAS:
            raise _422("Corretora não suportada.", "corretora_invalida")
        if p.payout is not None and not 0 < p.payout <= 1:
            raise _422("O payout deve estar entre 0% e 100%.")
        if not 0 < p.risco_pct <= 10:
            raise _422("O risco por operação deve ficar entre 0,1% e 10% da banca.")
        if not 0 <= p.max_perdas_seguidas <= 20:
            raise _422("Limite de perdas seguidas inválido.")
        for v in (p.valor_centavos, p.banca_centavos, p.stop_perda_centavos,
                  p.stop_ganho_centavos):  # fmt: skip
            if v is not None and not 0 <= v <= VALOR_MAXIMO * 100:
                raise _422("Valor inválido.")
        atual = await self.repo.preferencias(usuario_id)
        if p.consentimento_dados:
            em = atual.consentimento_em if atual.consentimento_dados else None
            p = replace(p, consentimento_em=em or self._relogio.agora_ms())
        else:
            p = replace(p, consentimento_em=None)
        p = replace(p, mapeamentos=p.mapeamentos or atual.mapeamentos)
        await self.repo.salvar_preferencias(usuario_id, p)
        return p

    # --------------------------------------------------------------- importação
    async def previa(
        self,
        usuario_id: int,
        corretora: str,
        texto: str,
        m: Mapeamento,
        confirmar: Collection[int] = (),
    ) -> list[LinhaPrevia]:
        if corretora not in CORRETORAS:
            raise _422("Corretora não suportada.", "corretora_invalida")
        prefs = await self.repo.preferencias(usuario_id)
        mapas = {**prefs.mapeamentos, corretora: _mapa_json(m)}
        await self.repo.salvar_preferencias(usuario_id, replace(prefs, mapeamentos=mapas))
        return previa(texto, m, await self.repo.listar(usuario_id), confirmar)

    async def importar(
        self,
        usuario_id: int,
        corretora: str,
        texto: str,
        m: Mapeamento,
        print_id: int | None,
        confirmar: Collection[int] = (),
    ) -> ResultadoImportacao:
        """Revalida tudo no servidor (a prévia do navegador não vale como prova) e grava, numa
        transação com trava por usuário, só as linhas válidas, não duplicadas e as "possíveis
        duplicadas" que o usuário confirmou."""
        if corretora not in CORRETORAS:
            raise _422("Corretora não suportada.", "corretora_invalida")
        await self._conferir_print(usuario_id, print_id)
        prefs = replace(await self.repo.preferencias(usuario_id), corretora=corretora)
        agora = self._relogio.agora_ms()
        padrao = {(s, e): await self._payout(prefs, s, e) for s in SIMBOLOS for e in Expiracao}
        _, excedentes = linhas_de_dados(texto, m.cabecalho)
        total = [0]

        def preparar(existentes: list[Operacao]) -> list[NovaOperacao]:
            linhas = previa(texto, m, existentes, confirmar)
            total[0] = len(linhas)
            novas = []
            for li in linhas:
                d = li.dados
                if not li.valida or d is None or d.entrada_t > agora + _FUTURO_TOLERADO_MS:
                    continue
                payout = d.payout or padrao[(d.simbolo, d.expiracao)]
                novas.append(
                    NovaOperacao(
                        usuario_id=usuario_id, simbolo=d.simbolo, direcao=d.direcao,
                        expiracao=d.expiracao, corretora=corretora, entrada_t=d.entrada_t,
                        vencimento_t=self._vencimento(corretora, d.expiracao, d.entrada_t),
                        preco_entrada=d.preco_entrada, valor_centavos=d.valor_centavos,
                        payout=payout, origem="importado", criado_em=agora, print_id=print_id,
                        resultado=d.resultado,
                        resultado_fonte="manual" if d.resultado is not None else None,
                    )
                )  # fmt: skip
            return novas

        feitas = await self.repo.inserir_lote_exclusivo(usuario_id, preparar)
        return ResultadoImportacao(len(feitas), total[0] - len(feitas) + excedentes)

    # ------------------------------------------------------------------ admin
    async def agregado_admin(self) -> Agregado:
        """Só quem consentiu; nenhum id; grupos com menos de 5 usuários ficam ocultos."""
        ops = await self.repo.operacoes_consentidas()
        por: dict[tuple[str, str], list[Operacao]] = {}
        for o in ops:
            por.setdefault((o.simbolo, ROTULOS_EXPIRACAO[o.expiracao]), []).append(o)
        grupos, ocultos = [], 0
        for (simbolo, exp), lista in sorted(por.items()):
            usuarios = len({o.usuario_id for o in lista})
            if usuarios < MINIMO_USUARIOS_AGREGADO:
                ocultos += 1
                continue
            w = sum(1 for o in lista if o.resultado is ResultadoOperacao.WIN)
            lo = sum(1 for o in lista if o.resultado is ResultadoOperacao.LOSS)
            inf, sup = wilson(w, w + lo) if w + lo else (None, None)
            grupos.append(
                GrupoAgregado(
                    simbolo,
                    exp,
                    usuarios,
                    len(lista),
                    w,
                    lo,
                    w / (w + lo) if w + lo else None,
                    inf,
                    sup,
                )  # fmt: skip
            )
        consentidos = len({o.usuario_id for o in ops})
        return Agregado(
            consentidos if consentidos >= MINIMO_USUARIOS_AGREGADO else None, grupos, ocultos
        )


def _mapa_json(m: Mapeamento) -> dict[str, Any]:
    return {k: v for k, v in asdict(m).items()}


def mapeamento_de(dados: Mapping[str, Any]) -> Mapeamento:
    return Mapeamento(
        colunas={str(k): int(v) for k, v in dict(dados.get("colunas", {})).items()},
        cabecalho=bool(dados.get("cabecalho", False)),
        expiracao_padrao=dados.get("expiracao_padrao"),
    )


class LiquidadorDiario:
    """Resultado automático pela Binance ("a corretora pode diferir"): preço de referência no
    instante da entrada e no vencimento (mesma regra dos sinais). Nunca sobrescreve o manual."""

    def __init__(self, repo: RepositorioDiario, candles: RepositorioCandles, relogio: Relogio):
        self._repo = repo
        self._candles = candles
        self._relogio = relogio

    async def rodar_uma_vez(self) -> int:
        agora = self._relogio.agora_ms()
        feitas = 0
        for o in await self._repo.pendentes_binance(agora - FOLGA_MS):
            final, definitivo = await preco_no_vencimento(
                self._candles, o.simbolo, o.vencimento_t, agora
            )
            if not definitivo:
                continue
            entrada = await preco_1s(self._candles, o.simbolo, o.entrada_t)
            await self._repo.liquidar(
                o.id, entrada, final, liquidar_operacao(o.direcao, entrada, final)
            )
            feitas += 1
        return feitas
