"""Lê os números de uma meta e escreve o que eles dizem, em frases.

É a parte da ajudante que muda de pessoa para pessoa: o guia é pronto, mas esta
análise sai do histórico da meta. Cada função cuida de uma observação e devolve
None quando não há nada útil a dizer.
"""

import math
from datetime import date, timedelta

from app import formatos, graficos
from app.calculos import Situacao
from app.modelos import Acao, Registro
from app.servicos import ResumoMeta

DIAS_SEM_REGISTRO = 14
# Em metas pequenas, certas frases ficam estranhas: "você está 0,8 livro atrás" e
# "metade: 1,5 projeto". Abaixo destes tamanhos, a análise fala de outro jeito.
MINIMO_PARA_DISTANCIA = 10
MINIMO_PARA_MARCO = 4
MARCOS = {0.25: "um quarto", 0.5: "metade", 0.75: "três quartos", 1: "o alvo"}


def analisar(
    resumo: ResumoMeta, registros: list[Registro], acoes: list[Acao], hoje: date
) -> list[str]:
    """Observações sobre a meta, da mais importante para a menos."""
    observacoes = [
        _distancia_do_plano(resumo),
        _proximo_marco(resumo, hoje),
        _melhor_mes(resumo, registros, hoje),
        _ultimo_registro(resumo, registros, hoje),
        _plano(acoes, hoje),
    ]
    return [texto for texto in observacoes if texto]


def _tamanho(resumo: ResumoMeta) -> float:
    return resumo.meta.alvo - resumo.meta.valor_inicial


def _quantidade(resumo: ResumoMeta, valor: float) -> str:
    """Arredonda: "faltam 2 livros" diz mais do que "faltam 1,97 livros"."""
    casas = 0 if _tamanho(resumo) >= 10 else 1
    return formatos.formatar_quantidade(round(valor, casas), resumo.meta.unidade)


def _distancia_do_plano(resumo: ResumoMeta) -> str:
    meta = resumo.meta
    ritmo = resumo.ritmo_em_texto

    if resumo.situacao == Situacao.CONCLUIDA:
        return f"Você já chegou ao alvo de {formatos.formatar_quantidade(meta.alvo, meta.unidade)}."
    if resumo.situacao == Situacao.NAO_COMECOU:
        return f"A meta começa em {formatos.formatar_data(meta.data_inicio)}. O ritmo será de {ritmo}."
    if resumo.ritmo_necessario is None:
        return (
            f"O prazo acabou, e o que ficou para trás foi {_quantidade(resumo, resumo.falta)}. "
            "Vale definir um novo prazo."
        )

    if _tamanho(resumo) < MINIMO_PARA_DISTANCIA:
        feito = formatos.formatar_porcentagem(resumo.progresso)
        previsto = formatos.formatar_porcentagem(resumo.esperado)
        return f"Você fez {feito}, e o plano previa {previsto} até hoje. Para chegar lá: {ritmo}."

    planejado = meta.valor_inicial + (meta.alvo - meta.valor_inicial) * resumo.esperado
    distancia = _quantidade(resumo, abs(resumo.atual - planejado))
    if resumo.situacao == Situacao.ATRASADA:
        return f"Você está {distancia} atrás do plano. Para chegar no prazo, o ritmo agora é {ritmo}."
    if resumo.situacao == Situacao.ADIANTADA:
        return f"Você está {distancia} à frente do plano. Dá para seguir com calma: {ritmo}."
    return f"Você está no ritmo do plano. Para continuar assim: {ritmo}."


def _proximo_marco(resumo: ResumoMeta, hoje: date) -> str | None:
    """O próximo pedaço da meta, que anima mais do que o alvo inteiro."""
    if (
        not resumo.ritmo_necessario
        or resumo.situacao == Situacao.NAO_COMECOU
        or _tamanho(resumo) < MINIMO_PARA_MARCO
    ):
        return None

    meta = resumo.meta
    fracao, nome = next((f, n) for f, n in MARCOS.items() if f > resumo.progresso)
    # Para cima, porque não existem 3,75 livros.
    valor = min(math.ceil(meta.valor_inicial + _tamanho(resumo) * fracao), meta.alvo)
    dias = round((valor - resumo.atual) / resumo.ritmo_necessario * 7)
    chegada = formatos.formatar_data(min(hoje + timedelta(days=dias), meta.prazo))
    return (
        f"Seu próximo marco é {nome}: {formatos.formatar_quantidade(valor, meta.unidade)}. "
        f"Nesse ritmo, você chega lá em {chegada}."
    )


def _melhor_mes(resumo: ResumoMeta, registros: list[Registro], hoje: date) -> str | None:
    """Só com três meses ou mais: antes disso, "melhor mês" não quer dizer nada."""
    colunas = graficos.montar_avanco_por_mes(resumo.meta, registros, hoje)
    if len(colunas) < 3:
        return None

    melhor = max(colunas, key=lambda coluna: coluna.valor)
    if melhor.valor <= 0:
        return None

    mes = formatos.MESES_POR_EXTENSO[melhor.mes - 1]
    return (
        f"Seu melhor mês foi {mes}, com {_quantidade(resumo, melhor.valor)}. "
        "O que você fez de diferente ali?"
    )


def _ultimo_registro(resumo: ResumoMeta, registros: list[Registro], hoje: date) -> str | None:
    if not resumo.ritmo_necessario or resumo.situacao == Situacao.NAO_COMECOU:
        return None  # concluída, encerrada ou ainda por começar
    datas = [registro.data for registro in registros if registro.data <= hoje]
    if not datas:
        return "Você ainda não registrou nenhum valor. Com o primeiro, a análise fica mais certeira."

    dias = (hoje - max(datas)).days
    if dias < DIAS_SEM_REGISTRO:
        return None
    return f"Seu último registro foi há {dias} dias. Atualize o valor para os números ficarem certos."


def _plano(acoes: list[Acao], hoje: date) -> str | None:
    pendentes = [acao for acao in acoes if not acao.feita]
    vencidas = sum(1 for acao in pendentes if acao.prazo and acao.prazo < hoje)
    if not pendentes:
        return "Seu plano não tem nenhum passo pendente. Escolha um aqui embaixo."
    if vencidas:
        quantas = "1 ação vencida" if vencidas == 1 else f"{vencidas} ações vencidas"
        return f"Seu plano tem {quantas}. Faça, mude a data ou exclua, para ele voltar a ajudar."
    return f"O próximo passo do seu plano é “{pendentes[0].titulo}”."
