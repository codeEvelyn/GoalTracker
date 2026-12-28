"""Único lugar do app com SQL.

Os valores entram sempre por "?" ou ":nome", nunca colados no texto do SQL.
É isso que protege contra SQL injection.

"with conexao" grava tudo no fim do bloco, ou desfaz tudo se der erro.
"""

import sqlite3
from datetime import date

from app.modelos import Acao, Foto, Habito, Mensagem, Meta, Registro, Sugestao


def _data(texto: str | None) -> date | None:
    return date.fromisoformat(texto) if texto else None


def _texto(dia: date | None) -> str | None:
    return dia.isoformat() if dia else None


# ---------- Metas ----------

CAMPOS_DA_META = (
    "slug", "nome", "categoria", "unidade", "valor_inicial", "alvo",
    "data_inicio", "prazo", "motivo", "nicho", "link",
)  # fmt: skip


def _meta(linha: sqlite3.Row) -> Meta:
    campos = {campo: linha[campo] for campo in ("id", *CAMPOS_DA_META)}
    campos["data_inicio"] = _data(campos["data_inicio"])
    campos["prazo"] = _data(campos["prazo"])
    return Meta(**campos)


def _valores_da_meta(dados: dict) -> dict:
    valores = {campo: dados[campo] for campo in CAMPOS_DA_META}
    valores["data_inicio"] = _texto(valores["data_inicio"])
    valores["prazo"] = _texto(valores["prazo"])
    return valores


def listar_metas(conexao: sqlite3.Connection) -> list[Meta]:
    return [_meta(linha) for linha in conexao.execute("SELECT * FROM metas ORDER BY id")]


def buscar_meta(conexao: sqlite3.Connection, slug: str) -> Meta | None:
    linha = conexao.execute("SELECT * FROM metas WHERE slug = ?", (slug,)).fetchone()
    return _meta(linha) if linha else None


def criar_meta(conexao: sqlite3.Connection, dados: dict) -> Meta:
    with conexao:
        conexao.execute(
            """
            INSERT INTO metas
                (slug, nome, categoria, unidade, valor_inicial, alvo,
                 data_inicio, prazo, motivo, nicho, link)
            VALUES
                (:slug, :nome, :categoria, :unidade, :valor_inicial, :alvo,
                 :data_inicio, :prazo, :motivo, :nicho, :link)
            """,
            _valores_da_meta(dados),
        )
    return buscar_meta(conexao, dados["slug"])


def atualizar_meta(conexao: sqlite3.Connection, meta: Meta, dados: dict) -> None:
    """Muda a definição da meta. O endereço (slug) e os registros não mudam."""
    with conexao:
        conexao.execute(
            """
            UPDATE metas SET
                nome = :nome, categoria = :categoria, unidade = :unidade,
                valor_inicial = :valor_inicial, alvo = :alvo,
                data_inicio = :data_inicio, prazo = :prazo,
                motivo = :motivo, nicho = :nicho, link = :link
            WHERE slug = :slug
            """,
            _valores_da_meta({**dados, "slug": meta.slug}),
        )


def excluir_meta(conexao: sqlite3.Connection, meta_id: int) -> None:
    """Registros, ações e sugestões da meta saem junto (ON DELETE CASCADE)."""
    with conexao:
        conexao.execute("DELETE FROM metas WHERE id = ?", (meta_id,))


# ---------- Registros ----------


def listar_registros(conexao: sqlite3.Connection, meta_id: int) -> list[Registro]:
    """Do mais recente para o mais antigo."""
    linhas = conexao.execute(
        "SELECT id, data, valor, origem FROM registros WHERE meta_id = ? ORDER BY data DESC",
        (meta_id,),
    )
    return [
        Registro(id=linha["id"], data=_data(linha["data"]), valor=linha["valor"], origem=linha["origem"])
        for linha in linhas
    ]


def salvar_registro(
    conexao: sqlite3.Connection, meta_id: int, data: date, valor: float, origem: str = "manual"
) -> None:
    """Grava o total do dia. Registrar de novo no mesmo dia corrige o valor."""
    with conexao:
        conexao.execute(
            """
            INSERT INTO registros (meta_id, data, valor, origem) VALUES (?, ?, ?, ?)
            ON CONFLICT (meta_id, data) DO UPDATE SET
                valor = excluded.valor,
                origem = excluded.origem
            """,
            (meta_id, _texto(data), valor, origem),
        )


def excluir_registro(conexao: sqlite3.Connection, meta_id: int, registro_id: int) -> None:
    with conexao:
        conexao.execute(
            "DELETE FROM registros WHERE id = ? AND meta_id = ?", (registro_id, meta_id)
        )


# ---------- Plano de ação ----------


def listar_acoes(conexao: sqlite3.Connection, meta_id: int) -> list[Acao]:
    """Primeiro as pendentes, pelo prazo mais próximo; sem prazo fica depois."""
    linhas = conexao.execute(
        """
        SELECT id, titulo, prazo, feita FROM acoes WHERE meta_id = ?
        ORDER BY feita, prazo IS NULL, prazo, id
        """,
        (meta_id,),
    )
    return [
        Acao(id=linha["id"], titulo=linha["titulo"], prazo=_data(linha["prazo"]), feita=bool(linha["feita"]))
        for linha in linhas
    ]


def criar_acao(
    conexao: sqlite3.Connection,
    meta_id: int,
    titulo: str,
    prazo: date | None = None,
    reabrir: bool = False,
) -> None:
    """Se a meta já tem uma ação com esse título, ela não se repete.

    Com "reabrir", ela volta a ficar pendente e recebe o prazo novo, se houver um: é o
    que se espera ao escrever de novo algo que já foi feito.
    """
    with conexao:
        conexao.execute(
            """
            INSERT INTO acoes (meta_id, titulo, prazo) VALUES (:meta_id, :titulo, :prazo)
            ON CONFLICT (meta_id, titulo) DO UPDATE SET
                feita = 0,
                prazo = COALESCE(excluded.prazo, prazo)
            WHERE :reabrir
            """,
            {"meta_id": meta_id, "titulo": titulo, "prazo": _texto(prazo), "reabrir": reabrir},
        )


def alternar_acao(conexao: sqlite3.Connection, meta_id: int, acao_id: int) -> None:
    with conexao:
        conexao.execute(
            "UPDATE acoes SET feita = 1 - feita WHERE id = ? AND meta_id = ?", (acao_id, meta_id)
        )


def excluir_acao(conexao: sqlite3.Connection, meta_id: int, acao_id: int) -> None:
    with conexao:
        conexao.execute("DELETE FROM acoes WHERE id = ? AND meta_id = ?", (acao_id, meta_id))


# ---------- Hábitos ----------


def listar_habitos(conexao: sqlite3.Connection) -> list[Habito]:
    linhas = conexao.execute("SELECT id, nome, vezes_por_semana FROM habitos ORDER BY id")
    return [Habito(**dict(linha)) for linha in linhas]


def salvar_habito(conexao: sqlite3.Connection, nome: str, vezes_por_semana: int) -> None:
    """Cria o hábito ou, se o nome já existir, muda a frequência.

    "Pilates" e "pilates" são o mesmo hábito. A comparação é feita aqui porque o
    SQLite só ignora maiúsculas em letras sem acento.
    """
    iguais = [h for h in listar_habitos(conexao) if h.nome.casefold() == nome.casefold()]
    with conexao:
        if iguais:
            conexao.execute(
                "UPDATE habitos SET vezes_por_semana = ? WHERE id = ?",
                (vezes_por_semana, iguais[0].id),
            )
        else:
            conexao.execute(
                "INSERT INTO habitos (slug, nome, vezes_por_semana) VALUES (?, ?, ?)",
                (nome, nome, vezes_por_semana),
            )


def excluir_habito(conexao: sqlite3.Connection, habito_id: int) -> None:
    with conexao:
        conexao.execute("DELETE FROM habitos WHERE id = ?", (habito_id,))


def listar_checks(conexao: sqlite3.Connection, inicio: date, fim: date) -> set[tuple[int, date]]:
    """Pares (hábito, dia) marcados no período, incluindo início e fim."""
    linhas = conexao.execute(
        "SELECT habito_id, data FROM checks WHERE data BETWEEN ? AND ?",
        (_texto(inicio), _texto(fim)),
    )
    return {(linha["habito_id"], _data(linha["data"])) for linha in linhas}


def alternar_check(conexao: sqlite3.Connection, habito_id: int, data: date) -> None:
    """Desmarca se estava marcado; marca se não estava."""
    par = (habito_id, _texto(data))
    with conexao:
        apagados = conexao.execute("DELETE FROM checks WHERE habito_id = ? AND data = ?", par)
        if apagados.rowcount == 0:
            conexao.execute("INSERT INTO checks (habito_id, data) VALUES (?, ?)", par)


# ---------- Vision board ----------


def listar_fotos(conexao: sqlite3.Connection) -> list[Foto]:
    """Da mais nova para a mais antiga."""
    return [Foto(**dict(linha)) for linha in conexao.execute("SELECT * FROM fotos ORDER BY id DESC")]


def criar_foto(
    conexao: sqlite3.Connection,
    arquivo: str,
    medidas: tuple[int, int] | None = None,
    credito: str = "",
    link: str = "",
) -> None:
    largura, altura = medidas or (None, None)
    with conexao:
        conexao.execute(
            "INSERT INTO fotos (arquivo, largura, altura, credito, link) VALUES (?, ?, ?, ?, ?)",
            (arquivo, largura, altura, credito, link),
        )


def atualizar_foto(
    conexao: sqlite3.Connection, foto_id: int, legenda: str, meta_id: int | None
) -> None:
    with conexao:
        conexao.execute(
            "UPDATE fotos SET legenda = ?, meta_id = ? WHERE id = ?", (legenda, meta_id, foto_id)
        )


def excluir_foto(conexao: sqlite3.Connection, foto_id: int) -> None:
    with conexao:
        conexao.execute("DELETE FROM fotos WHERE id = ?", (foto_id,))


# ---------- Conversa com a ajudante ----------


def listar_mensagens(conexao: sqlite3.Connection) -> list[Mensagem]:
    linhas = conexao.execute("SELECT id, autor, texto FROM mensagens ORDER BY id")
    return [Mensagem(**dict(linha)) for linha in linhas]


def salvar_conversa(
    conexao: sqlite3.Connection, pergunta: str, resposta: str, sugestoes: list[dict]
) -> None:
    """Grava a pergunta, a resposta e as sugestões de uma vez só.

    Cada sugestão traz meta_id, titulo, porque e prazo (date ou None).
    """
    inserir = "INSERT INTO mensagens (autor, texto) VALUES (?, ?)"
    with conexao:
        conexao.execute(inserir, ("pessoa", pergunta))
        mensagem_id = conexao.execute(inserir, ("ajudante", resposta)).lastrowid
        conexao.executemany(
            """
            INSERT INTO sugestoes (mensagem_id, meta_id, titulo, porque, prazo)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (mensagem_id, item["meta_id"], item["titulo"], item["porque"], _texto(item["prazo"]))
                for item in sugestoes
            ],
        )


def listar_sugestoes(conexao: sqlite3.Connection) -> list[Sugestao]:
    metas = {meta.id: meta for meta in listar_metas(conexao)}
    return [
        Sugestao(
            id=linha["id"],
            mensagem_id=linha["mensagem_id"],
            meta=metas[linha["meta_id"]],
            titulo=linha["titulo"],
            porque=linha["porque"],
            prazo=_data(linha["prazo"]),
            situacao=linha["situacao"],
        )
        for linha in conexao.execute("SELECT * FROM sugestoes ORDER BY id")
    ]


def responder_sugestao(conexao: sqlite3.Connection, sugestao_id: int, situacao: str) -> None:
    with conexao:
        conexao.execute("UPDATE sugestoes SET situacao = ? WHERE id = ?", (situacao, sugestao_id))


def apagar_conversa(conexao: sqlite3.Connection) -> None:
    with conexao:
        conexao.execute("DELETE FROM mensagens")
