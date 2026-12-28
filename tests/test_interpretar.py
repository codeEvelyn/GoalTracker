"""Testes de quem transforma uma frase em metas e hábitos."""

import json
from datetime import date
from pathlib import Path

import pytest

from app.interpretar import HabitoEntendido, NaoEntendido, interpretar, ler_assuntos
from app.ler_texto import ler_prazo, trocar_numeros
from app.modelos import CATEGORIAS
from app.servicos import ler_modelos

INICIO = date(2027, 1, 1)
FRASES = json.loads((Path(__file__).parent / "frases_de_teste.json").read_text(encoding="utf-8"))


def resumir(item) -> dict:
    """O item no mesmo formato do arquivo de frases."""
    if isinstance(item, HabitoEntendido):
        return {"habito": item.nome, "vezes": item.vezes_por_semana, "sugerido": item.sugerido}
    return {
        "nome": item.nome,
        "categoria": item.categoria,
        "unidade": item.unidade,
        "valor_inicial": item.valor_inicial,
        "alvo": item.alvo,
        "prazo": item.prazo.isoformat(),
        "sugerido": item.sugerido,
    }


def acertou(frase: str, esperados: list[dict]) -> bool:
    """Só conta se tudo estiver certo: um campo errado já é uma frase errada."""
    itens = [resumir(item) for item in interpretar(frase, INICIO) if not isinstance(item, NaoEntendido)]
    if len(itens) != len(esperados):
        return False
    for item, esperado in zip(itens, esperados):
        padrao = {"sugerido": False}
        if "habito" not in esperado:
            padrao |= {"valor_inicial": 0, "prazo": "2027-12-31", "nome": item.get("nome")}
        if item != padrao | esperado:
            return False
    return True


@pytest.mark.parametrize(("grupo", "minimo"), [("ajuste", 0.95), ("novas", 0.75)])
def test_frases_escritas_como_uma_pessoa_escreveria(grupo, minimo):
    """Mede a taxa de acerto e mostra as frases que ainda dão errado.

    As regras foram ajustadas olhando para "ajuste", então ir bem ali era esperado.
    As de "novas" nunca foram usadas para corrigir nada: são elas que dizem como o
    app se sai com uma frase que nunca viu. Se um erro delas for corrigido, a frase
    deve passar para "ajuste", e outra entra no lugar.
    """
    erros = [item["frase"] for item in FRASES[grupo] if not acertou(item["frase"], item["itens"])]

    assert 1 - len(erros) / len(FRASES[grupo]) >= minimo, erros


# ---------- Números e prazos ----------


@pytest.mark.parametrize(
    ("escrito", "esperado"),
    [
        ("vinte e quatro livros", "24 livros"),
        ("cento e vinte", "120"),
        ("6 mil", "6000"),
        ("dois mil e quinhentos", "2500"),
        ("mil e duzentos", "1200"),
        ("1,5 mil", "1500"),
        ("5k", "5000"),
        ("R$ 6.000,50", "R$ 6000.5"),
        ("meia dúzia de cursos", "6 cursos"),
        ("duas dúzias de posts", "24 posts"),
        ("uma vez", "1 vez"),
        ("um livro", "um livro"),  # aqui "um" é artigo
        ("6 mil e 12 livros", "6000 e 12 livros"),  # duas metas, e não 6.012
        ("correr 10k", "correr 10 km"),
    ],
)
def test_trocar_numeros(escrito, esperado):
    assert trocar_numeros(escrito) == esperado


@pytest.mark.parametrize(
    ("escrito", "esperado"),
    [
        ("até outubro", date(2027, 10, 31)),
        ("até o começo de outubro", date(2027, 10, 10)),
        ("até dia 15/08", date(2027, 8, 15)),
        ("até 15 de agosto", date(2027, 8, 15)),
        ("em 3 meses", date(2027, 4, 1)),
        ("em 6 semanas", date(2027, 2, 12)),
        ("até março de 2028", date(2028, 3, 31)),
        ("até o meio do ano", date(2027, 6, 30)),
        ("até o fim do ano", date(2027, 12, 31)),
        ("ano que vem", date(2027, 12, 31)),
        ("até o Natal", date(2027, 12, 25)),
        ("nadar no mar", None),  # não é março
        ("até 31/02", date(2027, 2, 28)),
        ("juntar 2000", None),  # não é o ano 2000
    ],
)
def test_ler_prazo(escrito, esperado):
    assert ler_prazo(escrito, INICIO)[0] == esperado


def test_mes_que_ja_passou_fica_para_o_ano_seguinte():
    assert ler_prazo("até março", date(2027, 7, 2))[0] == date(2028, 3, 31)


# ---------- O que mais importa ----------


def test_o_que_a_pessoa_diz_vale_mais_do_que_o_modelo():
    [meta] = interpretar("ler 12 livros até junho", INICIO)

    assert (meta.alvo, meta.prazo, meta.sugerido) == (12, date(2027, 6, 30), False)
    assert "Montar a fila dos próximos 5 livros" in meta.passos


def test_nome_guarda_os_acentos_de_quem_escreveu():
    [meta] = interpretar("juntar 3 mil para trocar o violão", INICIO)

    assert meta.nome == "Trocar o violão"


def test_nao_inventa_a_rede_social():
    assert interpretar("ganhar 500 seguidores", INICIO)[0].nome == "Seguidores"
    assert interpretar("500 seguidores no insta", INICIO)[0].nome == "Seguidores no Instagram"


def test_verbos_sem_numero_repartem_a_frequencia():
    itens = interpretar("casar, ler e estudar todo dia", INICIO)

    assert [item.nome for item in itens] == ["Casar", "Ler", "Estudar"]
    assert [item.vezes_por_semana for item in itens[1:]] == [7, 7]


def test_prazo_para_tudo():
    itens = interpretar("ler 6 livros e juntar 3 mil, tudo até junho", INICIO)

    assert {item.prazo for item in itens} == {date(2027, 6, 30)}


@pytest.mark.parametrize(
    ("frase", "nome", "alvo"),
    [
        ("de 80 kg para 70 kg", "Quilos perdidos", 10),
        ("de 60kg pra 65kg", "Quilos ganhos", 5),
        ("reduzir a dívida de 5000 para 2000", "Reduzir a dívida", 3000),
    ],
)
def test_o_que_diminui_conta_o_quanto_ja_mudou(frase, nome, alvo):
    [meta] = interpretar(frase, INICIO)

    assert (meta.nome, meta.valor_inicial, meta.alvo) == (nome, 0, alvo)


def test_nao_sugere_quantos_quilos_perder():
    [meta] = interpretar("quero emagrecer", INICIO)

    assert meta.unidade == "treinos"


@pytest.mark.parametrize(
    ("frase", "trecho"),
    [
        ("chegar em 10k", "o que esse número conta"),
        ("gastar no máximo 500 por mês", "conta o que cresce"),
        ("guardar 10% do salário", "porcentagem"),
        ("pesar 60 kg", "quanto você quer mudar"),
        ("ler 0 livros", "maior que o valor inicial"),
        ("juntar 2000000 milhões", "grande demais"),
        ("ler " + "9" * 400 + " livros", "grande demais"),
        ("juntar " + "999." * 200 + "999 reais", "grande demais"),
        ("ser feliz", "Escolha uma ideia"),
    ],
)
def test_quando_nao_entende_diz_o_que_faltou(frase, trecho):
    [item] = interpretar(frase, INICIO)

    assert isinstance(item, NaoEntendido)
    assert trecho in item.dica


@pytest.mark.parametrize(
    ("frase", "trecho"),
    [
        ("ler 12 livros até o carnaval", "Não entendi “ate o carnaval”"),
        ("ler 12 livros até 10/10/2020", "já passou"),
        ("treinar 3x por semana até junho", "Hábito não tem prazo"),
        ("guardar 500 por mês", "Somei"),
    ],
)
def test_avisa_quando_decidiu_algo_pela_pessoa(frase, trecho):
    assert trecho in interpretar(frase, INICIO)[0].observacao


@pytest.mark.parametrize(
    "texto", ["", "   ", "\n", ",,,", "...", "e", "de", "R$", "%", "1" * 400, "🎉", "até", "até 99/99"]
)
def test_texto_estranho_nao_quebra(texto):
    assert all(isinstance(item, NaoEntendido) for item in interpretar(texto, INICIO))


def test_assuntos_combinam_com_os_modelos():
    """Cada modelo da tela precisa de palavras, e cada categoria precisa existir."""
    assert set(ler_assuntos()["modelos"]) == {modelo["nome"] for modelo in ler_modelos()}
    assert set(ler_assuntos()["categorias"]) <= set(CATEGORIAS)
    assert all(1 <= vezes <= 7 for vezes in ler_assuntos()["habitos"].values())


# ---------- Só o assunto ----------


@pytest.mark.parametrize(
    "texto", ["carreira", "Carreira!", "carrera", "melhorar minha carreira", "saúde", "redes sociais", "família"]
)
def test_so_o_assunto_vira_ideias_e_nao_um_erro(texto):
    [item] = interpretar(texto, INICIO)

    assert isinstance(item, NaoEntendido)
    assert len(item.ideias) >= 2


def test_o_app_entende_todas_as_ideias_que_oferece():
    for tema in ler_assuntos()["temas"]:
        for ideia in tema["ideias"]:
            [item] = interpretar(ideia, INICIO)
            assert not isinstance(item, NaoEntendido) and not item.sugerido, ideia


@pytest.mark.parametrize(
    ("texto", "quantos"),
    [
        ("carreira, família e saúde", 3),
        ("leitura, carreira e redes sociais", 3),
        ("família e amigos", 1),  # é o mesmo assunto
        ("jantar com a família e amigos toda semana", 1),
        ("ler livros de carreira e finanças", 1),
    ],
)
def test_lista_de_assuntos_soltos_vira_um_pedido_para_cada(texto, quantos):
    assert len(interpretar(texto, INICIO)) == quantos


@pytest.mark.parametrize(
    "texto",
    ["moto", "IA", "escrever", "ganhar mais", "ser feliz", "mestrado", "abc", "quero ter mais tempo", "paz e foco"],
)
def test_nenhuma_palavra_fica_sem_saida(texto):
    for item in interpretar(texto, INICIO):
        assert item.nome
        assert len(item.ideias) == 0 or all(
            not isinstance(interpretar(ideia, INICIO)[0], NaoEntendido) for ideia in item.ideias
        )


def test_jeitos_de_acompanhar_uma_palavra_que_o_app_nao_conhece():
    assert interpretar("quero uma moto", INICIO)[0].ideias == ("Juntar 5 mil para uma moto", "Uma moto 1x por semana")
    assert interpretar("escrever", INICIO)[0].ideias == ("Escrever todo dia", "Escrever 3x por semana")


@pytest.mark.parametrize("texto", ["123", "quero", "🙂", "melhorar 20%"])
def test_sem_nenhum_assunto_continua_avisando(texto):
    [item] = interpretar(texto, INICIO)

    assert isinstance(item, NaoEntendido)
    assert item.nome == ""
