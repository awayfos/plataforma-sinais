"""Escritor horário comprimido do livro de ofertas: rotação, finalização, teto e recuperação."""

import gzip
import json
import os
from pathlib import Path

from sinais.core.tempo import RelogioFixo
from sinais.livro.escritor import EscritorHorario, ler_arquivo

H = 3_600_000
T0 = 1795575600000 - 1795575600000 % H  # início de uma hora cheia


def arquivos(d: Path, sufixo: str = ".jsonl.gz") -> list[str]:
    return sorted(p.name for p in d.iterdir() if p.name.endswith(sufixo))


def test_escreve_jsonl_gzip_e_finaliza_ao_fechar(tmp_path: Path) -> None:
    rel = RelogioFixo(T0 + 5)
    e = EscritorHorario(tmp_path, "livro", 10**9, rel)
    e.escrever({"s": "spot:btcusdt@depth20@100ms", "d": {"bids": [["1", "2"]]}})
    e.escrever({"s": "x", "d": 2})
    assert arquivos(tmp_path) == []  # aberto: ainda .parcial
    assert len(arquivos(tmp_path, ".parcial")) == 1
    e.fechar()
    [nome] = arquivos(tmp_path)
    assert nome.startswith("livro-20261125T03-")
    linhas = ler_arquivo(tmp_path / nome)
    assert [x["s"] for x in linhas] == ["spot:btcusdt@depth20@100ms", "x"]
    assert linhas[0]["r"] == T0 + 5  # instante local de recebimento


def test_rotaciona_na_virada_da_hora(tmp_path: Path) -> None:
    rel = RelogioFixo(T0)
    e = EscritorHorario(tmp_path, "livro", 10**9, rel)
    e.escrever({"n": 1})
    rel.avancar(H - 1)
    e.escrever({"n": 2})
    rel.avancar(1)
    e.escrever({"n": 3})
    assert len(arquivos(tmp_path)) == 1  # a hora anterior já foi finalizada
    e.fechar()
    a, b = arquivos(tmp_path)
    assert [x["n"] for x in ler_arquivo(tmp_path / a)] == [1, 2]
    assert [x["n"] for x in ler_arquivo(tmp_path / b)] == [3]


def test_teto_apaga_os_mais_antigos(tmp_path: Path) -> None:
    rel = RelogioFixo(T0)
    e = EscritorHorario(tmp_path, "livro", 1, rel)  # teto minúsculo
    for i in range(4):
        e.escrever({"n": i, "pad": os.urandom(256).hex()})
        rel.avancar(H)
    e.escrever({"n": 99})
    # Sempre sobra pelo menos o arquivo mais novo finalizado (e o aberto).
    finalizados = arquivos(tmp_path)
    assert len(finalizados) == 1
    assert ler_arquivo(tmp_path / finalizados[0])[0]["n"] == 3
    e.fechar()


def test_retomada_finaliza_parcial_de_uma_queda(tmp_path: Path) -> None:
    parcial = tmp_path / "livro-20261126T22-1795572000000.jsonl.gz.parcial"
    with gzip.open(parcial, "wt") as f:
        f.write(json.dumps({"n": 1}) + "\n")
    # Arquivo truncado (queda no meio da escrita): a leitura aproveita o que der.
    bruto = gzip.compress(b'{"n": 1}\n{"n": 2}\n')
    truncado = tmp_path / "livro-20261126T21-1795568400000.jsonl.gz.parcial"
    truncado.write_bytes(bruto[:-8])
    e = EscritorHorario(tmp_path, "livro", 10**9, RelogioFixo(T0))
    assert len(arquivos(tmp_path)) == 2 and arquivos(tmp_path, ".parcial") == []
    assert ler_arquivo(tmp_path / "livro-20261126T21-1795568400000.jsonl.gz") == [
        {"n": 1},
        {"n": 2},
    ]
    e.fechar()


def test_outros_arquivos_do_diretorio_nao_sao_apagados(tmp_path: Path) -> None:
    (tmp_path / "LEIA-ME.txt").write_text("x" * 1000)
    rel = RelogioFixo(T0)
    e = EscritorHorario(tmp_path, "livro", 1, rel)
    e.escrever({"n": 1})
    rel.avancar(H)
    e.escrever({"n": 2})
    e.fechar()
    assert (tmp_path / "LEIA-ME.txt").exists()
