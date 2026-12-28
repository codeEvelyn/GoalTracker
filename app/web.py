"""O que todas as páginas usam: templates, dependências e atalhos."""

import sqlite3
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, HTTPException, Request
from fastapi import Path as DoEndereco
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app import config, formatos, repositorio
from app.banco import obter_conexao
from app.config import MODO_EXEMPLO, obter_hoje, obter_pasta_de_fotos
from app.modelos import CATEGORIAS, Meta

PASTA_APP = Path(__file__).parent

templates = Jinja2Templates(directory=PASTA_APP / "templates")
templates.env.filters.update(
    data=formatos.formatar_data,
    numero=formatos.formatar_numero,
    quantidade=formatos.formatar_quantidade,
    porcentagem=formatos.formatar_porcentagem,
    para_campo=formatos.formatar_para_campo,
    singular=formatos.passar_para_singular,
)
templates.env.globals.update(CATEGORIAS=CATEGORIAS, MODO_EXEMPLO=MODO_EXEMPLO)


# Jeitos de ver as metas na visão geral.
Visualizacao = Literal["tabela", "galeria", "quadro"]


# ---------- Dependências ----------
# O FastAPI chama estas funções e entrega o resultado para a rota. Nos testes,
# elas são trocadas por um banco em memória e uma data fixa.

Conexao = Annotated[sqlite3.Connection, Depends(obter_conexao)]
Hoje = Annotated[date, Depends(obter_hoje)]
PastaDeFotos = Annotated[Path, Depends(obter_pasta_de_fotos)]


# Número que vem no endereço. O SQLite não guarda inteiros maiores do que este.
Id = Annotated[int, DoEndereco(le=2**63 - 1)]


def obter_meta(slug: str, conexao: Conexao) -> Meta:
    meta = repositorio.buscar_meta(conexao, slug)
    if meta is None:
        raise HTTPException(404, "Meta não encontrada.")
    return meta


MetaDaPagina = Annotated[Meta, Depends(obter_meta)]


# ---------- Atalhos ----------


def mostrar(
    request: Request, conexao: sqlite3.Connection, template: str, erro: str | None = None, **dados
) -> HTMLResponse:
    """Monta a página, sempre com o que o menu lateral precisa."""
    dados["metas_do_menu"] = repositorio.listar_metas(conexao)
    dados["erro"] = erro
    dados["com_ia"] = config.AJUDANTE_COM_IA
    return templates.TemplateResponse(request, template, dados, status_code=400 if erro else 200)


def voltar_para(endereco: str) -> RedirectResponse:
    """Todo formulário termina assim. Recarregar a tela não o envia de novo."""
    return RedirectResponse(endereco, status_code=303)
