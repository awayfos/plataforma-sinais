import asyncio
from dataclasses import replace

from sinais.alertas.repositorio import Alerta
from sinais.core.dominio import Expiracao
from sinais.operacoes.liquidacao import ResultadoOperacao
from sinais.telegram.modelos import Vinculo
from sinais.telegram.notificacoes import Mercado, avaliar_alerta, fim_do_silencio, somente_publicos

from ..contas.dubles import T0, D
from .apoio import cena, inserir_sinal, ms_brt, usuarios


def test_somente_publicos_descarta_sombra() -> None:
    async def caso() -> None:
        c = await cena()
        await inserir_sinal(c, "sombra", exp=Expiracao.M1)
        await inserir_sinal(c, "publico", exp=Expiracao.M5)
        lista = await c.sinais.listar(None, None, None, None, 10)
        assert [s.modo for s in somente_publicos(lista)] == ["publico"]

    asyncio.run(caso())


def test_sinal_sombra_nunca_e_enviado_a_ninguem_e_publico_respeita_o_plano() -> None:
    async def caso() -> None:
        c = await cena()
        ana, bia = await usuarios(c)
        await c.vincular(ana, 5)
        await c.vincular(bia, 6)
        assert await c.notificador.varrer_sinais(c.agora) == 0  # primeira vez só marca o cursor
        c.agora += 10_000
        await inserir_sinal(c, "sombra", exp=Expiracao.M1, decisao=c.agora)
        await inserir_sinal(c, "sombra", "ETHUSDT", Expiracao.M30, decisao=c.agora)
        assert await c.notificador.varrer_sinais(c.agora) == 0 and c.fila.itens == []
        await inserir_sinal(c, "publico", "ETHUSDT", Expiracao.M15, decisao=c.agora)
        await inserir_sinal(c, "publico", "BTCUSDT", Expiracao.M5, decisao=c.agora)
        assert await c.notificador.varrer_sinais(c.agora) == 3  # Ana: 2; Bia: só BTC 5m
        assert len(c.textos(5)) == 2 and len(c.textos(6)) == 1
        assert "BTCUSDT" in c.textos(6)[0] and "Janela de entrada" in c.textos(6)[0]
        assert "Não é recomendação" in c.textos(6)[0] or "Operar envolve risco" in c.textos(6)[0]
        # sem repetição
        assert await c.notificador.varrer_sinais(c.agora + 1000) == 0

    asyncio.run(caso())


def test_resultado_win_loss_so_vai_a_quem_recebeu_o_sinal() -> None:
    async def caso() -> None:
        c = await cena()
        ana, bia = await usuarios(c)
        await c.vincular(ana, 5)
        await c.notificador.varrer_sinais(c.agora)
        c.agora += 10_000
        id_ = await inserir_sinal(c, "publico", decisao=c.agora)
        await c.notificador.varrer_sinais(c.agora)
        await c.vincular(bia, 6)  # entrou depois: não recebeu o sinal
        c.limpar()
        await c.sinais.liquidar(id_, None, None, ResultadoOperacao.WIN, c.agora + 700_000)
        c.agora += 700_000
        assert await c.notificador.varrer_sinais(c.agora) == 1
        assert "WIN" in c.textos(5)[0] and c.textos(6) == []
        assert await c.notificador.varrer_sinais(c.agora + 1000) == 0

    asyncio.run(caso())


def test_resultado_empate_ou_fora_da_tolerancia_nao_e_enviado() -> None:
    async def caso() -> None:
        c = await cena()
        ana, _ = await usuarios(c)
        await c.vincular(ana, 5)
        await c.notificador.varrer_sinais(c.agora)
        c.agora += 10_000
        id_ = await inserir_sinal(c, "publico", decisao=c.agora)
        await c.notificador.varrer_sinais(c.agora)
        c.limpar()
        await c.sinais.liquidar(id_, None, None, ResultadoOperacao.FORA_DA_TOLERANCIA, c.agora)
        assert await c.notificador.varrer_sinais(c.agora + 1000) == 0

    asyncio.run(caso())


def test_preferencias_pausa_e_silencio() -> None:
    async def caso() -> None:
        c = await cena(ms_brt(2026, 12, 8, 23))
        ana, bia = await usuarios(c)
        await c.vincular(ana, 5)
        await c.vincular(bia, 6)
        v = await c.repo.vinculo_por_usuario(ana)
        assert v is not None
        await c.repo.salvar_preferencias(replace(v, silencio=(22, 7)))
        v2 = await c.repo.vinculo_por_usuario(bia)
        assert v2 is not None
        await c.repo.salvar_preferencias(replace(v2, tipos={**v2.tipos, "sinais": False}))
        await c.notificador.varrer_sinais(c.agora)
        c.agora += 5000
        await inserir_sinal(c, "publico", decisao=c.agora)
        assert await c.notificador.varrer_sinais(c.agora) == 0  # Ana em silêncio, Bia desligou
        assert c.fila.itens == []

    asyncio.run(caso())


def test_fim_do_silencio_calcula_proxima_saida() -> None:
    v = Vinculo(1, 1, 0, silencio=(22, 7))
    assert fim_do_silencio(v, ms_brt(2026, 12, 8, 12)) is None
    assert fim_do_silencio(v, ms_brt(2026, 12, 8, 23)) == ms_brt(2026, 12, 9, 7)
    assert fim_do_silencio(v, ms_brt(2026, 12, 8, 3)) == ms_brt(2026, 12, 8, 7)
    assert fim_do_silencio(Vinculo(1, 1, 0), 0) is None


def alerta(tipo: str, **p: object) -> Alerta:
    return Alerta("x", 1, "BTCUSDT", tipo, dict(p), True, 0)


def test_avaliar_alerta_preco_exige_cruzamento() -> None:
    a = alerta("preco", nivel=100.0, sentido="acima")
    assert avaliar_alerta(a, Mercado(preco=101), 99) != []
    assert avaliar_alerta(a, Mercado(preco=101), 100.5) == []
    assert avaliar_alerta(a, Mercado(preco=101), None) == []
    b = alerta("preco", nivel=100.0, sentido="abaixo")
    assert avaliar_alerta(b, Mercado(preco=99), 101) != []
    assert avaliar_alerta(replace(a, ativo=False), Mercado(preco=101), 99) == []


def test_avaliar_alerta_regiao_rompimento_e_situacao() -> None:
    reg = {
        "regioes": {
            "resistencia": {"preco": 50.0, "distancia_atr": 0.3, "toques": 3},
            "suporte": {"preco": 40.0, "distancia_atr": 0.3, "toques": 2},
        }
    }
    f, msg = avaliar_alerta(alerta("regiao", margem_atr=0.5), Mercado(analise=reg), None)[0]
    assert "resistência" in msg and f.startswith("resistência")
    assert avaliar_alerta(alerta("regiao", margem_atr=0.2), Mercado(analise=reg), None) == []
    rom = {"t": 7, "estrutura": {"ultimo_evento": "BOS_ALTA", "evento_ha_min": 0}}
    assert "BOS de alta" in avaliar_alerta(alerta("rompimento"), Mercado(analise=rom), None)[0][1]
    rom["estrutura"]["evento_ha_min"] = 3  # type: ignore[index]
    assert avaliar_alerta(alerta("rompimento"), Mercado(analise=rom), None) == []
    sit = {"itens": [{"variacao": "S1", "nome": "Topo", "aponta_para": "baixa", "decisao_t": 9}]}
    m = avaliar_alerta(alerta("situacao", variacao="S1"), Mercado(situacoes=sit), None)[0][1]
    assert "não é sinal" in m
    assert avaliar_alerta(alerta("situacao", variacao="S2"), Mercado(situacoes=sit), None) == []


def test_varredura_de_alertas_dispara_uma_vez_e_respeita_plano() -> None:
    async def caso() -> None:
        c = await cena()
        ana, bia = await usuarios(c)
        await c.vincular(ana, 5)
        await c.vincular(bia, 6)
        await c.alertas.inserir(
            Alerta("p1", ana, "BTCUSDT", "preco", {"nivel": 100.0, "sentido": "acima"}, True, 0)
        )
        await c.alertas.inserir(
            Alerta("e1", bia, "ETHUSDT", "preco", {"nivel": 10.0, "sentido": "acima"}, True, 0)
        )
        await c.alertas.inserir(
            Alerta("s1", bia, "BTCUSDT", "situacao", {"variacao": None}, True, 0)
        )
        sit = {
            "itens": [{"variacao": "S1", "nome": "Topo", "aponta_para": "baixa", "decisao_t": 9}]
        }
        c.mercado["BTCUSDT"] = Mercado(preco=99, situacoes=sit)
        c.mercado["ETHUSDT"] = Mercado(preco=9)
        assert await c.notificador.varrer_alertas(c.agora) == 0  # primeira leitura: sem "anterior"
        c.mercado["BTCUSDT"] = Mercado(preco=101, situacoes=sit)
        c.mercado["ETHUSDT"] = Mercado(preco=11)
        assert await c.notificador.varrer_alertas(c.agora + 5000) == 1
        assert "cruzou acima" in c.textos(5)[0] and c.textos(6) == []  # Bia: sem ETH e sem avançado
        assert not (await c.alertas.obter(ana, "p1")).ativo  # type: ignore[union-attr]
        assert await c.notificador.varrer_alertas(c.agora + 10_000) == 0

    asyncio.run(caso())


def test_relatorio_semanal_segunda_9h_uma_vez_por_semana() -> None:
    async def caso() -> None:
        seg = ms_brt(2026, 12, 7, 9, 5)
        c = await cena(seg)
        ana, _ = await usuarios(c, fim=seg + 100 * D)
        await c.vincular(ana, 5)
        assert await c.notificador.varrer_semanal(ms_brt(2026, 12, 7, 8, 59)) == 0
        assert await c.notificador.varrer_semanal(seg) == 1
        assert "relatório semanal" in c.textos(5)[0]
        assert await c.notificador.varrer_semanal(seg + 3_600_000) == 0  # mesma semana
        assert await c.notificador.varrer_semanal(ms_brt(2026, 12, 8, 9, 5)) == 0  # terça
        assert (
            await c.notificador.varrer_semanal(ms_brt(2026, 12, 14, 9, 5)) == 1
        )  # próxima segunda

    asyncio.run(caso())


def test_assinatura_vencendo_em_3_dias_avisa_uma_vez() -> None:
    async def caso() -> None:
        c = await cena()
        ana, bia = await usuarios(c, fim=T0 + 2 * D)
        await c.vincular(ana, 5)
        assert await c.notificador.varrer_conta(c.agora) == 1
        assert "vence em" in c.textos(5)[0]
        assert await c.notificador.varrer_conta(c.agora + 1000) == 0
        c2 = await cena()
        a2, _ = await usuarios(c2, fim=T0 + 10 * D)
        await c2.vincular(a2, 5)
        assert await c2.notificador.varrer_conta(c2.agora) == 0

    asyncio.run(caso())
