"""Busca fotos no Pixabay, um banco de fotos gratuitas, pela API oficial.

As regras do Pixabay moldaram este arquivo: https://pixabay.com/api/docs/
    - cada busca fica guardada por 24 horas, em vez de repetir o mesmo pedido;
    - a foto escolhida é baixada, em vez de usar o endereço deles para sempre;
    - a página sempre diz de onde vieram os resultados.
"""

import time
from dataclasses import dataclass

import httpx2

from app.config import CHAVE_DO_PIXABAY
from app.modelos import Meta

ENDERECO = "https://pixabay.com/api/"
FOTOS_POR_PAGINA = 30
UM_DIA = 24 * 60 * 60

# Buscas que costumam render boas fotos para cada categoria de meta.
BUSCA_DA_CATEGORIA = {
    "redes": "criador de conteúdo",
    "dinheiro": "viagem",
    "leitura": "livros",
    "estudo": "estudar",
    "saude": "corrida",
    "carreira": "escritório moderno",
}
OUTRAS_BUSCAS = ["praia", "casa aconchegante", "montanha", "formatura", "café da manhã", "família", "natureza"]


@dataclass(frozen=True)
class FotoDaWeb:
    id: int
    descricao: str
    autor: str
    link: str  # página da foto no Pixabay
    miniatura: str
    grande: str  # a versão que é baixada
    largura: int
    altura: int

    @property
    def proporcao(self) -> float:
        return round(self.largura / self.altura, 3)


class ErroDaBusca(Exception):
    """Algo impediu a busca. O texto do erro é mostrado na tela."""


_buscas_guardadas: dict[tuple[str, int], tuple[float, list[FotoDaWeb]]] = {}


def _abrir_cliente() -> httpx2.Client:
    return httpx2.Client(timeout=15, follow_redirects=True)


def _pedir(cliente: httpx2.Client, endereco: str, parametros: dict | None = None) -> httpx2.Response:
    try:
        resposta = cliente.get(endereco, params=parametros)
    except httpx2.HTTPError as erro:
        raise ErroDaBusca("Não consegui falar com o Pixabay. Confira a internet.") from erro

    if resposta.status_code == 429:
        raise ErroDaBusca("Muitas buscas seguidas. Espere um minuto e tente de novo.")
    if resposta.status_code == 400 and "key" in resposta.text.lower():
        raise ErroDaBusca("O Pixabay não aceitou a chave. Confira a PIXABAY_API_KEY no .env.")
    if resposta.is_error:
        raise ErroDaBusca(f"O Pixabay devolveu um erro ({resposta.status_code}). Tente mais tarde.")
    return resposta


def _ler_fotos(resposta: httpx2.Response) -> list[FotoDaWeb]:
    return [
        FotoDaWeb(
            id=item["id"],
            descricao=item["tags"],
            autor=item["user"],
            link=item["pageURL"],
            miniatura=item["webformatURL"].replace("_640.", "_340."),
            grande=item["largeImageURL"],
            largura=item["webformatWidth"],
            altura=item["webformatHeight"],
        )
        for item in resposta.json()["hits"]
    ]


def buscar(termo: str, pagina: int = 1, cliente: httpx2.Client | None = None) -> list[FotoDaWeb]:
    """Fotos sobre o termo, em português, das mais populares para as menos."""
    pedido = (termo.casefold(), pagina)
    momento, fotos = _buscas_guardadas.get(pedido, (0, []))
    if time.time() - momento < UM_DIA:
        return fotos

    parametros = {
        "key": CHAVE_DO_PIXABAY,
        "q": termo,
        "lang": "pt",
        "image_type": "photo",
        "safesearch": "true",
        "per_page": FOTOS_POR_PAGINA,
        "page": pagina,
    }
    with cliente or _abrir_cliente() as cliente:
        fotos = _ler_fotos(_pedir(cliente, ENDERECO, parametros))
    _buscas_guardadas[pedido] = (time.time(), fotos)
    return fotos


def baixar(id: int, cliente: httpx2.Client | None = None) -> tuple[FotoDaWeb, bytes]:
    """A foto escolhida e o conteúdo dela.

    Recebe só o número da foto, e quem diz o endereço é o Pixabay. Assim, ninguém
    consegue usar o app para baixar um endereço qualquer.
    """
    with cliente or _abrir_cliente() as cliente:
        achadas = _ler_fotos(_pedir(cliente, ENDERECO, {"key": CHAVE_DO_PIXABAY, "id": id}))
        if not achadas:
            raise ErroDaBusca("Essa foto não está mais no Pixabay. Escolha outra.")
        return achadas[0], _pedir(cliente, achadas[0].grande).content


def sugerir_buscas(metas: list[Meta], quantidade: int = 8) -> list[str]:
    """Primeiro, o que combina com as metas da pessoa; depois, temas comuns."""
    das_metas = [BUSCA_DA_CATEGORIA[m.categoria] for m in metas if m.categoria in BUSCA_DA_CATEGORIA]
    return list(dict.fromkeys(das_metas + OUTRAS_BUSCAS))[:quantidade]  # sem repetir
