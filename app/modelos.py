"""Formato dos dados que circulam pelo app.

O repositório lê linhas do banco e devolve estes objetos, já com as datas
convertidas. O resto do código não precisa saber como o SQLite guarda nada.
"""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Categoria:
    nome: str
    icone: str  # id de um ícone de static/icones.svg


CATEGORIAS = {
    "redes": Categoria("Redes sociais", "pessoas"),
    "dinheiro": Categoria("Dinheiro", "moeda"),
    "leitura": Categoria("Leitura", "livro"),
    "estudo": Categoria("Estudo", "relogio"),
    "saude": Categoria("Saúde", "coracao"),
    "carreira": Categoria("Carreira", "maleta"),
    "outra": Categoria("Outra", "alvo"),
}


@dataclass(frozen=True)
class Meta:
    id: int
    slug: str  # nome usado no endereço da página, ex.: /metas/livros-lidos
    nome: str
    categoria: str  # uma das chaves de CATEGORIAS
    unidade: str  # "livros", "horas", "km"... ou "R$"
    valor_inicial: float
    alvo: float
    data_inicio: date
    prazo: date
    motivo: str  # por que a meta importa; pode ficar vazio
    nicho: str  # só para redes sociais: o assunto do perfil
    link: str  # perfil, planilha ou página ligada à meta

    @property
    def icone(self) -> str:
        return CATEGORIAS[self.categoria].icone


@dataclass(frozen=True)
class Registro:
    id: int
    data: date
    valor: float  # sempre o total acumulado até essa data
    origem: str  # "manual" hoje; no futuro, "timer", "leitor"...


@dataclass(frozen=True)
class Acao:
    id: int
    titulo: str
    prazo: date | None
    feita: bool


@dataclass(frozen=True)
class Habito:
    id: int
    nome: str
    vezes_por_semana: int


@dataclass(frozen=True)
class Sugestao:
    """Ação proposta pela ajudante. Só entra no plano se a pessoa aceitar."""

    id: int
    mensagem_id: int
    meta: Meta
    titulo: str
    porque: str
    prazo: date | None
    situacao: str  # "pendente", "aceita" ou "dispensada"


@dataclass(frozen=True)
class Mensagem:
    id: int
    autor: str  # "pessoa" ou "ajudante"
    texto: str
