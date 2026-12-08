"""Quiz corrigido no servidor, conclusão com 70%, melhor nota e certificado por trilha."""

import asyncio
from pathlib import Path

import pytest

from sinais.aprender.progresso import (
    AulaInexistente,
    RepositorioProgressoMemoria,
    ServicoAprender,
)
from sinais.core.tempo import RelogioFixo

from .apoio import ERRADAS, GABARITO, catalogo_teste

T = 1_795_575_600_000


def servico(tmp_path: Path) -> ServicoAprender:
    return ServicoAprender(RepositorioProgressoMemoria(), RelogioFixo(T), catalogo_teste(tmp_path))


def test_nota_baixa_nao_conclui_e_a_melhor_nota_fica(tmp_path: Path) -> None:
    s = servico(tmp_path)
    r = asyncio.run(s.responder(1, "a1", ERRADAS))
    assert r.correcao.acertos == 0 and not r.correcao.aprovada
    assert r.registro.concluida_em is None and r.registro.tentativas == 1
    tres_de_cinco = GABARITO[:3] + ERRADAS[3:]
    r = asyncio.run(s.responder(1, "a1", tres_de_cinco))
    assert r.correcao.nota == pytest.approx(0.6) and r.registro.concluida_em is None
    r = asyncio.run(s.responder(1, "a1", GABARITO[:4] + ERRADAS[4:]))
    assert r.correcao.aprovada and r.registro.concluida_em == T
    r = asyncio.run(s.responder(1, "a1", ERRADAS))
    assert r.registro.melhor_nota == pytest.approx(0.8) and r.registro.concluida_em == T
    assert r.registro.tentativas == 4 and r.registro.versao == 2
    assert r.correcao.gabarito == tuple(GABARITO) and len(r.correcao.explicacoes) == 5


def test_certificado_quando_todas_as_aulas_da_trilha_estao_concluidas(tmp_path: Path) -> None:
    s = servico(tmp_path)
    assert asyncio.run(s.responder(1, "a1", GABARITO)).certificado_novo is None
    r = asyncio.run(s.responder(1, "a2", GABARITO))
    assert r.certificado_novo is not None and r.certificado_novo.trilha == "iniciante"
    assert len(r.certificado_novo.codigo) == 14
    assert asyncio.run(s.responder(1, "a2", GABARITO)).certificado_novo is None
    _, certificados = asyncio.run(s.progresso(1))
    assert [c.trilha for c in certificados] == ["iniciante"]


def test_progresso_isolado_por_usuario(tmp_path: Path) -> None:
    s = servico(tmp_path)
    asyncio.run(s.responder(1, "a1", GABARITO))
    asyncio.run(s.responder(1, "a2", GABARITO))
    aulas, certs = asyncio.run(s.progresso(2))
    assert aulas == [] and certs == []
    aulas, certs = asyncio.run(s.progresso(1))
    assert {a.aula_id for a in aulas} == {"a1", "a2"} and len(certs) == 1


def test_respostas_invalidas_e_aula_inexistente(tmp_path: Path) -> None:
    s = servico(tmp_path)
    with pytest.raises(ValueError):
        asyncio.run(s.responder(1, "a1", [0, 1]))
    with pytest.raises(ValueError):
        asyncio.run(s.responder(1, "a1", [9, 0, 0, 0, 0]))
    with pytest.raises(AulaInexistente):
        asyncio.run(s.responder(1, "nao-existe", GABARITO))
