"""Cálculos de progresso e ritmo das metas.

Só funções puras: recebem valores e devolvem um resultado, sem ler banco,
relógio ou página. Por isso "hoje" é sempre um parâmetro, e os testes
conseguem simular qualquer dia do ano.

Progresso e esperado são frações: 0.5 significa 50%.
"""

import math
from datetime import date, timedelta
from enum import StrEnum

# Diferença entre progresso e esperado que ainda conta como "no ritmo":
# 0.05 são 5 pontos percentuais, para mais ou para menos.
TOLERANCIA = 0.05


class Situacao(StrEnum):
    """Situações possíveis de uma meta. Os valores são as classes do CSS."""

    NAO_COMECOU = "nao-comecou"
    ATRASADA = "atrasada"
    NO_RITMO = "no-ritmo"
    ADIANTADA = "adiantada"
    CONCLUIDA = "concluida"

    @property
    def rotulo(self) -> str:
        """Texto mostrado na tela."""
        return {
            Situacao.NAO_COMECOU: "Não começou",
            Situacao.ATRASADA: "Atrasada",
            Situacao.NO_RITMO: "No ritmo",
            Situacao.ADIANTADA: "Adiantada",
            Situacao.CONCLUIDA: "Concluída",
        }[self]


def calcular_progresso(inicial: float, atual: float, alvo: float) -> float:
    """Quanto do caminho entre o valor inicial e o alvo já foi percorrido.

    Pode passar de 1 (alvo superado) ou ficar abaixo de 0 (valor menor que
    o inicial, como ao perder seguidores).
    """
    if alvo <= inicial:
        raise ValueError("O alvo deve ser maior que o valor inicial.")

    return (atual - inicial) / (alvo - inicial)


def calcular_esperado(inicio: date, prazo: date, hoje: date) -> float:
    """Quanto do prazo já passou, que é o progresso esperado para hoje.

    Fica sempre entre 0 (antes do início) e 1 (depois do prazo).
    """
    if prazo <= inicio:
        raise ValueError("O prazo deve ser depois da data de início.")

    fracao = (hoje - inicio).days / (prazo - inicio).days
    return min(max(fracao, 0.0), 1.0)


def calcular_situacao(progresso: float, inicio: date, prazo: date, hoje: date) -> Situacao:
    """Compara o progresso com o esperado e diz como a meta está.

    A ordem das verificações importa: uma meta concluída continua concluída
    mesmo antes do início ou depois do prazo.
    """
    esperado = calcular_esperado(inicio, prazo, hoje)

    if progresso >= 1:
        return Situacao.CONCLUIDA
    if hoje < inicio:
        return Situacao.NAO_COMECOU
    if hoje > prazo:
        return Situacao.ATRASADA

    # O round evita erro de ponto flutuante no limite da tolerância:
    # em Python, 0.55 - 0.50 dá 0.050000000000000044, e não 0.05.
    diferenca = round(progresso - esperado, 6)

    if diferenca < -TOLERANCIA:
        return Situacao.ATRASADA
    if diferenca > TOLERANCIA:
        return Situacao.ADIANTADA
    return Situacao.NO_RITMO


def calcular_ritmo_necessario(
    atual: float, alvo: float, inicio: date, prazo: date, hoje: date
) -> float | None:
    """Quanto falta avançar por semana, a partir de hoje, para chegar ao alvo.

    Devolve 0 se o alvo já foi alcançado e None se o prazo acabou.
    """
    if atual >= alvo:
        return 0.0
    if hoje > prazo:
        return None

    # Antes do início, conta a partir do primeiro dia da meta.
    semanas = (prazo - max(hoje, inicio)).days / 7

    # Na última semana, o necessário é simplesmente tudo o que falta. Sem o
    # max, faltar 2 livros em 3 dias viraria "4,7 livros por semana".
    return (alvo - atual) / max(semanas, 1.0)


def calcular_projecao(
    inicial: float, atual: float, alvo: float, inicio: date, hoje: date
) -> date | None:
    """Dia em que a meta chega ao alvo se o ritmo médio até hoje continuar.

    Devolve None quando ainda não dá para saber: a meta não andou, ou levaria
    tempo demais para a data fazer sentido.
    """
    if atual >= alvo:
        return hoje

    dias_passados = (hoje - inicio).days
    if dias_passados <= 0 or atual <= inicial:
        return None

    por_dia = (atual - inicial) / dias_passados
    dias_que_faltam = math.ceil(round((alvo - atual) / por_dia, 6))
    if dias_que_faltam > 3650:  # mais de 10 anos
        return None
    return hoje + timedelta(days=dias_que_faltam)
