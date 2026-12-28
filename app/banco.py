"""Conexão com o SQLite e criação das tabelas."""

import sqlite3
from collections.abc import Iterator
from pathlib import Path

from app.config import CAMINHO_BANCO

# As regras ficam também no banco (CHECK, UNIQUE, REFERENCES): se algum código
# tentar gravar algo inválido, o próprio SQLite recusa.
VERSAO_1 = """
CREATE TABLE IF NOT EXISTS metas (
    id            INTEGER PRIMARY KEY,
    slug          TEXT NOT NULL UNIQUE,
    nome          TEXT NOT NULL,
    icone         TEXT NOT NULL,
    unidade       TEXT NOT NULL,
    valor_inicial REAL NOT NULL,
    alvo          REAL NOT NULL,
    data_inicio   TEXT NOT NULL,
    prazo         TEXT NOT NULL,
    CHECK (alvo > valor_inicial),
    CHECK (prazo > data_inicio)
);

CREATE TABLE IF NOT EXISTS registros (
    id      INTEGER PRIMARY KEY,
    meta_id INTEGER NOT NULL REFERENCES metas (id) ON DELETE CASCADE,
    data    TEXT NOT NULL,
    valor   REAL NOT NULL,
    origem  TEXT NOT NULL DEFAULT 'manual',
    UNIQUE (meta_id, data)
);

CREATE TABLE IF NOT EXISTS acoes (
    id      INTEGER PRIMARY KEY,
    meta_id INTEGER NOT NULL REFERENCES metas (id) ON DELETE CASCADE,
    titulo  TEXT NOT NULL,
    prazo   TEXT,
    feita   INTEGER NOT NULL DEFAULT 0 CHECK (feita IN (0, 1)),
    UNIQUE (meta_id, titulo)
);

CREATE TABLE IF NOT EXISTS habitos (
    id               INTEGER PRIMARY KEY,
    slug             TEXT NOT NULL UNIQUE,
    nome             TEXT NOT NULL,
    vezes_por_semana INTEGER NOT NULL CHECK (vezes_por_semana BETWEEN 1 AND 7)
);

CREATE TABLE IF NOT EXISTS checks (
    id        INTEGER PRIMARY KEY,
    habito_id INTEGER NOT NULL REFERENCES habitos (id) ON DELETE CASCADE,
    data      TEXT NOT NULL,
    UNIQUE (habito_id, data)
);
"""

# Metas criadas pela tela, com categoria, motivo e nicho, e a conversa com a
# ajudante. Em habitos, o slug passa a guardar o próprio nome do hábito.
VERSAO_2 = """
ALTER TABLE metas ADD COLUMN categoria TEXT NOT NULL DEFAULT 'outra';
ALTER TABLE metas ADD COLUMN motivo TEXT NOT NULL DEFAULT '';
ALTER TABLE metas ADD COLUMN nicho TEXT NOT NULL DEFAULT '';
ALTER TABLE metas ADD COLUMN link TEXT NOT NULL DEFAULT '';
UPDATE metas SET categoria = CASE icone
    WHEN 'pessoas' THEN 'redes'
    WHEN 'moeda' THEN 'dinheiro'
    WHEN 'livro' THEN 'leitura'
    WHEN 'relogio' THEN 'estudo'
    ELSE 'outra'
END;
ALTER TABLE metas DROP COLUMN icone;
UPDATE habitos SET slug = nome;

CREATE TABLE mensagens (
    id    INTEGER PRIMARY KEY,
    autor TEXT NOT NULL CHECK (autor IN ('pessoa', 'ajudante')),
    texto TEXT NOT NULL
);

CREATE TABLE sugestoes (
    id          INTEGER PRIMARY KEY,
    mensagem_id INTEGER NOT NULL REFERENCES mensagens (id) ON DELETE CASCADE,
    meta_id     INTEGER NOT NULL REFERENCES metas (id) ON DELETE CASCADE,
    titulo      TEXT NOT NULL,
    porque      TEXT NOT NULL,
    prazo       TEXT,
    situacao    TEXT NOT NULL DEFAULT 'pendente'
                CHECK (situacao IN ('pendente', 'aceita', 'dispensada'))
);
"""

# Fotos do vision board. Se a meta for excluída, a foto fica, só que sem meta.
VERSAO_3 = """
CREATE TABLE fotos (
    id      INTEGER PRIMARY KEY,
    arquivo TEXT NOT NULL UNIQUE,
    legenda TEXT NOT NULL DEFAULT '',
    meta_id INTEGER REFERENCES metas (id) ON DELETE SET NULL
);
"""

# De onde veio a foto achada na web e o tamanho dela, para o mural não cortar nada.
VERSAO_4 = """
ALTER TABLE fotos ADD COLUMN credito TEXT NOT NULL DEFAULT '';
ALTER TABLE fotos ADD COLUMN link TEXT NOT NULL DEFAULT '';
ALTER TABLE fotos ADD COLUMN largura INTEGER;
ALTER TABLE fotos ADD COLUMN altura INTEGER;
"""

# Nunca mude uma versão que já foi usada: crie a próxima e ponha no fim da lista.
VERSOES = [VERSAO_1, VERSAO_2, VERSAO_3, VERSAO_4]


def conectar(caminho: Path | str = CAMINHO_BANCO) -> sqlite3.Connection:
    # check_same_thread=False: o FastAPI pode abrir a conexão em uma thread e
    # usá-la em outra. É seguro aqui porque cada pedido tem a sua conexão.
    conexao = sqlite3.connect(caminho, check_same_thread=False)
    conexao.row_factory = sqlite3.Row  # permite linha["nome"] em vez de linha[2]
    conexao.execute("PRAGMA foreign_keys = ON")  # o SQLite vem com isso desligado
    return conexao


def atualizar_tabelas(conexao: sqlite3.Connection) -> None:
    """Leva o banco até a versão mais nova, sem perder o que já está nele.

    O SQLite guarda um número livre dentro do arquivo, o user_version. Aqui ele
    diz quantas versões da lista já foram aplicadas.
    """
    atual = conexao.execute("PRAGMA user_version").fetchone()[0]
    for numero, comandos in enumerate(VERSOES[atual:], start=atual + 1):
        # BEGIN e COMMIT juntos: ou a versão entra inteira, ou nada muda.
        try:
            conexao.executescript(f"BEGIN; {comandos} PRAGMA user_version = {numero}; COMMIT;")
        except sqlite3.Error:
            conexao.rollback()
            raise


def obter_conexao() -> Iterator[sqlite3.Connection]:
    """Abre uma conexão para cada pedido e fecha quando ele termina."""
    conexao = conectar()
    try:
        yield conexao
    finally:
        conexao.close()
