"""Testes das frases que a ajudante escreve sobre os números de uma meta."""

from dataclasses import replace
from datetime import date

import pytest

from app import servicos
from app.analise import analisar
from app.modelos import Acao, Registro
from tests.conftest import HOJE


def registro(dia: date, valor: float) -> Registro:
    return Registro(id=0, data=dia, valor=valor, origem="manual")


def analise(meta, registros, acoes=(), hoje=HOJE) -> str:
    resumo = servicos.resumir_meta(meta, registros, hoje)
    return "\n".join(analisar(resumo, registros, list(acoes), hoje))


@pytest.mark.parametrize(
    ("valor", "trecho"),
    [
        (10, "2 livros atrás do plano. Para chegar no prazo, o ritmo agora é 1 a cada 13 dias"),
        (12, "Você está no ritmo do plano"),
        (15, "3 livros à frente do plano"),
        (24, "Você já chegou ao alvo de 24 livros"),
    ],
)
def test_distancia_do_plano(livros, valor, trecho):
    assert trecho in analise(livros, [registro(HOJE, valor)])


@pytest.mark.parametrize(
    ("hoje", "trecho"),
    [
        (date(2026, 12, 1), "A meta começa em 1 jan 2027"),
        (date(2028, 1, 5), "O prazo acabou, e o que ficou para trás foi 24 livros"),
    ],
)
def test_antes_do_inicio_e_depois_do_prazo(livros, hoje, trecho):
    texto = analise(livros, [], hoje=hoje)

    assert trecho in texto
    assert "marco" not in texto


@pytest.mark.parametrize(
    ("valor", "marco"),
    [(2, "um quarto: 6 livros"), (6, "metade: 12 livros"), (20, "o alvo: 24 livros")],
)
def test_proximo_marco(livros, valor, marco):
    assert f"Seu próximo marco é {marco}" in analise(livros, [registro(HOJE, valor)])


def test_melhor_mes_so_com_tres_meses_de_historico(livros):
    registros = [registro(date(2027, 1, 20), 1), registro(date(2027, 2, 20), 5)]

    assert "melhor mês" not in analise(livros, registros, hoje=date(2027, 2, 25))
    assert "Seu melhor mês foi fevereiro, com 4 livros" in analise(
        livros, registros, hoje=date(2027, 3, 1)
    )


def test_avisa_quando_faz_tempo_que_nao_registra(livros):
    assert "há 32 dias" in analise(livros, [registro(date(2027, 5, 31), 10)])
    assert "último registro" not in analise(livros, [registro(date(2027, 6, 25), 10)])
    assert "ainda não registrou" in analise(livros, [])


@pytest.mark.parametrize(
    ("acoes", "trecho"),
    [
        ([], "não tem nenhum passo pendente"),
        ([Acao(1, "Ler", None, True)], "não tem nenhum passo pendente"),
        ([Acao(1, "Ler", date(2027, 7, 1), False)], "1 ação vencida"),
        ([Acao(1, "Ler", HOJE, False)], "O próximo passo do seu plano é “Ler”"),
    ],
)
def test_plano(livros, acoes, trecho):
    assert trecho in analise(livros, [registro(HOJE, 10)], acoes)


def test_marco_nunca_e_quebrado(livros):
    meta = replace(livros, alvo=5)

    assert "metade: 3 livros" in analise(meta, [registro(HOJE, 2)])


def test_meta_pequena_fala_em_porcentagem(livros):
    texto = analise(replace(livros, alvo=2), [registro(HOJE, 0)])

    assert "Você fez 0%, e o plano previa 50%" in texto
    assert "marco" not in texto


def test_sem_melhor_mes_quando_so_caiu(livros):
    meta = replace(livros, valor_inicial=10, unidade="seguidores")
    registros = [registro(date(2027, mes, 10), 10 - mes) for mes in (1, 2, 3)]

    assert "melhor mês" not in analise(meta, registros)


def test_meta_encerrada_nao_cobra_registro(livros):
    texto = analise(livros, [registro(date(2027, 5, 1), 4)], hoje=date(2028, 3, 1))

    assert "último registro" not in texto
