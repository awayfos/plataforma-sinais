"""Tipos do Telegram: vínculos, preferências, tokens de ligação, posts do canal e contato."""

from __future__ import annotations

from dataclasses import dataclass, field

# Tipos de notificação que o usuário liga/desliga.
TIPOS = ("alertas", "sinais", "resultados", "relatorio", "conta")
ROTULOS_TIPOS = {
    "alertas": "Meus alertas",
    "sinais": "Sinais públicos aprovados",
    "resultados": "Resultados dos sinais",
    "relatorio": "Relatório semanal",
    "conta": "Avisos da conta",
}
# Sensíveis ao tempo: durante o silêncio são descartados (não chegam atrasados).
TIPOS_URGENTES = frozenset({"alertas", "sinais"})


def tipos_padrao() -> dict[str, bool]:
    return dict.fromkeys(TIPOS, True)


@dataclass(frozen=True, slots=True)
class Vinculo:
    usuario_id: int
    chat_id: int
    vinculado_em: int
    pausado: bool = False
    tipos: dict[str, bool] = field(default_factory=tipos_padrao)
    # Horas (0-23, America/Sao_Paulo) de início e fim do silêncio; None = sem silêncio.
    silencio: tuple[int, int] | None = None

    def quer(self, tipo: str) -> bool:
        return not self.pausado and self.tipos.get(tipo, True)


@dataclass(frozen=True, slots=True)
class TokenLigacao:
    token_hash: str
    usuario_id: int
    criado_em: int
    expira_em: int
    usado_em: int | None = None


@dataclass(frozen=True, slots=True)
class Post:
    id: int
    texto: str
    agendado_para: int
    status: str  # agendado | enviado | cancelado | falhou
    criado_por: int | None
    criado_em: int
    enviado_em: int | None = None


@dataclass(frozen=True, slots=True)
class Contato:
    """Telefone opcional e consentimento (LGPD) para mensagens por WhatsApp/Telegram."""

    usuario_id: int
    telefone: str | None
    consentimento: bool
    consentimento_em: int | None
    revogado_em: int | None
    atualizado_em: int
