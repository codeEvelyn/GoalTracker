"""Preenche o banco do modo exemplo, simulando meio ano de uso."""

import json
import sqlite3
from datetime import date

from app import repositorio
from app.config import PASTA_DADOS


def _dia(texto: str | None) -> date | None:
    return date.fromisoformat(texto) if texto else None


def preencher_se_vazio(conexao: sqlite3.Connection) -> None:
    """Para voltar ao exemplo original, apague dados/exemplo.db e reinicie o app."""
    if repositorio.listar_metas(conexao):
        return
    dados = json.loads((PASTA_DADOS / "exemplo.json").read_text(encoding="utf-8"))

    for item in dados["metas"]:
        completo = {"motivo": "", "nicho": "", "link": "", **item}
        completo["data_inicio"] = _dia(item["data_inicio"])
        completo["prazo"] = _dia(item["prazo"])
        meta = repositorio.criar_meta(conexao, completo)

        for dia, valor in item["registros"].items():
            repositorio.salvar_registro(conexao, meta.id, _dia(dia), valor, "exemplo")

        feitas = {acao["titulo"] for acao in item["acoes"] if acao.get("feita")}
        for acao in item["acoes"]:
            repositorio.criar_acao(conexao, meta.id, acao["titulo"], _dia(acao["prazo"]))
        for acao in repositorio.listar_acoes(conexao, meta.id):
            if acao.titulo in feitas:
                repositorio.alternar_acao(conexao, meta.id, acao.id)

    for item in dados["habitos"]:
        repositorio.salvar_habito(conexao, item["nome"], item["vezes_por_semana"])
    checks = {item["nome"]: item["checks"] for item in dados["habitos"]}
    for habito in repositorio.listar_habitos(conexao):
        for dia in checks[habito.nome]:
            repositorio.alternar_check(conexao, habito.id, _dia(dia))
