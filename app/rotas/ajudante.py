"""Página da ajudante.

Ela tem duas versões, escolhidas por PAINEL_AJUDANTE no .env: a de respostas
prontas, que é a padrão, e a conversa com uma IA.
"""

from typing import Annotated, Literal
from urllib.parse import urlencode

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import HTMLResponse

from app import ajudante, analise, config, repositorio, respostas, servicos
from app.modelos import CATEGORIAS
from app.web import Conexao, Hoje, mostrar, voltar_para

rotas = APIRouter(prefix="/ajudante")


# ---------- Respostas prontas ----------


def mostrar_respostas(request, conexao, hoje, pergunta: str, meta: str, origem: str):
    encontradas, certeza = respostas.responder(pergunta)
    resumos = [
        servicos.resumir_meta(meta, repositorio.listar_registros(conexao, meta.id), hoje)
        for meta in repositorio.listar_metas(conexao)
    ]
    # Sem certeza, a tela só oferece os assuntos parecidos: nada de despejar uma
    # resposta inteira que talvez não seja o que a pessoa quer.
    principal = encontradas[0] if certeza else None
    dados = {"principal": principal, "outras": encontradas[1:] if certeza else encontradas}

    if principal:
        escolhida = respostas.escolher_meta(
            pergunta, principal["categoria"], resumos, escolhida=meta, origem=origem
        )
        if escolhida:
            acoes = repositorio.listar_acoes(conexao, escolhida.meta.id)
            registros = repositorio.listar_registros(conexao, escolhida.meta.id)
            dados |= {
                "escolhida": escolhida,
                "no_plano": {acao.titulo for acao in acoes},
                "observacoes": analise.analisar(escolhida, registros, acoes, hoje),
            }

    return mostrar(
        request,
        conexao,
        "respostas.html",
        pagina="ajudante",
        pergunta=pergunta,
        origem=meta or origem,
        resumos=resumos,
        **dados,
    )


@rotas.get("/sugestoes")
def sugestoes(texto: str = "") -> list[dict]:
    """Assuntos para a lista que aparece enquanto a pessoa digita, em JSON."""
    return [
        {
            "titulo": resposta["titulo"],
            "assunto": CATEGORIAS[resposta["categoria"]].nome
            if resposta["categoria"] in CATEGORIAS
            else "Qualquer meta",
        }
        for resposta in respostas.completar(texto[:200])
    ]


@rotas.post("/plano")
def por_tudo_no_plano(
    conexao: Conexao,
    resposta: Annotated[str, Form()],
    meta: Annotated[str, Form()],
    pergunta: Annotated[str, Form(max_length=2000)],
):
    """Põe todos os passos de uma resposta no plano da meta."""
    destino = repositorio.buscar_meta(conexao, meta)
    if destino is None or resposta not in respostas.ler_respostas():
        raise HTTPException(404, "Meta ou resposta não encontrada.")

    for passo in respostas.ler_respostas()[resposta]["passos"]:
        repositorio.criar_acao(conexao, destino.id, passo["titulo"])
    return voltar_para("/ajudante?" + urlencode({"pergunta": pergunta, "meta": meta}))


# ---------- Conversa com a IA ----------


def mostrar_conversa(request, conexao, pergunta: str = "", erro: str | None = None):
    sugestoes = {}
    for sugestao in repositorio.listar_sugestoes(conexao):
        sugestoes.setdefault(sugestao.mensagem_id, []).append(sugestao)
    return mostrar(
        request,
        conexao,
        "ajudante.html",
        erro=erro,
        pagina="ajudante",
        mensagens=repositorio.listar_mensagens(conexao),
        sugestoes=sugestoes,
        pergunta=pergunta,
    )


@rotas.get("", response_class=HTMLResponse)
def pagina_da_ajudante(
    request: Request,
    conexao: Conexao,
    hoje: Hoje,
    pergunta: str = "",
    meta: str = "",
    origem: str = "",
):
    """Nas respostas prontas, já responde. Com a IA, só preenche a caixa.

    "meta" é a escolhida no seletor, e "origem", a da página em que a pessoa estava.
    """
    pergunta = pergunta.strip()[:2000]
    if config.AJUDANTE_COM_IA:
        return mostrar_conversa(request, conexao, pergunta)
    return mostrar_respostas(request, conexao, hoje, pergunta, meta, origem)


@rotas.post("")
def enviar_pergunta(
    request: Request, conexao: Conexao, hoje: Hoje, pergunta: Annotated[str, Form(max_length=2000)]
):
    if not config.AJUDANTE_COM_IA:  # sem a IA ligada, nada pode sair do computador
        raise HTTPException(404, "A conversa com a IA está desligada.")

    pergunta = pergunta.strip()
    if not pergunta:
        return mostrar_conversa(request, conexao, erro="Escreva uma pergunta.")

    metas = []
    for meta in repositorio.listar_metas(conexao):
        registros = repositorio.listar_registros(conexao, meta.id)
        resumo = servicos.resumir_meta(meta, registros, hoje)
        metas.append((resumo, registros, repositorio.listar_acoes(conexao, meta.id)))

    dias = servicos.dias_da_semana(hoje)
    semana = servicos.montar_semana(
        repositorio.listar_habitos(conexao),
        repositorio.listar_checks(conexao, dias[0], dias[-1]),
        dias,
    )
    try:
        resposta = ajudante.perguntar(
            pergunta,
            ajudante.montar_contexto(metas, semana, hoje),
            repositorio.listar_mensagens(conexao),
        )
    except ajudante.ErroDaAjudante as erro:
        # Nada foi gravado: a pergunta volta para a caixa, pronta para reenviar.
        return mostrar_conversa(request, conexao, pergunta, str(erro))

    sugestoes = ajudante.conferir_sugestoes(resposta, [resumo for resumo, _, _ in metas], hoje)
    repositorio.salvar_conversa(conexao, pergunta, resposta.texto, sugestoes)
    return voltar_para("/ajudante#fim")


@rotas.post("/sugestoes/{sugestao_id}")
def responder_sugestao(
    conexao: Conexao, sugestao_id: int, decisao: Annotated[Literal["aceita", "dispensada"], Form()]
):
    """É aqui, e só com o clique da pessoa, que uma sugestão entra no plano."""
    sugestao = next((s for s in repositorio.listar_sugestoes(conexao) if s.id == sugestao_id), None)
    if sugestao is None:
        raise HTTPException(404, "Sugestão não encontrada.")

    if decisao == "aceita":
        repositorio.criar_acao(conexao, sugestao.meta.id, sugestao.titulo, sugestao.prazo)
    repositorio.responder_sugestao(conexao, sugestao_id, decisao)
    return voltar_para(f"/ajudante#mensagem-{sugestao.mensagem_id}")


@rotas.post("/apagar")
def apagar_conversa(conexao: Conexao):
    repositorio.apagar_conversa(conexao)
    return voltar_para("/ajudante")
