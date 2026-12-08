"""Autocadastro de clientes (com consentimento LGPD), verificação de e-mail e redefinição de
senha.

- Respostas genéricas: cadastrar um e-mail já usado ou pedir redefinição de um e-mail
  desconhecido não revela se a conta existe (o dono de uma conta existente recebe um aviso).
- Tokens de 256 bits; o banco guarda só o SHA-256. O link leva o token no fragmento
  (``#token=…``), que o navegador não manda ao servidor: ele não aparece em logs de proxy.
- Contas de administrador nunca recebem link de redefinição (elas usam 2FA e ``criar_admin``).
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable

from sinais.contas.limites import ContadorLimites, chave_ip
from sinais.contas.modelos import NovoUsuario, Papel, StatusUsuario
from sinais.contas.repositorio import ErroEmailDuplicado
from sinais.contas.seguranca import gerar_token, hash_token
from sinais.contas.servico import ErroConta, ServicoContas, normalizar_email, validar_senha_nova
from sinais.logs import obter_logger
from sinais.negocio.email import EnviadorEmail, Mensagem
from sinais.negocio.modelos import Cadastro, TokenConta
from sinais.negocio.repositorio import RepositorioNegocio

_log = obter_logger(__name__)
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_HORA_S = 3600
VALIDADE_VERIFICACAO_MS = 48 * 3_600_000
VALIDADE_REDEFINICAO_MS = 3_600_000
VERSAO_TERMOS = "2026-12-01-rascunho"
VERSAO_PRIVACIDADE = "2026-12-01-rascunho"
TIPO_VERIFICACAO = "verificacao"
TIPO_REDEFINICAO = "redefinicao"
NOME_PRODUTO = "RAVORA"


def _h(texto: str) -> str:
    return hashlib.sha256(texto.encode()).hexdigest()


class ServicoCadastro:
    def __init__(
        self,
        repo: RepositorioNegocio,
        contas: ServicoContas,
        email: EnviadorEmail | None,
        contador: ContadorLimites,
        url_publica: str,
        limite_por_ip_hora: int = 5,
        limite_por_email_hora: int = 3,
    ) -> None:
        self._repo = repo
        self._contas = contas
        self._email = email
        self._contador = contador
        self._url = url_publica.rstrip("/")
        self._lim_ip = limite_por_ip_hora
        self._lim_email = limite_por_email_hora

    @property
    def habilitado(self) -> bool:
        return self._email is not None

    def _agora(self) -> int:
        return self._contas.relogio.agora_ms()

    async def _limitar(self, chave: str, limite: int) -> None:
        if await self._contador.incrementar(chave, _HORA_S) > limite:
            raise ErroConta(
                429, "muitas_tentativas", "Muitas tentativas. Aguarde um pouco e tente de novo."
            )

    async def _enviar(self, para: str, assunto: str, texto: str) -> None:
        if self._email is None:
            return
        try:
            await self._email.enviar(Mensagem(para, assunto, texto))
        except Exception as erro:  # noqa: BLE001 - falha de e-mail não derruba o fluxo
            _log.error("cadastro.email_falhou", extra={"campos": {"erro": type(erro).__name__}})

    async def _novo_token(self, usuario_id: int, tipo: str, validade_ms: int) -> str:
        await self._repo.apagar_tokens(usuario_id, tipo)
        token = gerar_token()
        agora = self._agora()
        await self._repo.criar_token(
            TokenConta(hash_token(token), usuario_id, tipo, agora, agora + validade_ms)
        )
        return token

    async def _enviar_verificacao(self, usuario_id: int, email: str, nome: str) -> None:
        token = await self._novo_token(usuario_id, TIPO_VERIFICACAO, VALIDADE_VERIFICACAO_MS)
        await self._enviar(
            email,
            f"Confirme seu e-mail — {NOME_PRODUTO}",
            f"Olá, {nome}!\n\nPara confirmar seu e-mail e liberar a assinatura, abra o link abaixo "
            f"(vale por 48 horas):\n\n{self._url}/verificar-email#token={token}\n\n"
            "Se você não criou esta conta, ignore este e-mail.\n",
        )

    # ---------------------------------------------------------------- cadastro
    async def cadastrar(
        self, email: str, nome: str, senha: str, aceite: bool, ip: str, user_agent: str
    ) -> None:
        if not self.habilitado:
            raise ErroConta(
                503, "cadastro_indisponivel", "O cadastro está temporariamente indisponível."
            )
        email = normalizar_email(email)
        nome = nome.strip()
        if not aceite:
            raise ErroConta(
                422,
                "consentimento_obrigatorio",
                "Para criar a conta, aceite os Termos de Uso e a Política de Privacidade.",
            )
        if not _EMAIL.match(email) or len(email) > 254:
            raise ErroConta(422, "email_invalido", "E-mail inválido.")
        if not 1 <= len(nome) <= 120:
            raise ErroConta(422, "nome_invalido", "Informe seu nome (até 120 caracteres).")
        validar_senha_nova(senha)
        await self._limitar(f"cadastro:ip:{chave_ip(ip)}", self._lim_ip)
        await self._limitar(f"cadastro:email:{_h(email)}", self._lim_email)
        agora = self._agora()
        senha_hash = await self._contas.gerar_hash(senha)
        try:
            u = await self._contas.repo.criar_usuario(
                NovoUsuario(email, nome, Papel.CLIENTE, senha_hash, agora)
            )
        except ErroEmailDuplicado:
            await self._enviar(
                email,
                f"Tentativa de cadastro — {NOME_PRODUTO}",
                "Alguém tentou criar uma conta com este e-mail, mas já existe uma conta "
                "com ele.\n\n"
                f"Se foi você, entre em {self._url}/login. Esqueceu a senha? Use "
                f"{self._url}/esqueci-senha.\n\nSe não foi você, ignore este e-mail.\n",
            )
            return
        await self._repo.criar_cadastro(
            Cadastro(
                usuario_id=u.id,
                criado_em=agora,
                email_verificado_em=None,
                termos_versao=VERSAO_TERMOS,
                privacidade_versao=VERSAO_PRIVACIDADE,
                consentimento_em=agora,
                consentimento_ip=ip[:64],
            )
        )
        await self._contas.repo.registrar_acesso(u.id, "cadastro", ip, user_agent, agora)
        _log.info("cadastro.criado", extra={"campos": {"usuario_id": u.id}})
        await self._enviar_verificacao(u.id, email, nome)

    async def verificado(self, usuario_id: int) -> bool:
        cad = await self._repo.cadastro(usuario_id)
        return cad is None or cad.email_verificado_em is not None

    async def verificar(self, token: str) -> None:
        agora = self._agora()
        t = await self._repo.usar_token(hash_token(token[:256]), TIPO_VERIFICACAO, agora)
        if t is None:
            raise ErroConta(
                422, "token_invalido", "Link inválido ou expirado. Peça um novo na sua conta."
            )
        await self._repo.marcar_email_verificado(t.usuario_id, agora)

    async def reenviar_verificacao(self, usuario_id: int) -> None:
        if await self.verificado(usuario_id):
            return
        await self._limitar(f"cadastro:reenvio:{usuario_id}", self._lim_email)
        u = await self._contas.repo.usuario_por_id(usuario_id)
        if u is not None:
            await self._enviar_verificacao(u.id, u.email, u.nome)

    # ---------------------------------------------------------------- senha
    async def esqueci(
        self,
        email: str,
        ip: str,
        agendar: Callable[..., None] | None = None,
    ) -> None:
        """Com ``agendar`` (tarefa em segundo plano da API) a busca da conta e o envio saem da
        resposta, para o tempo não revelar se o e-mail existe."""
        email = normalizar_email(email)
        await self._limitar(f"esqueci:ip:{chave_ip(ip)}", 10)
        await self._limitar(f"esqueci:email:{_h(email)}", self._lim_email)
        if agendar is None:
            await self._esqueci_enviar(email)
        else:
            agendar(self._esqueci_enviar, email)

    async def _esqueci_enviar(self, email: str) -> None:
        u = await self._contas.repo.usuario_por_email(email)
        if u is None or u.papel is not Papel.CLIENTE or u.status is not StatusUsuario.ATIVO:
            return
        token = await self._novo_token(u.id, TIPO_REDEFINICAO, VALIDADE_REDEFINICAO_MS)
        await self._enviar(
            u.email,
            f"Redefinição de senha — {NOME_PRODUTO}",
            f"Olá, {u.nome}!\n\nPara criar uma nova senha, abra o link abaixo (vale por 1 hora):"
            f"\n\n{self._url}/redefinir-senha#token={token}\n\n"
            "Se você não pediu a redefinição, ignore este e-mail: sua senha continua a mesma.\n",
        )

    async def redefinir(self, token: str, senha_nova: str, ip: str, user_agent: str) -> None:
        validar_senha_nova(senha_nova)
        agora = self._agora()
        t = await self._repo.usar_token(hash_token(token[:256]), TIPO_REDEFINICAO, agora)
        if t is None:
            raise ErroConta(
                422, "token_invalido", "Link inválido ou expirado. Peça uma nova redefinição."
            )
        u = await self._contas.repo.usuario_por_id(t.usuario_id)
        if u is None or u.papel is not Papel.CLIENTE:
            raise ErroConta(422, "token_invalido", "Link inválido ou expirado.")
        await self._contas.repo.atualizar_usuario(
            u.id, {"senha_hash": await self._contas.gerar_hash(senha_nova)}
        )
        await self._contas.repo.revogar_sessoes(u.id, agora, "senha_redefinida")
        await self._repo.marcar_email_verificado(u.id, agora)
        await self._contas.repo.registrar_acesso(u.id, "senha_redefinida", ip, user_agent, agora)
