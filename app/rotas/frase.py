"""Criar metas e hábitos escrevendo uma frase, sem formulário."""

from sqlite3 import Connection
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Form, Query, Request

from app import criacao, repositorio, servicos
from app.interpretar import NaoEntendido, interpretar
from app.web import Conexao, Hoje, mostrar, voltar_para

rotas = APIRouter(prefix="/frase")

TAMANHO_DA_FRASE = 1000


@rotas.get("/previa")
def previa_da_frase(
    conexao: Conexao, hoje: Hoje, texto: Annotated[str, Query(max_length=TAMANHO_DA_FRASE)] = ""
) -> list[dict]:
    """O que o app entendeu até agora. app.js mostra enquanto a pessoa digita."""
    nomes = {meta.nome.casefold() for meta in repositorio.listar_metas(conexao)}
    itens = interpretar(texto, servicos.escolher_inicio(hoje))
    return [criacao.descrever_item(item, hoje, nomes) for item in itens]


def pedir_de_novo(request: Request, conexao: Connection, texto: str, duvidas: list[NaoEntendido]):
    """A página de criar, com o texto na caixa e jeitos de completar o que faltou."""
    incompletos = [duvida for duvida in duvidas if duvida.nome]
    erro = None  # quem escreveu só o assunto não errou
    if not incompletos:
        erro = f"Não entendi. {duvidas[0].dica}" if duvidas else "Escreva o que você quer fazer."
    return mostrar(
        request,
        conexao,
        "nova_meta.html",
        erro=erro,
        pagina="nova",
        modelos=servicos.ler_modelos(),
        texto=texto,
        incompletos=incompletos,
    )


@rotas.get("")
def completar_a_frase(
    request: Request,
    conexao: Conexao,
    hoje: Hoje,
    texto: Annotated[str, Query(max_length=TAMANHO_DA_FRASE)] = "",
):
    """Mostra como completar um texto, sem criar nada. Sem texto, é só alguém reabrindo a página."""
    itens = interpretar(texto, servicos.escolher_inicio(hoje))
    duvidas = [item for item in itens if isinstance(item, NaoEntendido)]
    return pedir_de_novo(request, conexao, texto, duvidas) if duvidas else voltar_para("/metas/nova")


@rotas.post("")
def criar_da_frase(
    request: Request,
    conexao: Conexao,
    hoje: Hoje,
    texto: Annotated[str, Form(max_length=TAMANHO_DA_FRASE)] = "",
):
    """Cria tudo de uma vez e volta para a visão geral, que mostra o que foi criado."""
    itens = interpretar(texto, servicos.escolher_inicio(hoje))
    duvidas = [item for item in itens if isinstance(item, NaoEntendido)]
    if len(duvidas) == len(itens):  # nada para criar
        return pedir_de_novo(request, conexao, texto, duvidas)

    criado = criacao.criar(conexao, itens)
    faltou = [duvida.texto[:100] for duvida in duvidas]
    return voltar_para("/?" + urlencode({"criado": criado, "faltou": faltou}, doseq=True) + "#criado")


@rotas.post("/desfazer")
def desfazer_da_frase(
    conexao: Conexao,
    criado: Annotated[list[str], Form()],
    so: Annotated[str, Form()] = "",
):
    """Sem "so", desfaz tudo; com ele, desfaz um item e continua mostrando os outros."""
    mantidos = criacao.desfazer(conexao, [so] if so else criado)
    restantes = [etiqueta for etiqueta in criado if so and etiqueta != so]
    parametros = {"criado": restantes, "mantido": mantidos, "desfeito": [] if mantidos else [1]}
    return voltar_para("/?" + urlencode(parametros, doseq=True) + "#criado")
