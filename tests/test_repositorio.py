"""Testes do banco: o que é gravado volta igual, e o inválido é recusado."""

import sqlite3
from datetime import date

import pytest

from app import repositorio
from tests.conftest import LIVROS

DIA = date(2027, 7, 1)


def test_registrar_no_mesmo_dia_corrige_o_valor(conexao, livros):
    repositorio.salvar_registro(conexao, livros.id, DIA, 9)
    repositorio.salvar_registro(conexao, livros.id, DIA, 10)

    [registro] = repositorio.listar_registros(conexao, livros.id)
    assert (registro.data, registro.valor, registro.origem) == (DIA, 10, "manual")


def test_editar_a_meta_mantem_endereco_e_registros(conexao, livros):
    repositorio.salvar_registro(conexao, livros.id, DIA, 10)
    repositorio.atualizar_meta(conexao, livros, {**LIVROS, "nome": "Leituras", "alvo": 30})

    [meta] = repositorio.listar_metas(conexao)
    assert (meta.id, meta.slug, meta.nome, meta.alvo) == (livros.id, "livros", "Leituras", 30)
    assert len(repositorio.listar_registros(conexao, meta.id)) == 1


def test_excluir_a_meta_leva_registros_e_acoes(conexao, livros):
    repositorio.salvar_registro(conexao, livros.id, DIA, 10)
    repositorio.criar_acao(conexao, livros.id, "Montar a fila")

    repositorio.excluir_meta(conexao, livros.id)

    assert repositorio.listar_metas(conexao) == []
    assert repositorio.listar_registros(conexao, livros.id) == []
    assert repositorio.listar_acoes(conexao, livros.id) == []


@pytest.mark.parametrize("nome", ["Pilates", "PILATES"])
def test_salvar_habito_com_o_mesmo_nome_muda_a_frequencia(conexao, nome):
    repositorio.salvar_habito(conexao, nome, 3)

    [pilates] = repositorio.listar_habitos(conexao)
    assert pilates.vezes_por_semana == 3


def test_banco_recusa_registro_de_meta_que_nao_existe(conexao):
    with pytest.raises(sqlite3.IntegrityError):
        repositorio.salvar_registro(conexao, 999, DIA, 1)


def test_acoes_pendentes_vem_primeiro_pelo_prazo(conexao, livros):
    repositorio.criar_acao(conexao, livros.id, "sem prazo")
    repositorio.criar_acao(conexao, livros.id, "agosto", date(2027, 8, 1))
    repositorio.criar_acao(conexao, livros.id, "julho", date(2027, 7, 1))
    repositorio.criar_acao(conexao, livros.id, "feita", date(2027, 1, 1))
    feita = repositorio.listar_acoes(conexao, livros.id)[0]
    repositorio.alternar_acao(conexao, livros.id, feita.id)

    titulos = [acao.titulo for acao in repositorio.listar_acoes(conexao, livros.id)]
    assert titulos == ["julho", "agosto", "sem prazo", "feita"]


def test_check_marca_e_desmarca(conexao):
    [pilates] = repositorio.listar_habitos(conexao)

    repositorio.alternar_check(conexao, pilates.id, DIA)
    assert repositorio.listar_checks(conexao, DIA, DIA) == {(pilates.id, DIA)}

    repositorio.alternar_check(conexao, pilates.id, DIA)
    assert repositorio.listar_checks(conexao, DIA, DIA) == set()


def test_escrever_de_novo_uma_acao_feita_reabre_com_o_prazo_novo(conexao, livros):
    repositorio.criar_acao(conexao, livros.id, "Montar a fila")
    [acao] = repositorio.listar_acoes(conexao, livros.id)
    repositorio.alternar_acao(conexao, livros.id, acao.id)

    repositorio.criar_acao(conexao, livros.id, "Montar a fila")  # vinda de um guia: continua feita
    assert repositorio.listar_acoes(conexao, livros.id)[0].feita

    repositorio.criar_acao(conexao, livros.id, "Montar a fila", date(2027, 8, 1), reabrir=True)
    [acao] = repositorio.listar_acoes(conexao, livros.id)
    assert (acao.feita, acao.prazo) == (False, date(2027, 8, 1))
