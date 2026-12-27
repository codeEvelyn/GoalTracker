"""Testes do radar, com respostas simuladas do YouTube."""

from datetime import UTC, date, datetime

import httpx2
import pytest

from app import youtube

AGORA = datetime(2027, 1, 31, 12, 0, tzinfo=UTC)


def video(id: str, estatisticas: dict) -> dict:
    return {
        "id": id,
        "snippet": {
            "title": f"Vídeo {id}",
            "channelTitle": "Canal",
            "publishedAt": "2027-01-20T10:00:00Z",
            "thumbnails": {"medium": {"url": "https://i.ytimg.com/x.jpg"}},
        },
        "statistics": estatisticas,
    }


def test_busca_mantem_a_ordem_e_aceita_visualizacoes_escondidas():
    pedidos = []

    def responder(pedido):
        pedidos.append(pedido.url)
        if pedido.url.path.endswith("/search"):
            return httpx2.Response(200, json={"items": [{"id": {"videoId": "b"}}, {"id": {"videoId": "a"}}]})
        return httpx2.Response(200, json={"items": [video("a", {}), video("b", {"viewCount": "900"})]})

    cliente = httpx2.Client(transport=httpx2.MockTransport(responder))
    videos = youtube.buscar_mais_vistos("python", 30, AGORA, cliente)

    assert [(v.id, v.visualizacoes) for v in videos] == [("b", 900), ("a", None)]
    assert videos[0].publicado == date(2027, 1, 20)
    assert pedidos[0].params["order"] == "viewCount"
    assert pedidos[0].params["publishedAfter"] == "2027-01-01T12:00:00Z"


def test_busca_sem_resultados():
    cliente = httpx2.Client(
        transport=httpx2.MockTransport(lambda pedido: httpx2.Response(200, json={"items": []}))
    )

    assert youtube.buscar_mais_vistos("xyz", 30, AGORA, cliente) == []


@pytest.mark.parametrize(
    ("status", "mensagem"), [(400, "YOUTUBE_API_KEY"), (403, "limite"), (500, "erro \\(500\\)")]
)
def test_erros_viram_mensagens_claras(status, mensagem):
    cliente = httpx2.Client(
        transport=httpx2.MockTransport(lambda pedido: httpx2.Response(status, json={}))
    )
    with pytest.raises(youtube.ErroDoYoutube, match=mensagem):
        youtube.buscar_mais_vistos("python", 30, AGORA, cliente)
