"""Transforma números e datas em texto em português.

Os templates usam estas funções como filtros: {{ meta.prazo | data }}.
"""

import math
from datetime import date

MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
MESES_POR_EXTENSO = [
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
]  # fmt: skip
DIAS_DA_SEMANA = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
SINGULARES_IRREGULARES = {"meses": "mês", "vezes": "vez"}


def formatar_data(dia: date) -> str:
    """2027-07-02 vira "2 jul 2027"."""
    return f"{dia.day} {MESES[dia.month - 1]} {dia.year}"


def formatar_numero(numero: float, unidade: str = "") -> str:
    """3100 vira "3.100"; em R$, 3600.5 vira "R$ 3.600,50"."""
    dinheiro = unidade == "R$"
    numero = round(numero, 2) or 0.0  # o "or" troca -0.0 por 0.0
    texto = f"{abs(numero):,.2f}"  # formato americano: 3,600.50
    inteiro, centavos = texto.split(".")

    texto = inteiro.replace(",", ".")
    if centavos != "00":
        texto += "," + (centavos if dinheiro else centavos.rstrip("0"))

    sinal = "-" if numero < 0 else ""
    return f"{sinal}R$ {texto}" if dinheiro else f"{sinal}{texto}"


def passar_para_singular(unidade: str) -> str:
    """"livros" vira "livro" e "seguidores" vira "seguidor"; "km" fica igual.

    A pessoa pode inventar a unidade, então esta é uma regra simples que acerta
    os casos comuns, e não todas as palavras do português.
    """
    if unidade in SINGULARES_IRREGULARES:
        return SINGULARES_IRREGULARES[unidade]
    if unidade.endswith("ões"):
        return unidade.removesuffix("ões") + "ão"
    if unidade.endswith("ores"):
        return unidade.removesuffix("es")
    if unidade.endswith(("is", "ês", "us", "ss")):  # lápis, inglês, ônibus
        return unidade
    return unidade.removesuffix("s")


def formatar_quantidade(numero: float, unidade: str) -> str:
    """Número com a unidade: "24 livros", "1 livro" ou "R$ 6.000"."""
    if unidade == "R$":
        return formatar_numero(numero, unidade)
    if numero == 1:
        unidade = passar_para_singular(unidade)
    return f"{formatar_numero(numero)} {unidade}".strip()  # na prévia, a unidade pode faltar


def formatar_porcentagem(fracao: float) -> str:
    """0.42 vira "42%". Arredonda para baixo: 99,9% nunca aparece como 100%."""
    return f"{math.floor(round(fracao * 100, 6))}%"


def descrever_ritmo(por_semana: float | None, falta: float, unidade: str) -> str:
    """Ritmo necessário em palavras: "1 a cada 13 dias" ou "77 por semana"."""
    if por_semana is None:
        return "Prazo encerrado"
    if por_semana == 0:
        return "Alvo alcançado"

    if unidade != "R$":
        if falta <= 1:  # "1 a cada 606 dias" não ajudaria ninguém
            return f"só {formatar_quantidade(falta, unidade)}"
        if por_semana < 1:
            dias = math.floor(round(7 / por_semana, 6))
            return f"1 a cada {dias} dias"

    # Arredonda para cima: seguir o número mostrado sempre basta para chegar lá.
    arredondado = math.ceil(round(por_semana, 6))
    return f"{formatar_numero(arredondado, unidade)} por semana"


def formatar_para_campo(numero: float | str) -> str:
    """Número para um <input type="number">: 24.0 vira "24", e 0.5 fica "0.5"."""
    if isinstance(numero, float) and numero.is_integer():
        return str(int(numero))
    return str(numero)
