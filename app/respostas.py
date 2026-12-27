"""Respostas prontas da ajudante: escolhe as mais próximas da pergunta.

Tudo acontece no computador da pessoa: não há IA, chave, custo nem internet.
As respostas ficam em dados/respostas, um arquivo por assunto. Para a ajudante
saber mais, basta escrever outra lá, com as formas de perguntar em "outras".
"""

import json
from functools import cache

from app.busca import Buscador, separar_radicais
from app.calculos import Situacao
from app.config import PASTA_DADOS
from app.servicos import ResumoMeta, escolher_foco

# A primeira resposta é dada como certa se a nota for boa ou se, mesmo não sendo
# tão boa, ela ganhar da segunda com folga. Senão, a tela oferece as opções.
NOTA_BOA = 0.4
NOTA_COM_FOLGA = 0.2
FOLGA = 1.4

# Respostas com menos da metade da nota da primeira não aparecem.
CORTE = 0.5


@cache
def ler_respostas() -> dict[str, dict]:
    respostas = {}
    for arquivo in sorted((PASTA_DADOS / "respostas").glob("*.json")):
        for resposta in json.loads(arquivo.read_text(encoding="utf-8")):
            # O nome do arquivo é a categoria: respostas/leitura.json, por exemplo.
            respostas[resposta["id"]] = {**resposta, "categoria": arquivo.stem}
    return respostas


@cache
def _criar_buscador() -> Buscador:
    return Buscador(
        {
            id: {
                "titulo": resposta["titulo"],
                "variacoes": " ".join(resposta["outras"]),
                "corpo": " ".join([resposta["texto"], *(p["titulo"] for p in resposta["passos"])]),
            }
            for id, resposta in ler_respostas().items()
        }
    )


def responder(pergunta: str) -> tuple[list[dict], bool]:
    """As respostas mais próximas e se dá para confiar na primeira."""
    resultados = _criar_buscador().buscar(pergunta)
    if not resultados:
        return [], False

    melhor = resultados[0].nota
    segunda = resultados[1].nota if len(resultados) > 1 else 0
    certeza = melhor >= NOTA_BOA or (melhor >= NOTA_COM_FOLGA and melhor >= segunda * FOLGA)

    proximas = [resultado for resultado in resultados if resultado.nota >= melhor * CORTE]
    return [ler_respostas()[resultado.id] for resultado in proximas], certeza


def completar(texto: str) -> list[dict]:
    """Assuntos que combinam com o que a pessoa está digitando."""
    return [ler_respostas()[resultado.id] for resultado in _criar_buscador().completar(texto)]


def escolher_meta(
    pergunta: str,
    categoria: str,
    resumos: list[ResumoMeta],
    escolhida: str = "",
    origem: str = "",
) -> ResumoMeta | None:
    """Descobre de qual meta a pessoa está falando.

    "escolhida" é a meta que ela marcou no seletor, e "origem", a da página de
    onde veio a pergunta. Vale a primeira opção que der certo:
        1. a meta escolhida: aqui não há o que adivinhar
        2. a meta de origem, se foi citada ou é do assunto da resposta
        3. a meta citada na pergunta
        4. a mais atrasada do assunto da resposta
        5. a meta de origem ou, sem ela, a que mais precisa de atenção
    """
    por_slug = {resumo.meta.slug: resumo for resumo in resumos}
    if escolhida in por_slug:
        return por_slug[escolhida]

    radicais = set(separar_radicais(pergunta))

    def foi_citada(resumo: ResumoMeta) -> bool:
        nome = set(separar_radicais(resumo.meta.nome))
        return len(nome & radicais) * 2 >= len(nome) > 0

    def mais_atrasada(opcoes: list[ResumoMeta]) -> ResumoMeta | None:
        abertas = [r for r in opcoes if r.situacao != Situacao.CONCLUIDA]
        return min(abertas or opcoes, key=lambda resumo: resumo.folga, default=None)

    de_origem = por_slug.get(origem)
    if de_origem and (foi_citada(de_origem) or de_origem.meta.categoria == categoria):
        return de_origem

    return (
        mais_atrasada([r for r in resumos if foi_citada(r)])
        or mais_atrasada([r for r in resumos if r.meta.categoria == categoria])
        or de_origem
        or escolher_foco(resumos)
        or mais_atrasada(resumos)
    )
