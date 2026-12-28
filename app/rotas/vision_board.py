"""Vision board: fotos do que a pessoa quer para 2027, ligadas às metas."""

import re
from datetime import date
from itertools import zip_longest
from sqlite3 import Connection
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse

from app import fotos, fotos_da_web, repositorio, servicos
from app.config import CHAVE_DO_PIXABAY
from app.formularios import Texto
from app.modelos import Foto
from app.web import Conexao, Hoje, PastaDeFotos, mostrar, voltar_para

rotas = APIRouter(prefix="/vision-board")

Termo = Texto(80)
Pagina = Annotated[int, Query(ge=1, le=16)]  # o Pixabay mostra até 500 fotos por busca


def obter_foto(foto_id: int, conexao: Conexao) -> Foto:
    for foto in repositorio.listar_fotos(conexao):
        if foto.id == foto_id:
            return foto
    raise HTTPException(404, "Foto não encontrada.")


FotoDaPagina = Annotated[Foto, Depends(obter_foto)]


def montar_pagina(
    request: Request,
    conexao: Connection,
    hoje: date,
    busca: str = "",
    pagina: int = 1,
    recusadas: list[str] = [],
    erro: str | None = None,
) -> HTMLResponse:
    achadas = None
    if busca and CHAVE_DO_PIXABAY:
        try:
            achadas = fotos_da_web.buscar(busca, pagina)
        except fotos_da_web.ErroDaBusca as falha:
            erro = str(falha)

    metas = repositorio.listar_metas(conexao)
    do_mural = repositorio.listar_fotos(conexao)
    return mostrar(
        request,
        conexao,
        "vision_board.html",
        erro=erro,
        pagina="vision_board",
        fotos=do_mural,
        resumos={
            meta.id: servicos.resumir_meta(meta, repositorio.listar_registros(conexao, meta.id), hoje)
            for meta in metas
        },
        busca=busca,
        achadas=achadas,
        ja_no_mural={foto.link for foto in do_mural if foto.link},
        pagina_da_busca=pagina,
        tem_mais=bool(achadas) and len(achadas) == fotos_da_web.FOTOS_POR_PAGINA and pagina < 16,
        sugestoes=fotos_da_web.sugerir_buscas(metas),
        busca_ligada=bool(CHAVE_DO_PIXABAY),
        recusadas=recusadas,
        formatos=",".join(fotos.TIPOS.values()),
        megas=fotos.TAMANHO_MAXIMO // 1024**2,
    )


@rotas.get("", response_class=HTMLResponse)
def vision_board(
    request: Request,
    conexao: Conexao,
    hoje: Hoje,
    busca: Annotated[Termo, Query()] = "",
    pagina: Pagina = 1,
    recusada: Annotated[list[str], Query()] = [],
):
    """Em "recusada" vêm os nomes dos arquivos que não deu para adicionar."""
    return montar_pagina(request, conexao, hoje, busca, pagina, recusada)


# ---------- Adicionar ----------


def ler_medidas(texto: str) -> tuple[int, int] | None:
    """Lê "1600x1000". Quem mede a foto é o navegador, antes de enviar."""
    achado = re.fullmatch(r"([1-9]\d{0,4})x([1-9]\d{0,4})", texto)
    return (int(achado[1]), int(achado[2])) if achado else None


@rotas.post("")
def adicionar_fotos(
    conexao: Conexao,
    pasta: PastaDeFotos,
    arquivos: Annotated[list[UploadFile], File()] = [],
    medidas: Annotated[str, Form()] = "",
):
    """Guarda as fotos que der e avisa das outras, em vez de recusar todas por causa de uma."""
    recusadas = []
    for arquivo, medida in zip_longest(arquivos, medidas.split(",")[: len(arquivos)], fillvalue=""):
        # Um byte a mais que o limite já basta para saber que a foto é grande demais.
        nome = fotos.guardar(pasta, arquivo.file.read(fotos.TAMANHO_MAXIMO + 1))
        if nome:
            repositorio.criar_foto(conexao, nome, ler_medidas(medida))
        elif arquivo.filename:
            recusadas.append(arquivo.filename[:80])
    parametros = urlencode({"recusada": recusadas[:10]}, doseq=True)
    return voltar_para("/vision-board" + (f"?{parametros}" if parametros else ""))


@rotas.post("/web", response_class=HTMLResponse)
def adicionar_da_web(
    request: Request,
    conexao: Conexao,
    hoje: Hoje,
    pasta: PastaDeFotos,
    foto: Annotated[int, Form(ge=1)],
    busca: Annotated[Termo, Form()] = "",
    pagina: Annotated[int, Form(ge=1, le=16)] = 1,
):
    """Baixa a foto escolhida e volta para os mesmos resultados, para escolher outra."""
    try:
        achada, conteudo = fotos_da_web.baixar(foto)
    except fotos_da_web.ErroDaBusca as falha:
        return montar_pagina(request, conexao, hoje, busca, pagina, erro=str(falha))

    # Dois cliques seguidos na mesma foto não a repetem.
    if achada.link not in {f.link for f in repositorio.listar_fotos(conexao)}:
        nome = fotos.guardar(pasta, conteudo)
        if nome is None:
            erro = "Não consegui guardar essa foto. Escolha outra."
            return montar_pagina(request, conexao, hoje, busca, pagina, erro=erro)
        medidas = (achada.largura, achada.altura)
        repositorio.criar_foto(conexao, nome, medidas, credito=achada.autor, link=achada.link)
    return voltar_para("/vision-board?" + urlencode({"busca": busca, "pagina": pagina}))


# ---------- Ver, editar e excluir ----------


@rotas.get("/arquivos/{nome}", response_class=FileResponse)
def abrir_foto(conexao: Conexao, pasta: PastaDeFotos, nome: str):
    """Só abre arquivos que estão no banco, e não qualquer um que alguém escreva no endereço."""
    conhecidos = {foto.arquivo for foto in repositorio.listar_fotos(conexao)}
    if nome not in conhecidos or not (pasta / nome).is_file():
        raise HTTPException(404, "Foto não encontrada.")
    return FileResponse(
        pasta / nome,
        media_type=fotos.TIPOS[nome.rpartition(".")[2]],
        # O nome nunca se repete, então o navegador pode guardar a foto para sempre.
        headers={"Cache-Control": "private, max-age=31536000, immutable"},
    )


@rotas.post("/{foto_id}")
def editar_foto(
    conexao: Conexao,
    foto: FotoDaPagina,
    legenda: Annotated[Texto(120), Form()] = "",
    meta_id: Annotated[int | None, Form()] = None,
):
    if meta_id is not None and meta_id not in {m.id for m in repositorio.listar_metas(conexao)}:
        raise HTTPException(404, "Meta não encontrada.")
    repositorio.atualizar_foto(conexao, foto.id, legenda, meta_id)
    return voltar_para("/vision-board")


@rotas.post("/{foto_id}/excluir")
def excluir_foto(conexao: Conexao, pasta: PastaDeFotos, foto: FotoDaPagina):
    repositorio.excluir_foto(conexao, foto.id)
    fotos.apagar(pasta, foto.arquivo)
    return voltar_para("/vision-board")
