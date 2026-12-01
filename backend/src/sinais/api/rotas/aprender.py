"""``/api/aprender/*``: cursos. Exigem sessão, assinatura ativa e ``recursos.cursos`` no plano.

O conteúdo vem do pacote (``sinais.aprender.conteudo``); o gabarito do quiz só sai depois da
resposta, na correção feita aqui no servidor. Nenhuma rota recebe id de usuário: tudo é da sessão.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Path

from sinais.api import esquemas_educacao as e
from sinais.api.dependencias import Assinante, Mutacao, Svc
from sinais.api.erros import RESPOSTAS_ERRO
from sinais.api.esquemas import RespostaErro
from sinais.api.servicos import Servicos
from sinais.aprender.conteudo import NOTA_MINIMA, Aula
from sinais.aprender.progresso import AulaInexistente, Certificado, RegistroAula
from sinais.contas.contexto import Contexto
from sinais.contas.servico import ErroConta

rotas = APIRouter(prefix="/api/aprender", tags=["aprender"], responses=RESPOSTAS_ERRO)

AulaId = Annotated[str, Path(min_length=1, max_length=80, pattern=r"^[a-z0-9-]+$")]


def exigir_cursos(ctx: Contexto) -> Contexto:
    if ctx.admin or (ctx.plano is not None and ctx.plano.recursos.cursos):
        return ctx
    raise ErroConta(
        403, "recurso_nao_incluido", "A área de cursos e o modo treino não estão no seu plano."
    )


async def aluno(ctx: Assinante) -> Contexto:
    return exigir_cursos(ctx)


async def aluno_mutacao(ctx: Mutacao, s: Svc) -> Contexto:
    s.contas.exigir_assinatura(ctx)
    return exigir_cursos(ctx)


Aluno = Annotated[Contexto, Depends(aluno)]
AlunoMutacao = Annotated[Contexto, Depends(aluno_mutacao)]


def _progresso(r: RegistroAula) -> e.ProgressoAula:
    return e.ProgressoAula(
        aula_id=r.aula_id,
        versao=r.versao,
        tentativas=r.tentativas,
        melhor_nota=r.melhor_nota,
        concluida_em=r.concluida_em,
    )


def _certificado(c: Certificado) -> e.CertificadoSaida:
    return e.CertificadoSaida(trilha=c.trilha, codigo=c.codigo, emitido_em=c.emitido_em)  # type: ignore[arg-type]


def _uid(ctx: Contexto) -> int:
    return int(ctx.usuario.id)


@rotas.get("/progresso", response_model=e.Progresso)
async def progresso(ctx: Aluno, s: Svc) -> e.Progresso:
    aulas, certs = await s.aprender.progresso(_uid(ctx))
    return e.Progresso(
        aulas=[_progresso(r) for r in aulas], certificados=[_certificado(c) for c in certs]
    )


@rotas.get("/trilhas", response_model=e.Catalogo)
async def trilhas(ctx: Aluno, s: Svc) -> e.Catalogo:
    cat = s.aprender.catalogo
    aulas, certs = await s.aprender.progresso(_uid(ctx))
    por_aula = {r.aula_id: r for r in aulas}
    por_trilha = {c.trilha: c for c in certs}
    saida = []
    for t in cat.trilhas:
        resumos = []
        for aula_id in t.aulas:
            cab = cat.aulas[aula_id].cabecalho
            r = por_aula.get(aula_id)
            resumos.append(
                e.AulaResumo(
                    id=aula_id,
                    titulo=cab.titulo,
                    descricao=cab.descricao,
                    minutos=cab.minutos,
                    versao=cab.versao,
                    concluida=r is not None and r.concluida_em is not None,
                    melhor_nota=r.melhor_nota if r else None,
                )
            )
        cert = por_trilha.get(t.id)
        saida.append(
            e.TrilhaSaida(
                id=t.id,
                titulo=t.titulo,
                descricao=t.descricao,
                aulas=resumos,
                concluidas=sum(a.concluida for a in resumos),
                certificado=_certificado(cert) if cert else None,
            )
        )
    return e.Catalogo(trilhas=saida, nota_minima=NOTA_MINIMA)


def _aula(s: Servicos, aula_id: str) -> Aula:
    aula = s.aprender.catalogo.aulas.get(aula_id)
    if aula is None:
        raise ErroConta(404, "aula_inexistente", "Aula não encontrada.")
    return aula


@rotas.get(
    "/aulas/{aula_id}", response_model=e.AulaPublica, responses={404: {"model": RespostaErro}}
)
async def aula(aula_id: AulaId, ctx: Aluno, s: Svc) -> e.AulaPublica:
    a = _aula(s, aula_id)
    cab = a.cabecalho
    cat = s.aprender.catalogo
    anterior, proxima = cat.vizinhas(aula_id)
    registros, _ = await s.aprender.progresso(_uid(ctx))
    r = next((x for x in registros if x.aula_id == aula_id), None)
    return e.AulaPublica(
        id=cab.id,
        trilha=cab.trilha,
        ordem=cab.ordem,
        titulo=cab.titulo,
        descricao=cab.descricao,
        versao=cab.versao,
        atualizado_em=cab.atualizado_em,
        minutos=cab.minutos,
        objetivos=cab.objetivos,
        termos=cab.termos,
        resumo=cab.resumo,
        fontes=[e.FonteSaida(**f.model_dump()) for f in cab.fontes],
        corpo=a.corpo,
        figuras={f: cat.figuras[f].model_dump(mode="json") for f in a.figuras},
        quiz=[
            e.PerguntaPublica(pergunta=p.pergunta, alternativas=p.alternativas) for p in cab.quiz
        ],
        anterior=anterior,
        proxima=proxima,
        progresso=_progresso(r) if r else None,
    )


@rotas.post(
    "/aulas/{aula_id}/quiz",
    response_model=e.ResultadoQuiz,
    responses={404: {"model": RespostaErro}},
)
async def quiz(
    aula_id: AulaId, corpo: e.RespostaQuiz, ctx: AlunoMutacao, s: Svc
) -> e.ResultadoQuiz:
    _aula(s, aula_id)
    try:
        r = await s.aprender.responder(_uid(ctx), aula_id, corpo.respostas)
    except AulaInexistente:
        raise ErroConta(404, "aula_inexistente", "Aula não encontrada.") from None
    except ValueError:
        raise ErroConta(
            422, "respostas_invalidas", "Responda todas as perguntas com uma alternativa válida."
        ) from None
    c = r.correcao
    return e.ResultadoQuiz(
        acertos=c.acertos,
        total=c.total,
        nota=c.nota,
        aprovada=c.aprovada,
        correcao=[
            e.CorrecaoPergunta(
                escolhida=escolhida, correta=correta, acertou=escolhida == correta, explicacao=x
            )
            for escolhida, correta, x in zip(
                corpo.respostas, c.gabarito, c.explicacoes, strict=True
            )
        ],
        progresso=_progresso(r.registro),
        certificado_novo=_certificado(r.certificado_novo) if r.certificado_novo else None,
    )
