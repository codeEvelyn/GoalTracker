"""Radar do nicho: os vídeos mais vistos sobre o assunto de uma meta."""

from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from app import youtube
from app.config import CHAVE_DO_YOUTUBE
from app.web import Conexao, MetaDaPagina, mostrar

rotas = APIRouter(prefix="/metas")


@rotas.get("/{slug}/radar", response_class=HTMLResponse)
def radar(
    request: Request,
    conexao: Conexao,
    meta: MetaDaPagina,
    nicho: str = "",
    dias: Literal["30", "90", "365"] = "90",
):
    """Só busca quando a pessoa envia um nicho: o YouTube limita as buscas por dia."""
    videos, erro = None, None
    nicho = nicho.strip()[:80]
    if nicho and CHAVE_DO_YOUTUBE:
        try:
            # Aqui vale a data de verdade, mesmo no modo exemplo.
            videos = youtube.buscar_mais_vistos(nicho, int(dias), datetime.now(UTC))
        except youtube.ErroDoYoutube as falha:
            erro = str(falha)

    return mostrar(
        request,
        conexao,
        "radar.html",
        erro=erro,
        pagina="meta",
        meta=meta,
        nicho=nicho or meta.nicho,
        dias=dias,
        videos=videos,
        ligado=bool(CHAVE_DO_YOUTUBE),
    )
