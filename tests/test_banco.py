"""Testes da criação e da atualização das tabelas."""

from app import exemplo, repositorio
from app.banco import VERSAO_1, VERSOES, atualizar_tabelas, conectar


def test_banco_antigo_ganha_as_novidades_sem_perder_dados():
    conexao = conectar(":memory:")
    conexao.executescript(VERSAO_1)  # como era antes de existir user_version
    conexao.execute(
        "INSERT INTO metas VALUES (1, 'livros', 'Livros', 'livro', 'livros', 0, 24, '2027-01-01', '2027-12-31')"
    )
    conexao.execute("INSERT INTO registros (meta_id, data, valor) VALUES (1, '2027-02-01', 3)")
    conexao.commit()

    atualizar_tabelas(conexao)

    [meta] = repositorio.listar_metas(conexao)
    assert (meta.nome, meta.categoria, meta.icone, meta.motivo) == ("Livros", "leitura", "livro", "")
    assert repositorio.listar_registros(conexao, meta.id)[0].valor == 3


def test_atualizar_de_novo_nao_muda_nada(conexao):
    atualizar_tabelas(conexao)

    assert conexao.execute("PRAGMA user_version").fetchone()[0] == len(VERSOES)
    assert len(repositorio.listar_metas(conexao)) == 1


def test_dados_de_exemplo_entram_uma_vez_so():
    conexao = conectar(":memory:")
    atualizar_tabelas(conexao)

    exemplo.preencher_se_vazio(conexao)
    metas = repositorio.listar_metas(conexao)
    exemplo.preencher_se_vazio(conexao)

    assert len(metas) == 8
    assert repositorio.listar_metas(conexao) == metas
