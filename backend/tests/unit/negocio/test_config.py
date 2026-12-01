import pytest

from sinais.core.config import ErroConfiguracao
from sinais.negocio.config import carregar_configuracao_negocio


def test_padroes_do_desenvolvimento() -> None:
    c = carregar_configuracao_negocio({})
    assert c.url_publica == "http://localhost:3000"
    assert c.mp_access_token is None and c.email is None


def test_producao_exige_https_e_segredo_do_webhook() -> None:
    with pytest.raises(ErroConfiguracao, match="SINAIS_URL_PUBLICA"):
        carregar_configuracao_negocio({"SINAIS_AMBIENTE": "prod", "SINAIS_URL_PUBLICA": "http://x"})
    with pytest.raises(ErroConfiguracao, match="SINAIS_MP_WEBHOOK_SEGREDO") as e:
        carregar_configuracao_negocio({"SINAIS_MP_ACCESS_TOKEN": "TEST-segredo-nao-vaza"})
    assert "segredo-nao-vaza" not in str(e.value)
    c = carregar_configuracao_negocio(
        {
            "SINAIS_AMBIENTE": "prod",
            "SINAIS_URL_PUBLICA": "https://sinais.exemplo.com/",
            "SINAIS_MP_ACCESS_TOKEN": "APP_USR-1",
            "SINAIS_MP_WEBHOOK_SEGREDO": "s",
        }
    )
    assert c.url_publica == "https://sinais.exemplo.com"
