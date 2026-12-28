"""Criar, ver, editar e excluir metas, com registros e plano de ação."""

from datetime import date
from typing import Annotated, Literal
from urllib.parse import urlencode

from fastapi import APIRouter, Form, Query, Request
from fastapi.responses import HTMLResponse, PlainTextResponse

from app import calculos, formatos, graficos, repositorio, servicos
from app.formularios import DefinicaoDaMeta
from app.modelos import Meta
from app.web import Conexao, Hoje, Id, MetaDaPagina, Visualizacao, mostrar, voltar_para

rotas = APIRouter(prefix="/metas")


# ---------- Definir uma meta ----------
# Estas rotas vêm antes de /metas/{slug}: o FastAPI usa a primeira que combinar.


@rotas.get("/nova", response_class=HTMLResponse)
def nova_meta(
    request: Request,
    conexao: Conexao,
    hoje: Hoje,
    modelo: str = "",
    nome: Annotated[str, Query(max_length=80)] = "",
):
    """Sem modelo nem nome, mostra a caixa de escrever. Com um deles, o formulário já preenchido."""
    modelos = servicos.ler_modelos()
    if not modelo and not nome.strip():
        return mostrar(request, conexao, "nova_meta.html", pagina="nova", modelos=modelos)

    escolhido = next((m for m in modelos if m["nome"] == modelo), {})
    inicio = servicos.escolher_inicio(hoje)
    valores = {
        "valor_inicial": 0,
        "data_inicio": inicio,
        "prazo": date(inicio.year, 12, 31),
        # Só com o nome, começa como algo a fazer uma vez, que a pessoa muda se quiser.
        **({"nome": nome.strip(), "unidade": "vezes", "alvo": 1} if nome.strip() else {}),
        **escolhido,
        "passos": "\n".join(escolhido.get("passos", [])),
    }
    return mostrar(request, conexao, "form_meta.html", pagina="nova", meta=None, valores=valores)


@rotas.get("/previa", response_class=PlainTextResponse)
def previa(
    alvo: float, data_inicio: date, prazo: date, hoje: Hoje, valor_inicial: float = 0, unidade: str = ""
):
    """Frase que aparece enquanto a pessoa preenche o formulário."""
    try:
        servicos.validar_definicao(alvo, valor_inicial, data_inicio, prazo, link="")
    except ValueError as erro:
        return str(erro)
    ritmo = calculos.calcular_ritmo_necessario(valor_inicial, alvo, data_inicio, prazo, hoje)
    if ritmo is None:
        return "Esse prazo já passou."
    return f"Para chegar lá: {formatos.descrever_ritmo(ritmo, alvo - valor_inicial, unidade)}."


@rotas.post("")
def criar_meta(
    request: Request, conexao: Conexao, dados: Annotated[DefinicaoDaMeta, Form()]
):
    valores = dados.model_dump()
    try:
        servicos.validar_definicao(
            dados.alvo, dados.valor_inicial, dados.data_inicio, dados.prazo, dados.link
        )
    except ValueError as erro:
        return mostrar(
            request, conexao, "form_meta.html", erro=str(erro), pagina="nova", meta=None, valores=valores
        )

    usados = {meta.slug for meta in repositorio.listar_metas(conexao)}
    meta = repositorio.criar_meta(
        conexao, {**valores, "slug": servicos.criar_slug(dados.nome, usados)}
    )
    for passo in dados.passos.splitlines():
        if passo.strip():
            repositorio.criar_acao(conexao, meta.id, passo.strip()[:200])
    return voltar_para(f"/metas/{meta.slug}")


@rotas.get("/{slug}/editar", response_class=HTMLResponse)
def editar_meta(request: Request, conexao: Conexao, meta: MetaDaPagina):
    return mostrar(
        request, conexao, "form_meta.html", pagina="meta", meta=meta, valores=vars(meta)
    )


@rotas.post("/{slug}/editar")
def salvar_edicao(
    request: Request,
    conexao: Conexao,
    meta: MetaDaPagina,
    dados: Annotated[DefinicaoDaMeta, Form()],
):
    try:
        servicos.validar_definicao(
            dados.alvo, dados.valor_inicial, dados.data_inicio, dados.prazo, dados.link
        )
    except ValueError as erro:
        return mostrar(
            request,
            conexao,
            "form_meta.html",
            erro=str(erro),
            pagina="meta",
            meta=meta,
            valores=dados.model_dump(),
        )
    repositorio.atualizar_meta(conexao, meta, dados.model_dump())
    return voltar_para(f"/metas/{meta.slug}")


@rotas.post("/{slug}/excluir")
def excluir_meta(conexao: Conexao, meta: MetaDaPagina):
    repositorio.excluir_meta(conexao, meta.id)
    return voltar_para("/")


# ---------- Página da meta ----------


def mostrar_meta(
    request, conexao, meta: Meta, hoje: date, rodada: int = 0, erro: str | None = None, digitado=None
):
    """Se um registro der erro, "digitado" devolve ao formulário o que estava nele."""
    registros = repositorio.listar_registros(conexao, meta.id)
    acoes = repositorio.listar_acoes(conexao, meta.id)
    return mostrar(
        request,
        conexao,
        "meta.html",
        erro=erro,
        pagina="meta",
        resumo=servicos.resumir_meta(meta, registros, hoje),
        registros=registros,
        evolucao=graficos.montar_evolucao(meta, registros, hoje),
        avanco=graficos.montar_avanco_por_mes(meta, registros, hoje),
        acoes=acoes,
        ideias=servicos.escolher_ideias(meta.categoria, {acao.titulo for acao in acoes}, rodada),
        rodada=rodada,
        digitado=digitado or {},
        hoje=hoje,
    )


@rotas.get("/{slug}/registros")
@rotas.get("/{slug}/acoes")
def voltar_de_um_erro(slug: str):
    """Depois de um erro, o endereço é o do formulário. Abri-lo de novo leva à meta."""
    return voltar_para(f"/metas/{slug}")


@rotas.get("/{slug}", response_class=HTMLResponse)
def pagina_da_meta(
    request: Request, conexao: Conexao, meta: MetaDaPagina, hoje: Hoje, rodada: int = 0
):
    return mostrar_meta(request, conexao, meta, hoje, rodada)


@rotas.post("/{slug}/registros")
def registrar_valor(
    request: Request,
    conexao: Conexao,
    meta: MetaDaPagina,
    hoje: Hoje,
    valor: Annotated[float, Form(ge=0, allow_inf_nan=False)],
    dia: Annotated[date, Form()],
    modo: Annotated[Literal["somar", "total"], Form()],
):
    registros = repositorio.listar_registros(conexao, meta.id)
    try:
        total = servicos.calcular_novo_total(meta, registros, valor, dia, modo == "somar", hoje)
    except ValueError as erro:
        digitado = {"valor": valor, "dia": dia, "modo": modo}
        return mostrar_meta(request, conexao, meta, hoje, erro=str(erro), digitado=digitado)

    repositorio.salvar_registro(conexao, meta.id, dia, total)
    return voltar_para(f"/metas/{meta.slug}")


@rotas.post("/{slug}/registros/{registro_id}/excluir")
def excluir_registro(conexao: Conexao, meta: MetaDaPagina, registro_id: Id):
    repositorio.excluir_registro(conexao, meta.id, registro_id)
    return voltar_para(f"/metas/{meta.slug}")


# ---------- Plano de ação ----------


@rotas.post("/{slug}/acoes")
def criar_acao(
    request: Request,
    conexao: Conexao,
    meta: MetaDaPagina,
    hoje: Hoje,
    titulo: Annotated[str, Form(max_length=200)],
    prazo: Annotated[date | None, Form()] = None,
    pergunta: Annotated[str, Form(max_length=2000)] = "",
    rodada: Annotated[int, Form()] = 0,
):
    """Se a ação veio da ajudante, volta para as respostas da mesma pergunta."""
    titulo = titulo.strip()
    if not titulo:
        return mostrar_meta(request, conexao, meta, hoje, erro="Escreva o que precisa ser feito.")

    repositorio.criar_acao(conexao, meta.id, titulo, prazo, reabrir=True)
    if pergunta:
        return voltar_para("/ajudante?" + urlencode({"pergunta": pergunta, "meta": meta.slug}))
    return voltar_para(f"/metas/{meta.slug}" + (f"?rodada={rodada}" if rodada else ""))


@rotas.post("/{slug}/acoes/{acao_id}/alternar")
def alternar_acao(
    conexao: Conexao,
    meta: MetaDaPagina,
    acao_id: Id,
    ver: Annotated[Visualizacao | None, Form()] = None,
):
    """Com "ver", o clique veio da visão geral, e é para lá que ele volta."""
    repositorio.alternar_acao(conexao, meta.id, acao_id)
    return voltar_para(f"/?ver={ver}" if ver else f"/metas/{meta.slug}")


@rotas.post("/{slug}/acoes/{acao_id}/excluir")
def excluir_acao(conexao: Conexao, meta: MetaDaPagina, acao_id: Id):
    repositorio.excluir_acao(conexao, meta.id, acao_id)
    return voltar_para(f"/metas/{meta.slug}")
