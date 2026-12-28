"""Peças usadas por vários testes. O pytest carrega este arquivo sozinho."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from app import config, repositorio
from app.banco import atualizar_tabelas, conectar, obter_conexao
from app.config import obter_hoje, obter_pasta_de_fotos
from app.main import app

HOJE = date(2027, 7, 2)

LIVROS = {
    "slug": "livros",
    "nome": "Livros lidos",
    "categoria": "leitura",
    "unidade": "livros",
    "valor_inicial": 0,
    "alvo": 24,
    "data_inicio": date(2027, 1, 1),
    "prazo": date(2027, 12, 31),
    "motivo": "Trocar tela por histórias.",
    "nicho": "",
    "link": "",
}


@pytest.fixture
def conexao():
    """Banco novo, só na memória, com uma meta e um hábito."""
    conexao = conectar(":memory:")
    atualizar_tabelas(conexao)
    repositorio.criar_meta(conexao, LIVROS)
    repositorio.salvar_habito(conexao, "Pilates", 2)
    yield conexao
    conexao.close()


@pytest.fixture
def livros(conexao):
    return repositorio.buscar_meta(conexao, "livros")


@pytest.fixture
def pasta_de_fotos(tmp_path):
    """Pasta temporária, que ainda não existe, como na primeira vez que o app é usado."""
    return tmp_path / "fotos"


@pytest.fixture
def cliente(conexao, pasta_de_fotos, monkeypatch):
    """Navegador de mentira, usando o banco em memória e uma data fixa."""
    monkeypatch.setattr(config, "AJUDANTE_COM_IA", False)  # não depende do .env de quem testa
    app.dependency_overrides[obter_conexao] = lambda: conexao
    app.dependency_overrides[obter_hoje] = lambda: HOJE
    app.dependency_overrides[obter_pasta_de_fotos] = lambda: pasta_de_fotos
    yield TestClient(app, base_url="http://127.0.0.1")
    app.dependency_overrides.clear()
