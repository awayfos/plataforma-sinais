"""Site público: planos à venda, o que está ligado (cadastro/pagamentos) e saúde mínima."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from sinais.api import esquemas_negocio as en
from sinais.api.dependencias import Svc
from sinais.api.visoes import plano_saida
from sinais.negocio.saude import verificar_saude

rotas = APIRouter(tags=["público"])


@rotas.get("/api/publico/planos", response_model=list[en.PlanoPublico])
async def planos(s: Svc) -> list[en.PlanoPublico]:
    """Planos ativos com preço (os gratuitos, como os de demonstração, não aparecem)."""
    vendidos = [p for p in await s.contas.repo.listar_planos() if p.ativo and p.preco_centavos > 0]
    vendidos.sort(key=lambda p: (p.duracao_dias, p.preco_centavos))
    return [
        en.PlanoPublico(
            id=p.id,
            nome=p.nome,
            duracao_dias=p.duracao_dias,
            preco_centavos=p.preco_centavos,
            recursos=plano_saida(p).recursos,
        )
        for p in vendidos
    ]


@rotas.get("/api/publico/config", response_model=en.ConfigPublica)
async def config(s: Svc) -> en.ConfigPublica:
    n = s.negocio
    return en.ConfigPublica(
        cadastro=bool(n and n.cadastro.habilitado),
        pagamentos=bool(n and n.pagamentos.habilitado),
        pagamentos_teste=bool(n and n.pagamentos.modo_teste),
    )


@rotas.get("/api/saude", response_model=en.Saude, responses={503: {"model": en.Saude}})
async def saude(s: Svc) -> JSONResponse:
    """Para monitores de disponibilidade e healthchecks: banco e Redis, sem detalhes."""
    sondas = s.negocio.sondas_publicas if s.negocio else {}
    r = await verificar_saude(sondas, timeout_s=2.0)
    status = "falha" if r["status"] == "falha" else "ok"
    return JSONResponse({"status": status}, status_code=503 if status == "falha" else 200)
