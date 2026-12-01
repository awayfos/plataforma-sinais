"""Métricas do negócio (funções puras) e agregação da saúde."""

import asyncio

from sinais.contas.modelos import Assinatura, Modo, Papel, Plano, StatusUsuario, Usuario
from sinais.negocio.metricas import calcular_metricas
from sinais.negocio.modelos import Cadastro, Pagamento, StatusPagamento
from sinais.negocio.saude import verificar_saude

from ..contas.dubles import T0, TODOS, D

MENSAL = Plano(1, "Mensal", 30, 6000, TODOS, True)
ANUAL = Plano(2, "Anual", 360, 36000, TODOS, True)
DEMO = Plano(3, "Demo", 30, 0, TODOS, True)


def usuario(uid: int, criado: int, papel: Papel = Papel.CLIENTE) -> Usuario:
    return Usuario(
        uid,
        f"u{uid}@x.com",
        "U",
        papel,
        StatusUsuario.ATIVO,
        "h",
        None,
        None,
        Modo.ESSENCIAL,
        {},
        criado,
    )


def assinatura(aid: int, uid: int, plano: int, inicio: int, fim: int) -> Assinatura:
    return Assinatura(aid, uid, plano, inicio, fim, "pix", inicio)


def pagamento(
    pid: int, uid: int, status: StatusPagamento, criado: int, valor: int = 6000
) -> Pagamento:
    return Pagamento(
        pid,
        f"r{pid}",
        uid,
        1,
        valor,
        status,
        "mercadopago",
        None,
        None,
        None,
        None,
        None,
        criado,
        criado,
        aprovado_em=criado if status is StatusPagamento.APROVADO else None,
    )


def cadastro(uid: int, t: int) -> Cadastro:
    return Cadastro(uid, t, t, "v", "v", t, "")


def test_metricas() -> None:
    usuarios = [usuario(i, T0 - 40 * D) for i in (1, 2, 3)] + [
        usuario(4, T0 - 5 * D),
        usuario(5, T0 - 3 * D),
        usuario(9, T0 - 100 * D, Papel.ADMIN),
    ]
    assinaturas = [
        assinatura(1, 1, 1, T0 - 40 * D, T0 + 10 * D),  # ativo, mensal
        assinatura(2, 2, 2, T0 - 40 * D, T0 + 300 * D),  # ativo, anual
        assinatura(3, 3, 1, T0 - 40 * D, T0 - 2 * D),  # venceu na janela: churn
        assinatura(4, 4, 3, T0 - 5 * D, T0 + 25 * D),  # demo grátis: ativo, sem MRR
    ]
    pagamentos = [
        pagamento(1, 4, StatusPagamento.PENDENTE, T0 - 4 * D),
        pagamento(2, 5, StatusPagamento.APROVADO, T0 - 2 * D),
        pagamento(3, 1, StatusPagamento.ESTORNADO, T0 - 1 * D),
        pagamento(4, 1, StatusPagamento.APROVADO, T0 - 60 * D),  # fora da janela
    ]
    m = calcular_metricas(
        T0,
        30,
        usuarios,
        [cadastro(4, T0 - 5 * D), cadastro(5, T0 - 3 * D)],
        assinaturas,
        [MENSAL, ANUAL, DEMO],
        pagamentos,
    )
    assert m.assinantes_ativos == 3
    assert m.mrr_centavos == 6000 + 3000
    assert m.novos_clientes == 2 and m.novos_cadastros == 2
    assert m.ativos_inicio == 3 and m.cancelados == 1
    assert m.churn == 1 / 3
    assert m.pagamentos_por_status["pendente"] == {"n": 1, "valor_centavos": 6000}
    assert m.pagamentos_por_status["aprovado"] == {"n": 1, "valor_centavos": 6000}
    assert m.receita_centavos == 6000
    assert m.conversao == 0.5


def test_metricas_vazias() -> None:
    m = calcular_metricas(T0, 30, [], [], [], [], [])
    assert (m.assinantes_ativos, m.mrr_centavos, m.churn, m.conversao) == (0, 0, None, None)


def test_saude_agrega_sondas_com_falha_e_tempo_limite() -> None:
    async def ok() -> dict[str, object]:
        return {"latencia_ms": 1}

    async def falha() -> dict[str, object]:
        raise RuntimeError("caiu")

    async def lenta() -> dict[str, object]:
        await asyncio.sleep(5)
        return {}

    r = asyncio.run(verificar_saude({"banco": ok, "redis": falha, "lenta": lenta}, timeout_s=0.05))
    assert r["status"] == "falha"
    assert r["componentes"]["banco"] == {"ok": True, "latencia_ms": 1}
    assert r["componentes"]["redis"] == {"ok": False, "erro": "RuntimeError"}
    assert r["componentes"]["lenta"] == {"ok": False, "erro": "tempo_esgotado"}
    assert asyncio.run(verificar_saude({"banco": ok}))["status"] == "ok"


def test_saude_alerta_sem_derrubar() -> None:
    async def velho() -> dict[str, object]:
        return {"alerta": "último candle há 10 min"}

    r = asyncio.run(verificar_saude({"candles": velho}))
    assert r["status"] == "alerta"
    assert r["componentes"]["candles"]["ok"] is True
