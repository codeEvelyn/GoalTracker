"""Junta os dados do repositório com os cálculos.

As páginas e a ajudante usam as mesmas funções, então os números são sempre iguais
em todo lugar.
"""

import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, timedelta
from functools import cache

from app import calculos, formatos
from app.calculos import Situacao
from app.config import PASTA_DADOS
from app.modelos import Acao, Habito, Meta, Registro


# ---------- Metas ----------


@dataclass(frozen=True)
class ResumoMeta:
    meta: Meta
    atual: float
    falta: float
    progresso: float
    esperado: float
    situacao: Situacao
    ritmo_necessario: float | None
    projecao: date | None  # quando chega ao alvo se continuar como está

    @property
    def folga(self) -> float:
        """Progresso menos o esperado: negativo quer dizer atraso."""
        return self.progresso - self.esperado

    @property
    def em_dia(self) -> bool:
        """Meta que ainda não começou também está em dia: não há o que cobrar."""
        return self.situacao != Situacao.ATRASADA

    @property
    def ritmo_em_texto(self) -> str:
        return formatos.descrever_ritmo(self.ritmo_necessario, self.falta, self.meta.unidade)

    @property
    def largura_da_barra(self) -> float:
        """Progresso limitado a 0-100, porque a barra não pode vazar da tela."""
        return min(max(self.progresso, 0), 1) * 100


def valor_em(meta: Meta, registros: list[Registro], dia: date) -> float:
    """Último total conhecido até o dia, ou o valor inicial se não houver."""
    anteriores = [registro for registro in registros if registro.data <= dia]
    if not anteriores:
        return meta.valor_inicial
    return max(anteriores, key=lambda registro: registro.data).valor


def resumir_meta(meta: Meta, registros: list[Registro], hoje: date) -> ResumoMeta:
    atual = valor_em(meta, registros, hoje)
    progresso = calculos.calcular_progresso(meta.valor_inicial, atual, meta.alvo)

    return ResumoMeta(
        meta=meta,
        atual=atual,
        falta=max(meta.alvo - atual, 0),
        progresso=progresso,
        esperado=calculos.calcular_esperado(meta.data_inicio, meta.prazo, hoje),
        situacao=calculos.calcular_situacao(progresso, meta.data_inicio, meta.prazo, hoje),
        ritmo_necessario=calculos.calcular_ritmo_necessario(
            atual, meta.alvo, meta.data_inicio, meta.prazo, hoje
        ),
        projecao=calculos.calcular_projecao(
            meta.valor_inicial, atual, meta.alvo, meta.data_inicio, hoje
        ),
    )


# Um trilhão. Sem um limite, a soma de dois números enormes viraria "infinito", e
# nenhuma tela conseguiria mais mostrar a meta.
MAIOR_NUMERO = 1_000_000_000_000


def conferir_tamanho(numero: float) -> None:
    if numero > MAIOR_NUMERO:
        raise ValueError("Esse número é grande demais para o painel.")


def conferir_ano(dia: date) -> None:
    """Pega erros de digitação, como 0207, antes que os gráficos percorram séculos."""
    if not 2000 <= dia.year <= 2100:
        raise ValueError(f"Confira o ano da data: {dia.year:04}.")


def calcular_novo_total(
    meta: Meta, registros: list[Registro], valor: float, dia: date, somar: bool, hoje: date
) -> float:
    """Total a gravar no dia. Lança ValueError, com a mensagem da tela, se não puder."""
    if dia > hoje:
        raise ValueError("A data não pode ser no futuro.")
    conferir_ano(dia)
    conferir_tamanho(valor)
    if not somar:
        return valor

    # Somar em um dia antigo deixaria errados os totais dos dias seguintes.
    if any(registro.data > dia for registro in registros):
        raise ValueError(
            "Já existe um registro depois dessa data. Para corrigir um dia antigo, "
            'escolha "Novo total".'
        )
    total = valor_em(meta, registros, dia) + valor
    conferir_tamanho(total)
    return total


# ---------- Visão geral ----------


@dataclass(frozen=True)
class Passo:
    """Uma ação do plano junto com a meta a que ela pertence."""

    meta: Meta
    acao: Acao


def escolher_foco(resumos: list[ResumoMeta]) -> ResumoMeta | None:
    """A meta que mais precisa de atenção: a mais longe do esperado."""
    abertas = [
        resumo
        for resumo in resumos
        if resumo.situacao not in (Situacao.CONCLUIDA, Situacao.NAO_COMECOU)
    ]
    return min(abertas, key=lambda resumo: resumo.folga, default=None)


def juntar_proximos_passos(passos: list[Passo], quantidade: int = 5) -> list[Passo]:
    """Ações pendentes de todas as metas, pelo prazo mais próximo."""
    pendentes = [passo for passo in passos if not passo.acao.feita]
    pendentes.sort(key=lambda passo: passo.acao.prazo or date.max)
    return pendentes[:quantidade]


def agrupar_por_situacao(resumos: list[ResumoMeta]) -> dict[Situacao, list[ResumoMeta]]:
    """Colunas do quadro, na ordem de Situacao. Situação sem meta não aparece."""
    colunas = {situacao: [r for r in resumos if r.situacao == situacao] for situacao in Situacao}
    return {situacao: lista for situacao, lista in colunas.items() if lista}


# ---------- Definição das metas ----------

ENDERECOS_RESERVADOS = {"nova", "previa"}  # já são páginas do app


def criar_slug(nome: str, usados: set[str]) -> str:
    """"Viagem à Bahia!" vira "viagem-a-bahia"; se já existir, "viagem-a-bahia-2"."""
    # NFKD separa a letra do acento ("ã" vira "a" + "~"); o encode joga o acento fora.
    sem_acento = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode()
    base = re.sub(r"[^a-z0-9]+", "-", sem_acento.lower()).strip("-") or "meta"

    slug, numero = base, 2
    while slug in usados | ENDERECOS_RESERVADOS:
        slug, numero = f"{base}-{numero}", numero + 1
    return slug


def escolher_inicio(hoje: date) -> date:
    """O painel é de 2027: antes disso, as metas começam em 1º de janeiro."""
    return max(hoje, date(2027, 1, 1))


def validar_definicao(alvo: float, valor_inicial: float, inicio: date, prazo: date, link: str) -> None:
    """Lança ValueError, com a mensagem da tela, se a meta não fizer sentido."""
    if alvo <= valor_inicial:
        raise ValueError(
            "O alvo deve ser maior que o valor inicial. Para algo que diminui, conte o "
            'quanto já avançou: em vez de "dever menos", use "valor já pago".'
        )
    conferir_tamanho(alvo)
    # A tela mostra duas casas: com menos que isso, o gráfico não teria altura.
    if round(alvo - valor_inicial, 6) < 0.01:
        raise ValueError("O alvo está perto demais do valor inicial.")
    conferir_ano(inicio)
    conferir_ano(prazo)
    if prazo <= inicio:
        raise ValueError("O prazo deve ser depois da data de início.")
    # Sem isso, um link "javascript:..." viraria código rodando ao clicar.
    if link and not link.startswith(("https://", "http://")):
        raise ValueError("O link deve começar com https://")


@cache
def ler_modelos() -> list[dict]:
    """Modelos da tela "Nova meta"."""
    return json.loads((PASTA_DADOS / "modelos.json").read_text(encoding="utf-8"))


@cache
def ler_ideias() -> dict[str, list[dict]]:
    return json.loads((PASTA_DADOS / "ideias.json").read_text(encoding="utf-8"))


def escolher_ideias(categoria: str, no_plano: set[str], rodada: int, quantidade: int = 3) -> list[dict]:
    """Ideias da categoria que ainda não estão no plano. Cada rodada mostra outras."""
    novas = [ideia for ideia in ler_ideias()[categoria] if ideia["titulo"] not in no_plano]
    if not novas:
        return []
    inicio = rodada * quantidade % len(novas)
    return (novas[inicio:] + novas[:inicio])[:quantidade]


# ---------- Semana ----------


@dataclass(frozen=True)
class LinhaDaSemana:
    habito: Habito
    feitos: list[bool]  # um por dia, de segunda a domingo

    @property
    def total(self) -> int:
        return sum(self.feitos)

    @property
    def cumprido(self) -> bool:
        return self.total >= self.habito.vezes_por_semana


def dias_da_semana(dia: date) -> list[date]:
    """Os sete dias, de segunda a domingo, da semana que contém o dia."""
    segunda = dia - timedelta(days=dia.weekday())
    return [segunda + timedelta(days=numero) for numero in range(7)]


def montar_semana(
    habitos: list[Habito], checks: set[tuple[int, date]], dias: list[date]
) -> list[LinhaDaSemana]:
    return [
        LinhaDaSemana(habito, [(habito.id, dia) in checks for dia in dias]) for habito in habitos
    ]
