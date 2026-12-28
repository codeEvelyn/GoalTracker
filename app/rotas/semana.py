"""Check da semana e lista de hábitos."""

from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse

from app import formatos, repositorio, servicos
from app.web import Conexao, Hoje, Id, Visualizacao, mostrar, voltar_para

rotas = APIRouter(prefix="/semana")


@rotas.get("", response_class=HTMLResponse)
def semana(
    request: Request,
    conexao: Conexao,
    hoje: Hoje,
    # Longe dos limites do calendário, a semana anterior e a próxima sempre existem.
    dia: Annotated[date | None, Query(ge=date(2000, 1, 1), le=date(2100, 1, 1))] = None,
):
    """Mostra a semana que contém o dia pedido ou, sem ele, a semana atual."""
    dias = servicos.dias_da_semana(dia or hoje)
    checks = repositorio.listar_checks(conexao, dias[0], dias[-1])
    return mostrar(
        request,
        conexao,
        "semana.html",
        pagina="semana",
        dias=dias,
        nomes_dos_dias=formatos.DIAS_DA_SEMANA,
        linhas=servicos.montar_semana(repositorio.listar_habitos(conexao), checks, dias),
        hoje=hoje,
        semana_anterior=dias[0] - timedelta(days=7),
        proxima_semana=dias[0] + timedelta(days=7),
    )


@rotas.post("/checks")
def alternar_check(
    conexao: Conexao,
    hoje: Hoje,
    habito_id: Annotated[int, Form()],
    dia: Annotated[date, Form()],
    ver: Annotated[Visualizacao | None, Form()] = None,
):
    """Com "ver", o clique veio da visão geral, e é para lá que ele volta."""
    if dia > hoje:
        raise HTTPException(400, "Ainda não dá para marcar um dia futuro.")
    if habito_id not in {habito.id for habito in repositorio.listar_habitos(conexao)}:
        raise HTTPException(404, "Hábito não encontrado.")

    repositorio.alternar_check(conexao, habito_id, dia)
    return voltar_para(f"/?ver={ver}" if ver else f"/semana?dia={dia}")


@rotas.post("/habitos")
def salvar_habito(
    conexao: Conexao,
    nome: Annotated[str, Form(max_length=60)],
    vezes_por_semana: Annotated[int, Form(ge=1, le=7)],
):
    if nome.strip():
        repositorio.salvar_habito(conexao, nome.strip(), vezes_por_semana)
    return voltar_para("/semana")


@rotas.post("/habitos/{habito_id}/excluir")
def excluir_habito(conexao: Conexao, habito_id: Id):
    repositorio.excluir_habito(conexao, habito_id)
    return voltar_para("/semana")
