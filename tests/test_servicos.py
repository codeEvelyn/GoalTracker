"""Testes das regras que juntam dados e cálculos."""

from datetime import date

import pytest

from app import servicos
from app.calculos import Situacao
from app.modelos import CATEGORIAS, Acao, Habito, Registro

HOJE = date(2027, 7, 2)
REGISTROS = [
    Registro(id=2, data=date(2027, 6, 20), valor=10, origem="manual"),
    Registro(id=1, data=date(2027, 3, 1), valor=4, origem="manual"),
]


# ---------- Resumo da meta ----------


def test_resumo_usa_o_ultimo_registro(livros):
    resumo = servicos.resumir_meta(livros, REGISTROS, HOJE)

    assert resumo.atual == 10
    assert resumo.falta == 14
    assert resumo.situacao == Situacao.ATRASADA
    assert resumo.ritmo_necessario == pytest.approx(14 / 26)


def test_resumo_sem_registros_usa_o_valor_inicial(livros):
    assert servicos.resumir_meta(livros, [], HOJE).atual == livros.valor_inicial


def test_resumo_ignora_registros_depois_de_hoje(livros):
    assert servicos.resumir_meta(livros, REGISTROS, date(2027, 4, 1)).atual == 4


def test_meta_que_nao_comecou_nao_conta_como_atrasada(livros):
    assert servicos.resumir_meta(livros, [], date(2026, 12, 27)).em_dia
    assert not servicos.resumir_meta(livros, [], HOJE).em_dia


def test_barra_nao_passa_de_100(livros):
    registros = [Registro(id=1, data=HOJE, valor=30, origem="manual")]
    resumo = servicos.resumir_meta(livros, registros, HOJE)

    assert resumo.progresso == 1.25
    assert resumo.largura_da_barra == 100


# ---------- Registrar um valor ----------


@pytest.mark.parametrize(
    ("dia", "somar", "total"),
    [
        (HOJE, True, 12),  # 10 + 2
        (date(2027, 6, 20), True, 12),  # no mesmo dia do último registro também soma
        (HOJE, False, 2),  # novo total
        (date(2027, 4, 1), False, 2),  # corrigir um dia antigo pelo total é permitido
    ],
)
def test_novo_total(livros, dia, somar, total):
    assert servicos.calcular_novo_total(livros, REGISTROS, 2, dia, somar, HOJE) == total


def test_recusa_data_futura(livros):
    with pytest.raises(ValueError, match="futuro"):
        servicos.calcular_novo_total(livros, REGISTROS, 2, date(2027, 7, 3), True, HOJE)


def test_recusa_somar_antes_do_ultimo_registro(livros):
    with pytest.raises(ValueError, match="Novo total"):
        servicos.calcular_novo_total(livros, REGISTROS, 2, date(2027, 4, 1), True, HOJE)


# ---------- Visão geral ----------


def test_foco_e_a_meta_mais_longe_do_esperado(livros):
    def resumo(valor):
        return servicos.resumir_meta(livros, [Registro(1, HOJE, valor, "manual")], HOJE)

    atrasada, adiantada, concluida = resumo(5), resumo(20), resumo(24)

    assert servicos.escolher_foco([adiantada, atrasada, concluida]) is atrasada
    assert servicos.escolher_foco([concluida]) is None


def test_proximos_passos_pelo_prazo(livros):
    acoes = [
        Acao(1, "sem prazo", None, False),
        Acao(2, "agosto", date(2027, 8, 1), False),
        Acao(3, "feita", date(2027, 1, 1), True),
        Acao(4, "julho", date(2027, 7, 5), False),
    ]
    passos = servicos.juntar_proximos_passos([servicos.Passo(livros, acao) for acao in acoes])

    assert [passo.acao.titulo for passo in passos] == ["julho", "agosto", "sem prazo"]


# ---------- Definição das metas ----------


@pytest.mark.parametrize(
    ("nome", "slug"),
    [
        ("Viagem à Bahia!", "viagem-a-bahia"),
        ("Livros", "livros-2"),  # já existe
        ("Nova", "nova-2"),  # /metas/nova é uma página do app
        ("🌸", "meta"),
    ],
)
def test_criar_slug(nome, slug):
    assert servicos.criar_slug(nome, usados={"livros"}) == slug


@pytest.mark.parametrize(
    ("mudanca", "mensagem"),
    [
        ({"alvo": 0}, "alvo"),
        ({"prazo": date(2027, 1, 1)}, "prazo"),
        ({"link": "javascript:alert(1)"}, "link"),
    ],
)
def test_definicao_invalida(mudanca, mensagem):
    dados = {
        "alvo": 10,
        "valor_inicial": 0,
        "inicio": date(2027, 1, 1),
        "prazo": date(2027, 12, 31),
        "link": "",
    }
    servicos.validar_definicao(**dados)  # sem a mudança, é válida

    with pytest.raises(ValueError, match=mensagem):
        servicos.validar_definicao(**{**dados, **mudanca})


def test_modelos_sao_metas_validas():
    for modelo in servicos.ler_modelos():
        assert modelo["categoria"] in CATEGORIAS
        assert modelo["alvo"] > 0


def test_ideias_mudam_a_cada_rodada_e_pulam_as_do_plano():
    primeira = servicos.escolher_ideias("leitura", set(), rodada=0)
    segunda = servicos.escolher_ideias("leitura", set(), rodada=1)
    sem_repetir = servicos.escolher_ideias("leitura", {primeira[0]["titulo"]}, rodada=0)

    assert len(primeira) == 3
    assert primeira != segunda
    assert primeira[0] not in sem_repetir


def test_toda_categoria_tem_ideias():
    assert set(servicos.ler_ideias()) == set(CATEGORIAS)


# ---------- Semana ----------


@pytest.mark.parametrize("dia", [date(2027, 6, 28), HOJE, date(2027, 7, 4)])
def test_semana_vai_de_segunda_a_domingo(dia):
    dias = servicos.dias_da_semana(dia)

    assert len(dias) == 7
    assert (dias[0], dias[-1]) == (date(2027, 6, 28), date(2027, 7, 4))


def test_habito_cumprido_ao_chegar_na_frequencia():
    pilates = Habito(id=1, nome="Pilates", vezes_por_semana=2)
    dias = servicos.dias_da_semana(HOJE)

    [uma_vez] = servicos.montar_semana([pilates], {(1, dias[0])}, dias)
    [duas_vezes] = servicos.montar_semana([pilates], {(1, dias[0]), (1, dias[2])}, dias)

    assert (uma_vez.total, uma_vez.cumprido) == (1, False)
    assert (duas_vezes.total, duas_vezes.cumprido) == (2, True)
