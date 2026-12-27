"""Busca os vídeos mais vistos de um assunto, pela API oficial do YouTube.

As regras do YouTube moldaram este arquivo: https://developers.google.com/youtube/terms/developer-policies
    - nada é gravado no banco, porque números públicos não podem ser guardados
      por mais de 30 dias;
    - não criamos métricas próprias em cima dos dados, só mostramos o que veio.
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta

import httpx2

from app.config import CHAVE_DO_YOUTUBE

ENDERECO = "https://www.googleapis.com/youtube/v3"


@dataclass(frozen=True)
class Video:
    id: str
    titulo: str
    canal: str
    publicado: date
    visualizacoes: int | None  # quem publica pode esconder esse número
    miniatura: str

    @property
    def link(self) -> str:
        return f"https://www.youtube.com/watch?v={self.id}"


class ErroDoYoutube(Exception):
    """Algo impediu a busca. O texto do erro é mostrado na tela."""


def _ler(cliente: httpx2.Client, recurso: str, parametros: dict) -> list[dict]:
    try:
        resposta = cliente.get(f"{ENDERECO}/{recurso}", params=parametros)
    except httpx2.HTTPError as erro:
        raise ErroDoYoutube("Não consegui falar com o YouTube. Confira a internet.") from erro

    if resposta.status_code in (400, 401):
        raise ErroDoYoutube("O YouTube não aceitou o pedido. Confira a YOUTUBE_API_KEY no .env.")
    if resposta.status_code in (403, 429):
        raise ErroDoYoutube(
            "O YouTube recusou a busca: ou o limite de buscas do dia acabou, ou a chave "
            "não tem a YouTube Data API ativada."
        )
    if resposta.is_error:
        raise ErroDoYoutube(f"O YouTube devolveu um erro ({resposta.status_code}). Tente mais tarde.")
    return resposta.json().get("items", [])


def buscar_mais_vistos(
    assunto: str, dias: int, agora: datetime, cliente: httpx2.Client | None = None
) -> list[Video]:
    """Vídeos em português mais vistos entre os publicados nos últimos dias."""
    # A chave vai no cabeçalho, e não no endereço, para não aparecer em logs.
    cliente = cliente or httpx2.Client(timeout=15, headers={"X-Goog-Api-Key": CHAVE_DO_YOUTUBE})

    with cliente:
        achados = _ler(
            cliente,
            "search",
            {
                "part": "snippet",
                "q": assunto,
                "type": "video",
                "order": "viewCount",
                "publishedAfter": (agora - timedelta(days=dias)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "regionCode": "BR",
                "relevanceLanguage": "pt",
                "safeSearch": "moderate",
                "maxResults": 12,
            },
        )
        ids = [item["id"]["videoId"] for item in achados]
        if not ids:
            return []
        # A busca não traz as visualizações; é preciso pedir os detalhes.
        detalhes = _ler(cliente, "videos", {"part": "snippet,statistics", "id": ",".join(ids)})

    videos = {
        item["id"]: Video(
            id=item["id"],
            titulo=item["snippet"]["title"],
            canal=item["snippet"]["channelTitle"],
            publicado=date.fromisoformat(item["snippet"]["publishedAt"][:10]),
            visualizacoes=int(item["statistics"]["viewCount"])
            if "viewCount" in item.get("statistics", {})
            else None,
            miniatura=item["snippet"]["thumbnails"]["medium"]["url"],
        )
        for item in detalhes
    }
    return [videos[id] for id in ids if id in videos]  # mantém a ordem da busca
