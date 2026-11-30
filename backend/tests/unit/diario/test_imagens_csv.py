import pytest

from sinais.diario.csv import gerar_csv
from sinais.diario.imagens import LIMITE_PRINT, ErroPrint, validar_print

from .apoio import R, op

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 32


def test_print_aceita_png_e_jpeg_pelos_bytes() -> None:
    assert validar_print(PNG) == "image/png"
    assert validar_print(JPG) == "image/jpeg"


@pytest.mark.parametrize("dados", [b"", b"GIF89a....", b"<svg onload=alert(1)>", b"%PDF-1.7"])
def test_print_recusa_outros_tipos(dados: bytes) -> None:
    with pytest.raises(ErroPrint) as e:
        validar_print(dados)
    assert e.value.codigo == "print_invalido"


def test_print_recusa_acima_de_2_mib() -> None:
    assert LIMITE_PRINT == 2 * 1024 * 1024
    validar_print(PNG + b"\x00" * (LIMITE_PRINT - len(PNG)))
    with pytest.raises(ErroPrint) as e:
        validar_print(PNG + b"\x00" * (LIMITE_PRINT - len(PNG) + 1))
    assert e.value.codigo == "print_grande"


def test_csv_com_cabecalho_ponto_e_virgula_e_sem_injecao_de_formula() -> None:
    from dataclasses import replace

    texto = gerar_csv([replace(op(0, R.WIN), nota='=HYPERLINK("x")', setup="+rompimento")])
    linhas = texto.strip().splitlines()
    assert linhas[0].startswith("id;ativo;direcao;expiracao;corretora;entrada")
    assert "'=HYPERLINK" in linhas[1] and "'+rompimento" in linhas[1]
    assert ";WIN;" in linhas[1] and ";8,60;" in linhas[1]
