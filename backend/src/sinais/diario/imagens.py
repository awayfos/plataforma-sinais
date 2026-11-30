"""Validação do print (captura de tela) enviado pelo usuário: até 2 MiB, só PNG ou JPEG
conferidos pelos bytes mágicos (a extensão e o Content-Type do navegador não valem)."""

from __future__ import annotations

LIMITE_PRINT = 2 * 1024 * 1024
_ASSINATURAS = ((b"\x89PNG\r\n\x1a\n", "image/png"), (b"\xff\xd8\xff", "image/jpeg"))


class ErroPrint(ValueError):
    def __init__(self, codigo: str, mensagem: str) -> None:
        super().__init__(mensagem)
        self.codigo = codigo
        self.mensagem = mensagem


def validar_print(dados: bytes) -> str:
    if len(dados) > LIMITE_PRINT:
        raise ErroPrint("print_grande", "O print deve ter no máximo 2 MB.")
    for assinatura, tipo in _ASSINATURAS:
        if dados.startswith(assinatura) and len(dados) > len(assinatura):
            return tipo
    raise ErroPrint("print_invalido", "Envie uma imagem PNG ou JPEG.")
