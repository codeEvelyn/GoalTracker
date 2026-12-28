"""Testes dos cálculos de progresso e ritmo."""

from datetime import date

import pytest

from app.calculos import (
    Situacao,
    calcular_esperado,
    calcular_progresso,
    calcular_projecao,
    calcular_ritmo_necessario,
    calcular_situacao,
)

INICIO = date(2027, 1, 1)
PRAZO = date(2027, 12, 31)
MEIO_DO_ANO = date(2027, 7, 2)  # 182 dos 364 dias: exatamente 50% do prazo


# ---------- Progresso ----------


@pytest.mark.parametrize(
    ("inicial", "atual", "alvo", "esperado"),
    [
        (0, 0, 24, 0),  # ainda no começo
        (0, 12, 24, 0.5),  # metade do caminho
        (0, 24, 24, 1),  # chegou no alvo
        (0, 30, 24, 1.25),  # passou do alvo
        (1000, 3000, 5000, 0.5),  # desconta o valor inicial
        (1000, 800, 5000, -0.05),  # caiu abaixo do inicial
    ],
)
def test_progresso(inicial, atual, alvo, esperado):
    assert calcular_progresso(inicial, atual, alvo) == pytest.approx(esperado)


@pytest.mark.parametrize("alvo", [100, 50])
def test_progresso_recusa_alvo_que_nao_e_maior_que_o_inicial(alvo):
    with pytest.raises(ValueError, match="alvo"):
        calcular_progresso(inicial=100, atual=100, alvo=alvo)


# ---------- Esperado ----------


@pytest.mark.parametrize(
    ("hoje", "esperado"),
    [
        (date(2026, 12, 27), 0),  # antes do início não fica negativo
        (INICIO, 0),
        (MEIO_DO_ANO, 0.5),
        (PRAZO, 1),
        (date(2028, 2, 1), 1),  # depois do prazo não passa de 1
    ],
)
def test_esperado(hoje, esperado):
    assert calcular_esperado(INICIO, PRAZO, hoje) == pytest.approx(esperado)


@pytest.mark.parametrize("prazo", [INICIO, date(2026, 12, 31)])
def test_esperado_recusa_prazo_que_nao_e_depois_do_inicio(prazo):
    with pytest.raises(ValueError, match="prazo"):
        calcular_esperado(INICIO, prazo, hoje=INICIO)


# ---------- Situação ----------


@pytest.mark.parametrize(
    ("progresso", "situacao"),
    [
        (0.44, Situacao.ATRASADA),
        (0.45, Situacao.NO_RITMO),  # limite de baixo da tolerância
        (0.50, Situacao.NO_RITMO),
        (0.55, Situacao.NO_RITMO),  # limite de cima da tolerância
        (0.56, Situacao.ADIANTADA),
        (1.00, Situacao.CONCLUIDA),
        (1.25, Situacao.CONCLUIDA),
    ],
)
def test_situacao_no_meio_do_ano(progresso, situacao):
    assert calcular_situacao(progresso, INICIO, PRAZO, MEIO_DO_ANO) == situacao


@pytest.mark.parametrize(
    ("progresso", "hoje", "situacao"),
    [
        (0.00, date(2026, 12, 31), Situacao.NAO_COMECOU),  # véspera do início
        (0.00, INICIO, Situacao.NO_RITMO),  # no primeiro dia ninguém está atrasada
        (0.97, PRAZO, Situacao.NO_RITMO),  # no último dia ainda dá tempo
        (0.97, date(2028, 1, 1), Situacao.ATRASADA),  # prazo vencido: sem tolerância
        (1.00, date(2026, 12, 31), Situacao.CONCLUIDA),  # concluída vence as datas
        (1.00, date(2028, 1, 1), Situacao.CONCLUIDA),
    ],
)
def test_situacao_nos_extremos_do_prazo(progresso, hoje, situacao):
    assert calcular_situacao(progresso, INICIO, PRAZO, hoje) == situacao


def test_exemplo_dos_livros():
    """Do valor lido até a situação: 10 de 24 livros em 2 de julho."""
    progresso = calcular_progresso(inicial=0, atual=10, alvo=24)

    assert calcular_situacao(progresso, INICIO, PRAZO, MEIO_DO_ANO) == Situacao.ATRASADA


# ---------- Ritmo necessário ----------


@pytest.mark.parametrize(
    ("atual", "hoje", "por_semana"),
    [
        (10, MEIO_DO_ANO, 14 / 26),  # 14 livros em 26 semanas
        (0, date(2026, 12, 1), 24 / 52),  # antes do início, conta desde o início
        (22, date(2027, 12, 28), 2),  # última semana: tudo o que falta
        (22, PRAZO, 2),  # último dia
        (24, MEIO_DO_ANO, 0),  # já chegou
        (30, date(2028, 1, 1), 0),  # já tinha chegado antes do prazo
        (22, date(2028, 1, 1), None),  # o prazo acabou
    ],
)
def test_ritmo_necessario(atual, hoje, por_semana):
    resultado = calcular_ritmo_necessario(atual, 24, INICIO, PRAZO, hoje)

    assert resultado == (None if por_semana is None else pytest.approx(por_semana))


# ---------- Projeção ----------


@pytest.mark.parametrize(
    ("atual", "hoje", "chegada"),
    [
        (12, MEIO_DO_ANO, PRAZO),  # metade em metade do prazo: chega no último dia
        (24, MEIO_DO_ANO, MEIO_DO_ANO),  # já chegou
        (0, MEIO_DO_ANO, None),  # não andou, então não há ritmo para projetar
        (3, INICIO, None),  # no primeiro dia ainda não dá para saber
        (0.01, MEIO_DO_ANO, None),  # levaria séculos
    ],
)
def test_projecao(atual, hoje, chegada):
    assert calcular_projecao(0, atual, 24, INICIO, hoje) == chegada


def test_projecao_de_um_avanco_minusculo_nao_quebra():
    assert calcular_projecao(0, 1e-320, 24, date(2027, 1, 1), date(2027, 7, 2)) is None
