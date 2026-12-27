"""Testes dos textos mostrados na tela."""

from datetime import date

import pytest

from app import formatos


def test_data():
    assert formatos.formatar_data(date(2027, 7, 2)) == "2 jul 2027"


@pytest.mark.parametrize(
    ("numero", "unidade", "texto"),
    [
        (10, "livros", "10"),
        (3100, "seguidores", "3.100"),
        (73.5, "horas", "73,5"),
        (1234567.89, "", "1.234.567,89"),
        (3600, "R$", "R$ 3.600"),
        (3600.5, "R$", "R$ 3.600,50"),
        (-50, "R$", "-R$ 50"),
    ],
)
def test_numero(numero, unidade, texto):
    assert formatos.formatar_numero(numero, unidade) == texto


@pytest.mark.parametrize(
    ("numero", "unidade", "texto"),
    [
        (14, "livros", "14 livros"),
        (1, "livros", "1 livro"),
        (1, "seguidores", "1 seguidor"),
        (1, "km", "1 km"),
        (2400, "R$", "R$ 2.400"),
    ],
)
def test_quantidade(numero, unidade, texto):
    assert formatos.formatar_quantidade(numero, unidade) == texto


@pytest.mark.parametrize(
    ("fracao", "texto"), [(0.5, "50%"), (0.29, "29%"), (0.999, "99%"), (1, "100%"), (1.25, "125%")]
)
def test_porcentagem(fracao, texto):
    assert formatos.formatar_porcentagem(fracao) == texto


@pytest.mark.parametrize(
    ("por_semana", "falta", "unidade", "texto"),
    [
        (14 / 26, 14, "livros", "1 a cada 13 dias"),
        (2, 50, "livros", "2 por semana"),
        (73.08, 1900, "seguidores", "74 por semana"),  # arredonda para cima
        (92.31, 2400, "R$", "R$ 93 por semana"),
        (0.5, 13, "R$", "R$ 1 por semana"),
        (0.0115, 0.3, "km", "só 0,3 km"),  # e não "1 a cada 606 dias"
        (0.04, 1, "livros", "só 1 livro"),
        (0, 0, "livros", "Alvo alcançado"),
        (None, 3, "livros", "Prazo encerrado"),
    ],
)
def test_ritmo(por_semana, falta, unidade, texto):
    assert formatos.descrever_ritmo(por_semana, falta, unidade) == texto


@pytest.mark.parametrize(
    ("plural", "singular"),
    [
        ("livros", "livro"),
        ("inscritos", "inscrito"),
        ("seguidores", "seguidor"),
        ("refeições", "refeição"),
        ("vezes", "vez"),
        ("lápis", "lápis"),
        ("km", "km"),
    ],
)
def test_singular(plural, singular):
    assert formatos.passar_para_singular(plural) == singular


@pytest.mark.parametrize(
    ("numero", "texto"), [(24.0, "24"), (0.5, "0.5"), (0, "0"), ("", "")]
)
def test_numero_para_campo(numero, texto):
    assert formatos.formatar_para_campo(numero) == texto


def test_nunca_mostra_menos_zero():
    assert formatos.formatar_numero(-0.001) == "0"
