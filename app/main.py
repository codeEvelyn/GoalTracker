"""Ponto de entrada do app: cria o FastAPI e junta as rotas.

Cada arquivo de app/rotas cuida de um assunto. Uma rota só recebe o pedido,
chama quem sabe fazer o trabalho (repositorio para o banco, servicos para as
contas) e devolve uma página.
"""

from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app import exemplo
from app.banco import atualizar_tabelas, conectar
from app.config import MODO_EXEMPLO
from app.rotas import ajudante, frase, inicio, metas, radar, semana, vision_board
from app.web import PASTA_APP, templates


@asynccontextmanager
async def ao_iniciar(app: FastAPI):
    """Roda uma vez, quando o servidor liga: prepara o banco."""
    conexao = conectar()
    atualizar_tabelas(conexao)
    if MODO_EXEMPLO:
        exemplo.preencher_se_vazio(conexao)
    conexao.close()
    yield


app = FastAPI(title="Painel 2027", lifespan=ao_iniciar)
# Sem isto, um site mal-intencionado poderia apontar o endereço dele para este computador
# e ler as metas pelo navegador. Antes de publicar online, entra aqui o endereço do site.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
app.mount("/static", StaticFiles(directory=PASTA_APP / "static"), name="static")

app.include_router(inicio.rotas)
app.include_router(frase.rotas)
app.include_router(metas.rotas)
app.include_router(radar.rotas)
app.include_router(semana.rotas)
app.include_router(vision_board.rotas)
app.include_router(ajudante.rotas)


@app.middleware("http")
async def recusar_formularios_de_outros_sites(request: Request, continuar):
    """Impede que outro site aberto no navegador envie formulários para o app.

    O navegador informa em "Origin" qual página enviou o formulário. Sem esta
    checagem, um site qualquer poderia apagar metas ou gastar a chave da IA.
    """
    origem = request.headers.get("origin")
    if request.method == "POST" and veio_de_outro_site(origem, request.headers.get("host")):
        return PlainTextResponse("Formulário enviado por outro site.", status_code=403)
    return await continuar(request)


@app.middleware("http")
async def conferir_arquivos_estaticos(request: Request, continuar):
    """Faz o navegador perguntar se o CSS e o JavaScript mudaram.

    Sem isso, ele pode juntar uma página nova com um arquivo antigo guardado.
    """
    resposta = await continuar(request)
    if request.url.path.startswith("/static/"):
        resposta.headers["Cache-Control"] = "no-cache"
    return resposta


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    """Alguns navegadores procuram o ícone aqui, sem olhar a página."""
    return RedirectResponse("/static/favicon.svg")


@app.exception_handler(HTTPException)
def mostrar_erro(request: Request, erro: HTTPException):
    """Página no lugar do JSON que o FastAPI mostraria."""
    mensagem = erro.detail if erro.status_code in (400, 404) and erro.detail != "Not Found" else ""
    return templates.TemplateResponse(
        request, "erro.html", {"mensagem": mensagem}, status_code=erro.status_code
    )


@app.exception_handler(RequestValidationError)
def mostrar_erro_de_validacao(request: Request, erro: RequestValidationError):
    """Só acontece com um endereço editado à mão: os formulários já conferem antes."""
    return templates.TemplateResponse(
        request, "erro.html", {"mensagem": "Algum valor não foi entendido."}, status_code=422
    )


@app.exception_handler(Exception)
def mostrar_erro_inesperado(request: Request, erro: Exception):
    """Um bug nosso. Os detalhes continuam aparecendo no terminal."""
    mensagem = "Algo deu errado por aqui. Suas metas continuam guardadas: volte e tente de novo."
    return templates.TemplateResponse(request, "erro.html", {"mensagem": mensagem}, status_code=500)


def veio_de_outro_site(origem: str | None, host: str | None) -> bool:
    return origem is not None and urlsplit(origem).netloc != host
