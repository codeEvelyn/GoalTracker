"""Arquivos de foto do vision board: conferir, guardar e apagar.

A foto fica em uma pasta do computador, e o banco guarda só o nome do arquivo.
A pasta está no .gitignore: nenhuma foto vai para o GitHub.
"""

from pathlib import Path
from uuid import uuid4

TAMANHO_MAXIMO = 15 * 1024 * 1024  # 15 MB, folgado para uma foto de celular

# Extensão de cada formato aceito e o tipo que o navegador espera receber.
TIPOS = {
    "jpg": "image/jpeg",
    "png": "image/png",
    "gif": "image/gif",
    "webp": "image/webp",
    "avif": "image/avif",
}


def descobrir_formato(conteudo: bytes) -> str | None:
    """Olha os primeiros bytes, porque o nome do arquivo pode mentir.

    SVG fica de fora de propósito: ele pode ter código dentro.
    """
    if conteudo.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if conteudo.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if conteudo.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if conteudo[:4] == b"RIFF" and conteudo[8:12] == b"WEBP":
        return "webp"
    if conteudo[4:12] == b"ftypavif":
        return "avif"
    return None


def guardar(pasta: Path, conteudo: bytes) -> str | None:
    """Grava a foto e devolve o nome dado a ela, ou None se não der para aceitar."""
    formato = descobrir_formato(conteudo)
    if formato is None or len(conteudo) > TAMANHO_MAXIMO:
        return None
    # Um nome sorteado nunca se repete nem carrega o que a pessoa escreveu no original.
    nome = f"{uuid4().hex}.{formato}"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / nome).write_bytes(conteudo)
    return nome


def apagar(pasta: Path, nome: str) -> None:
    (pasta / nome).unlink(missing_ok=True)
