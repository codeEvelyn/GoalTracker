"""Testes das respostas prontas e da busca que as escolhe."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from app import repositorio, respostas, servicos
from app.busca import Buscador, separar_radicais
from app.modelos import CATEGORIAS, Registro
from tests.conftest import HOJE, LIVROS

PERGUNTAS = json.loads((Path(__file__).parent / "perguntas_de_teste.json").read_text(encoding="utf-8"))


# ---------- Busca ----------


def test_radicais_juntam_palavras_da_mesma_familia():
    assert separar_radicais("Estudo, estudar e ESTUDANDO!") == ["estud", "estud", "estud"]
    assert separar_radicais("Não é a motivação") == ["motiv"]


def test_palavra_rara_vale_mais_do_que_a_comum():
    def texto(titulo):
        return {"titulo": titulo, "variacoes": "", "corpo": ""}

    buscador = Buscador({"a": texto("meta livro"), "b": texto("meta corrida"), "c": texto("meta sono")})

    assert buscador.buscar("meta corrida")[0].id == "b"
    [primeiro, *_] = buscador.buscar("corrida")
    assert primeiro.nota == 1


def test_perguntas_escritas_como_uma_pessoa_escreveria():
    """Mede a qualidade da busca, em vez de exigir perfeição em cada pergunta.

    Se a nota cair depois de uma mudança, a busca piorou. O teste mostra quais
    perguntas ficaram sem a resposta esperada.
    """
    primeiras, erros = 0, []
    for pergunta, certa in PERGUNTAS:
        encontradas = [resposta["id"] for resposta in respostas.responder(pergunta)[0]]
        primeiras += encontradas[:1] == [certa]
        if certa not in encontradas:
            erros.append((pergunta, certa, encontradas))

    assert len(erros) / len(PERGUNTAS) <= 0.05, erros
    assert primeiras / len(PERGUNTAS) >= 0.80


@pytest.mark.parametrize("pergunta", ["", "   ", "???", "qual a capital da França"])
def test_sem_resposta_e_melhor_do_que_resposta_errada(pergunta):
    assert respostas.responder(pergunta) == ([], False)


def test_so_tem_certeza_quando_a_resposta_combina():
    assert respostas.responder("Estou sem ideias de conteúdo")[1] is True
    assert respostas.responder("comprar um carro")[1] is False


def test_quando_tem_certeza_quase_sempre_acerta():
    certezas = [(encontradas[0]["id"], certa) for pergunta, certa in PERGUNTAS
                for encontradas, certeza in [respostas.responder(pergunta)] if certeza]  # fmt: skip
    acertos = sum(primeira == certa for primeira, certa in certezas)

    assert acertos / len(certezas) >= 0.90


@pytest.mark.parametrize(
    ("digitado", "id"),
    [
        ("mot", "motivacao"),  # palavra pela metade
        ("MOTIVAÇÃO ", "motivacao"),  # palavra terminada
        ("não tenho te", "sem-tempo"),
        ("guardar di", "ganho-pouco"),
    ],
)
def test_completa_enquanto_a_pessoa_digita(digitado, id):
    assert respostas.completar(digitado)[0]["id"] == id


def test_pontuacao_no_fim_nao_atrapalha():
    assert respostas.completar("quero guardar?") == respostas.completar("quero guardar ")


@pytest.mark.parametrize("digitado", ["", " ", "x", "não ", "zzz", "?", "🌸"])
def test_nao_sugere_quando_nao_ha_o_que_sugerir(digitado):
    assert respostas.completar(digitado) == []


def test_conteudo_das_respostas():
    for resposta in respostas.ler_respostas().values():
        assert resposta["categoria"] in {"geral", *CATEGORIAS}
        for campo in ("outras", "texto", "hoje", "exemplo", "evite"):
            assert resposta[campo], f"{resposta['id']} está sem {campo}"
        assert len(resposta["passos"]) >= 4
        assert all(passo["titulo"] and passo["como"] for passo in resposta["passos"])
        # Pela própria pergunta, cada resposta tem de ser a primeira.
        assert respostas.responder(resposta["titulo"])[0][0] == resposta


# ---------- De qual meta a pessoa está falando ----------


@pytest.fixture
def resumos(livros):
    def criar(id, slug, nome, categoria, valor):
        meta = replace(livros, id=id, slug=slug, nome=nome, categoria=categoria)
        return servicos.resumir_meta(meta, [Registro(1, HOJE, valor, "manual")], HOJE)

    return [
        criar(1, "livros", "Livros lidos", "leitura", 10),
        criar(2, "insta", "Seguidores no Instagram", "redes", 12),
        criar(3, "tiktok", "Seguidores no TikTok", "redes", 6),
    ]


@pytest.mark.parametrize(
    ("pergunta", "categoria", "origem", "esperada"),
    [
        ("como crescer no instagram", "redes", "", "insta"),  # citada na pergunta
        ("o que postar", "redes", "", "tiktok"),  # a mais atrasada do assunto
        ("o que postar", "redes", "insta", "insta"),  # veio da página de uma do assunto
        ("o que postar", "redes", "livros", "tiktok"),  # a página era de outro assunto
        ("perdi a motivação", "geral", "livros", "livros"),  # assunto geral: vale a página
        ("perdi a motivação", "geral", "", "tiktok"),  # sem página: a que precisa de atenção
        ("como economizar", "dinheiro", "", "tiktok"),  # nenhuma meta desse assunto
    ],
)
def test_adivinhar_a_meta(resumos, pergunta, categoria, origem, esperada):
    assert respostas.escolher_meta(pergunta, categoria, resumos, origem=origem).meta.slug == esperada


@pytest.mark.parametrize("escolhida", ["livros", "insta", "tiktok"])
def test_a_meta_escolhida_vale_mais_do_que_qualquer_palpite(resumos, escolhida):
    """Já foi um bug: ao trocar a meta no seletor, ele voltava para a de antes."""
    encontrada = respostas.escolher_meta(
        "como crescer no instagram", "redes", resumos, escolhida=escolhida, origem="insta"
    )
    assert encontrada.meta.slug == escolhida


def test_escolha_que_nao_existe_e_ignorada(resumos):
    assert respostas.escolher_meta("oi", "geral", resumos, escolhida="nada") is not None


def test_escolher_meta_sem_metas():
    assert respostas.escolher_meta("oi", "geral", []) is None


# ---------- Na página ----------


def test_pagina_comeca_limpa(cliente):
    pagina = cliente.get("/ajudante").text

    assert "Pergunta para a ajudante" in pagina
    assert "Como ler mais livros?" not in pagina


def test_sugestoes_em_json(cliente):
    resposta = cliente.get("/ajudante/sugestoes", params={"texto": "ler ma"})

    assert resposta.json()[0] == {"titulo": "Como ler mais livros?", "assunto": "Leitura"}


def test_guia_completo_com_a_analise_da_meta(cliente):
    pagina = cliente.get("/ajudante", params={"pergunta": "quero ler mais"}).text

    for trecho in ("Se hoje só der 10 minutos", "Passo a passo", "Por exemplo", "O que evitar"):
        assert trecho in pagina
    assert "Você está 12 livros atrás do plano" in pagina  # nenhum lido em 2 de julho


def test_por_um_passo_no_plano_volta_para_o_mesmo_guia(cliente, conexao, livros):
    titulo = "Ler 10 páginas por dia nesta semana"
    resposta = cliente.post(
        "/metas/livros/acoes", data={"titulo": titulo, "pergunta": "quero ler mais"}
    )

    assert resposta.url.path == "/ajudante"
    assert resposta.url.params["pergunta"] == "quero ler mais"
    assert "No plano" in resposta.text
    assert [acao.titulo for acao in repositorio.listar_acoes(conexao, livros.id)] == [titulo]


def test_por_todos_os_passos_no_plano(cliente, conexao, livros):
    dados = {"resposta": "ler-mais", "meta": "livros", "pergunta": "quero ler mais"}
    pagina = cliente.post("/ajudante/plano", data=dados).text

    passos = [passo["titulo"] for passo in respostas.ler_respostas()["ler-mais"]["passos"]]
    assert {acao.titulo for acao in repositorio.listar_acoes(conexao, livros.id)} == set(passos)
    assert "Pôr tudo no plano" not in pagina  # não sobrou nenhum


def test_por_no_plano_recusa_o_que_nao_existe(cliente):
    dados = {"resposta": "nada", "meta": "livros", "pergunta": "oi"}

    assert cliente.post("/ajudante/plano", data=dados).status_code == 404


def test_trocar_a_meta_na_pagina(cliente, conexao):
    repositorio.criar_meta(
        conexao, {**LIVROS, "slug": "poupanca", "nome": "Poupança", "categoria": "dinheiro"}
    )
    parametros = {"pergunta": "Como guardar dinheiro ganhando pouco?", "meta": "livros"}

    pagina = cliente.get("/ajudante", params=parametros).text

    assert '<option value="livros" selected>' in pagina


def test_na_duvida_oferece_opcoes_em_vez_de_um_guia(cliente):
    pagina = cliente.get("/ajudante", params={"pergunta": "comprar um carro"}).text

    assert "Você quis dizer" in pagina
    assert "Passo a passo" not in pagina


def test_pergunta_sem_resposta(cliente):
    resposta = cliente.get("/ajudante", params={"pergunta": "qual a capital da França"})

    assert "Ainda não tenho um guia sobre isso" in resposta.text


def test_sem_metas_a_ajudante_ainda_responde(cliente, conexao):
    conexao.execute("DELETE FROM metas")
    resposta = cliente.get("/ajudante", params={"pergunta": "perdi a motivação"})

    assert resposta.status_code == 200
    assert "Motivação sobe e desce" in resposta.text
    assert "No seu caso" not in resposta.text


def test_com_a_ia_desligada_nada_e_enviado(cliente, monkeypatch):
    def nao_deveria_rodar(*args):
        raise AssertionError("a IA foi chamada")

    monkeypatch.setattr("app.ajudante.perguntar", nao_deveria_rodar)

    assert cliente.post("/ajudante", data={"pergunta": "oi"}).status_code == 404
