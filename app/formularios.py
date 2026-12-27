"""Campos dos formulários maiores.

O FastAPI confere tipos e tamanhos antes de a rota rodar. O navegador já faz
essas mesmas checagens, então a pessoa só veria um erro daqui se as burlasse.
"""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.modelos import CATEGORIAS

Numero = Annotated[float, Field(ge=0, allow_inf_nan=False)]


def Texto(maximo: int, minimo: int = 0):
    return Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=minimo, max_length=maximo)
    ]


class DefinicaoDaMeta(BaseModel):
    nome: Texto(80, minimo=1)
    categoria: Literal[tuple(CATEGORIAS)]
    unidade: Texto(20, minimo=1)
    valor_inicial: Numero = 0
    alvo: Numero
    data_inicio: date
    prazo: date
    motivo: Texto(500) = ""
    nicho: Texto(80) = ""
    link: Texto(300) = ""
    passos: Texto(2000) = ""  # só ao criar: as primeiras ações, uma por linha
