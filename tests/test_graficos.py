"""Testes das posições dos gráficos."""

from datetime import date

import pytest

from app import graficos
from app.modelos import Registro

HOJE = date(2027, 7, 2)


def registro(dia: date, valor: float) -> Registro:
    return Registro(id=0, data=dia, valor=valor, origem="manual")


@pytest.mark.parametrize(
    ("minimo", "maximo", "marcas"),
    [
        (0, 24, [0, 10, 20, 30]),
        (1000, 5000, [1000, 2000, 3000, 4000, 5000]),
        (0, 1.5, [0, 0.5, 1, 1.5]),
        (-50, 1000, [-500, 0, 500, 1000]),  # quem perdeu seguidores
    ],
)
def test_marcas_sao_redondas_e_cobrem_tudo(minimo, maximo, marcas):
    assert graficos.escolher_marcas(minimo, maximo) == marcas


def test_evolucao_posiciona_os_pontos(livros):
    evolucao = graficos.montar_evolucao(livros, [registro(HOJE, 15)], HOJE)
    inicio, meio = evolucao.pontos

    assert (inicio.x, inicio.y, inicio.valor) == (0, 100, 0)  # canto de baixo, à esquerda
    assert (meio.x, meio.y) == (50, 50)  # metade do ano; 15 é metade da escala, que vai a 30
    assert meio.planejado == 12
    assert evolucao.plano == "0,100.0 100,20.0"


def test_faixas_do_mouse_cobrem_o_grafico_sem_buracos(livros):
    registros = [registro(date(2027, mes, 1), mes) for mes in (2, 3, 6)]
    pontos = graficos.montar_evolucao(livros, registros, HOJE).pontos

    assert pontos[0].faixa_inicio == 0
    for atual, proximo in zip(pontos, pontos[1:]):
        assert atual.faixa_inicio + atual.faixa_largura == pytest.approx(proximo.faixa_inicio, abs=0.01)
    assert pontos[-1].faixa_inicio + pontos[-1].faixa_largura == pytest.approx(100, abs=0.01)


def test_evolucao_sem_registros_no_periodo(livros):
    antes_do_inicio = [registro(date(2026, 12, 1), 2)]

    assert graficos.montar_evolucao(livros, [], HOJE) is None
    assert graficos.montar_evolucao(livros, antes_do_inicio, HOJE) is None


def test_avanco_por_mes(livros):
    registros = [
        registro(date(2027, 1, 10), 1),
        registro(date(2027, 1, 30), 3),
        registro(date(2027, 3, 5), 7),
    ]
    colunas = graficos.montar_avanco_por_mes(livros, registros, date(2027, 3, 31))

    assert [(c.nome, c.valor, c.altura) for c in colunas] == [("jan", 3, 75), ("fev", 0, 0), ("mar", 4, 100)]
    assert [c.destaque for c in colunas] == [False, False, True]


def test_avanco_negativo_fica_abaixo_do_zero(livros):
    registros = [registro(date(2027, 1, 10), 3), registro(date(2027, 2, 10), 2)]
    janeiro, fevereiro = graficos.montar_avanco_por_mes(livros, registros, date(2027, 2, 28))

    assert (janeiro.base, janeiro.altura) == (25, 75)
    assert (fevereiro.valor, fevereiro.base, fevereiro.altura) == (-1, 0, 25)


def test_o_que_veio_antes_do_inicio_e_o_ponto_de_partida(livros):
    """Já foi um bug: um registro de dezembro contava como avanço de janeiro."""
    registros = [registro(date(2026, 12, 20), 2), registro(date(2027, 1, 15), 3)]

    [janeiro] = graficos.montar_avanco_por_mes(livros, registros, date(2027, 1, 31))
    evolucao = graficos.montar_evolucao(livros, registros, date(2027, 1, 31))

    assert janeiro.valor == 1
    assert evolucao.pontos[0].valor == 2
