"""Métricas do negócio a partir das listas do banco (funções puras).

Definições (janela = últimos ``dias`` até ``agora``):

- **Assinantes ativos:** clientes com assinatura vigente agora (inclui planos gratuitos).
- **MRR:** soma, por assinante ativo, do preço do plano da assinatura vigente de maior fim,
  normalizado para 30 dias (``preço × 30 / duração``). Planos gratuitos não entram.
- **Churn:** dos assinantes ativos no início da janela, a fração que não está ativa agora.
- **Pagamentos por status:** pagamentos criados na janela, contagem e soma.
- **Receita:** soma dos aprovados na janela (pela data de aprovação, sem os revertidos).
- **Conversão:** dos autocadastros da janela, a fração com algum pagamento aprovado.

Para o volume da V1 (milhares de linhas) ler tudo é barato; com mais clientes, trocar por SQL.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from sinais.contas.modelos import Assinatura, Papel, Plano, Usuario
from sinais.core.tempo import InstanteMs
from sinais.negocio.modelos import Cadastro, Pagamento, StatusPagamento

_DIA_MS = 86_400_000


@dataclass(frozen=True, slots=True)
class Metricas:
    dias: int
    assinantes_ativos: int
    mrr_centavos: int
    novos_clientes: int
    novos_cadastros: int
    ativos_inicio: int
    cancelados: int
    churn: float | None
    receita_centavos: int
    conversao: float | None
    pagamentos_por_status: dict[str, dict[str, int]] = field(default_factory=dict)


def _ativos(assinaturas: Sequence[Assinatura], clientes: set[int], t: InstanteMs) -> set[int]:
    return {a.usuario_id for a in assinaturas if a.usuario_id in clientes and a.inicio <= t < a.fim}


def calcular_metricas(
    agora: InstanteMs,
    dias: int,
    usuarios: Sequence[Usuario],
    cadastros: Sequence[Cadastro],
    assinaturas: Sequence[Assinatura],
    planos: Sequence[Plano],
    pagamentos: Sequence[Pagamento],
) -> Metricas:
    inicio = agora - dias * _DIA_MS
    clientes = {u.id for u in usuarios if u.papel is Papel.CLIENTE}
    por_plano = {p.id: p for p in planos}
    ativos = _ativos(assinaturas, clientes, agora)
    ativos_inicio = _ativos(assinaturas, clientes, inicio)
    cancelados = len(ativos_inicio - ativos)

    mrr = 0
    for uid in ativos:
        vigentes = [a for a in assinaturas if a.usuario_id == uid and a.inicio <= agora < a.fim]
        a = max(vigentes, key=lambda x: (x.fim, x.id))
        p = por_plano.get(a.plano_id)
        if p is not None and p.preco_centavos > 0:
            mrr += round(p.preco_centavos * 30 / p.duracao_dias)

    por_status: dict[str, dict[str, int]] = {}
    for pg in pagamentos:
        if inicio <= pg.criado_em <= agora:
            item = por_status.setdefault(pg.status.value, {"n": 0, "valor_centavos": 0})
            item["n"] += 1
            item["valor_centavos"] += pg.valor_centavos
    receita = sum(
        pg.valor_centavos
        for pg in pagamentos
        if pg.status in (StatusPagamento.APROVADO, StatusPagamento.EM_DISPUTA)
        and pg.aprovado_em is not None
        and inicio <= pg.aprovado_em <= agora
    )
    novos_cad = [c for c in cadastros if inicio <= c.criado_em <= agora]
    pagantes = {
        pg.usuario_id
        for pg in pagamentos
        if pg.aprovado_em is not None or pg.status is StatusPagamento.APROVADO
    }
    convertidos = sum(1 for c in novos_cad if c.usuario_id in pagantes)
    return Metricas(
        dias=dias,
        assinantes_ativos=len(ativos),
        mrr_centavos=mrr,
        novos_clientes=sum(
            1 for u in usuarios if u.id in clientes and inicio <= u.criado_em <= agora
        ),
        novos_cadastros=len(novos_cad),
        ativos_inicio=len(ativos_inicio),
        cancelados=cancelados,
        churn=cancelados / len(ativos_inicio) if ativos_inicio else None,
        receita_centavos=receita,
        conversao=convertidos / len(novos_cad) if novos_cad else None,
        pagamentos_por_status=por_status,
    )
