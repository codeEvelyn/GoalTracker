"""Visão geral: a primeira tela do app."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query, Request
from fastapi.responses import HTMLResponse

from app import calculos, criacao, graficos, repositorio, servicos
from app.web import Conexao, Hoje, Visualizacao, mostrar

rotas = APIRouter()

FOTOS_NA_FAIXA = 5  # as mais novas; as outras ficam na página do vision board


@rotas.get("/", response_class=HTMLResponse)
def visao_geral(
    request: Request,
    conexao: Conexao,
    hoje: Hoje,
    ver: Visualizacao = "tabela",
    criado: Annotated[list[str], Query()] = [],
    faltou: Annotated[list[str], Query()] = [],
    mantido: Annotated[list[str], Query()] = [],
    desfeito: bool = False,
):
    """De "criado" em diante, é o aviso de quem acabou de criar ou desfazer por uma frase."""
    resumos, evolucoes, passos = [], {}, []
    for meta in repositorio.listar_metas(conexao):
        registros = repositorio.listar_registros(conexao, meta.id)
        resumos.append(servicos.resumir_meta(meta, registros, hoje))
        evolucoes[meta.id] = graficos.montar_evolucao(meta, registros, hoje)
        passos += [servicos.Passo(meta, acao) for acao in repositorio.listar_acoes(conexao, meta.id)]

    proximos = servicos.juntar_proximos_passos(passos)
    dias = servicos.dias_da_semana(hoje)
    linhas = servicos.montar_semana(
        repositorio.listar_habitos(conexao),
        repositorio.listar_checks(conexao, dias[0], dias[-1]),
        dias,
    )
    return mostrar(
        request,
        conexao,
        "visao_geral.html",
        pagina="visao_geral",
        hoje=hoje,
        ver=ver,
        criados=criacao.listar_criados(conexao, criado, hoje),
        faltou=faltou,
        mantidos=mantido,
        desfeito=desfeito,
        fotos=repositorio.listar_fotos(conexao)[:FOTOS_NA_FAIXA],
        resumos=resumos,
        evolucoes=evolucoes,
        colunas=servicos.agrupar_por_situacao(resumos),
        foco=servicos.escolher_foco(resumos),
        passos=proximos,
        proximo_passo={passo.meta.id: passo.acao for passo in reversed(passos) if not passo.acao.feita},
        parte_do_ano=calculos.calcular_esperado(date(2027, 1, 1), date(2027, 12, 31), hoje),
        em_dia=sum(resumo.em_dia for resumo in resumos),
        atrasadas=sum(1 for p in passos if not p.acao.feita and p.acao.prazo and p.acao.prazo < hoje),
        linhas=linhas,
        indice_de_hoje=hoje.weekday(),
        habitos_feitos=sum(min(linha.total, linha.habito.vezes_por_semana) for linha in linhas),
        habitos_previstos=sum(linha.habito.vezes_por_semana for linha in linhas),
    )
