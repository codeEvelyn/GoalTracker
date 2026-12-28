"""Testes das páginas: o que a pessoa vê e o que acontece ao enviar formulários."""

import re

import pytest
from fastapi.testclient import TestClient

from app import repositorio


def test_visao_geral_mostra_a_meta_com_link(cliente):
    resposta = cliente.get("/")

    assert resposta.status_code == 200
    assert "Livros lidos" in resposta.text
    assert "/metas/livros" in resposta.text


@pytest.mark.parametrize("ver", ["tabela", "galeria", "quadro"])
def test_cada_visualizacao_mostra_as_metas(cliente, ver):
    assert "/metas/livros" in cliente.get(f"/?ver={ver}").text


def test_visao_geral_sem_metas_convida_a_criar(cliente, conexao):
    conexao.execute("DELETE FROM metas")

    assert "O que você quer para 2027?" in cliente.get("/").text


# ---------- Definir metas ----------

CORRIDA = {
    "nome": "Correr na praia",
    "categoria": "saude",
    "unidade": "km",
    "valor_inicial": "0",
    "alvo": "300",
    "data_inicio": "2027-01-01",
    "prazo": "2027-12-31",
    "passos": "Comprar um tênis\n\n  Escolher uma prova  ",
}


def test_modelo_preenche_o_formulario(cliente):
    resposta = cliente.get("/metas/nova", params={"modelo": "Livros lidos"})

    assert 'value="Livros lidos"' in resposta.text
    assert "Montar a fila dos próximos 5 livros" in resposta.text


def test_criar_meta_com_os_primeiros_passos(cliente, conexao):
    resposta = cliente.post("/metas", data=CORRIDA)

    assert resposta.url.path == "/metas/correr-na-praia"
    meta = repositorio.buscar_meta(conexao, "correr-na-praia")
    titulos = [acao.titulo for acao in repositorio.listar_acoes(conexao, meta.id)]
    assert titulos == ["Comprar um tênis", "Escolher uma prova"]


def test_meta_invalida_mostra_o_erro_e_mantem_o_que_foi_digitado(cliente, conexao):
    resposta = cliente.post("/metas", data={**CORRIDA, "alvo": "0"})

    assert resposta.status_code == 400
    assert "O alvo deve ser maior" in resposta.text
    assert 'value="Correr na praia"' in resposta.text
    assert len(repositorio.listar_metas(conexao)) == 1


def test_editar_e_excluir_meta(cliente, conexao):
    cliente.post("/metas/livros/editar", data={**CORRIDA, "nome": "Leituras", "alvo": "12"})
    assert repositorio.buscar_meta(conexao, "livros").alvo == 12

    assert cliente.post("/metas/livros/excluir").url.path == "/"
    assert repositorio.listar_metas(conexao) == []


@pytest.mark.parametrize(
    ("alvo", "texto"), [("24", "1 a cada 7 dias"), ("0", "O alvo deve ser maior")]
)
def test_previa_do_ritmo(cliente, alvo, texto):
    parametros = {"alvo": alvo, "data_inicio": "2027-01-01", "prazo": "2027-12-31", "unidade": "livros"}

    assert texto in cliente.get("/metas/previa", params=parametros).text


# ---------- Página da meta ----------


def test_meta_que_nao_existe_devolve_404(cliente):
    assert cliente.get("/metas/nada").status_code == 404


def test_registrar_somando_atualiza_a_pagina(cliente):
    dados = {"valor": "5", "dia": "2027-07-01", "modo": "somar"}
    cliente.post("/metas/livros/registros", data=dados)
    resposta = cliente.post("/metas/livros/registros", data={**dados, "dia": "2027-07-02"})

    assert resposta.status_code == 200  # o cliente segue o redirecionamento
    assert "1 a cada 13 dias" in resposta.text  # 10 de 24 livros em 2 de julho


def test_registrar_no_futuro_mostra_o_erro_e_nao_grava(cliente, conexao, livros):
    resposta = cliente.post(
        "/metas/livros/registros", data={"valor": "5", "dia": "2027-07-03", "modo": "total"}
    )

    assert resposta.status_code == 400
    assert "não pode ser no futuro" in resposta.text
    assert repositorio.listar_registros(conexao, livros.id) == []


@pytest.mark.parametrize("valor", ["-1", "abc", "nan", "inf"])
def test_registrar_recusa_valor_invalido(cliente, valor):
    dados = {"valor": valor, "dia": "2027-07-01", "modo": "total"}

    assert cliente.post("/metas/livros/registros", data=dados).status_code == 422


def test_numero_gigante_nao_quebra_o_app(cliente, conexao, livros):
    """Dois números enormes somados viravam "infinito", e toda tela passava a dar erro."""
    dados = {"dia": "2027-07-01", "modo": "somar"}
    cliente.post("/metas/livros/registros", data={**dados, "valor": "900000000000"})

    for valor in ["900000000000", "1e308"]:
        resposta = cliente.post("/metas/livros/registros", data={**dados, "valor": valor})
        assert "grande demais" in resposta.text

    assert [registro.valor for registro in repositorio.listar_registros(conexao, livros.id)] == [900000000000]
    assert cliente.get("/").status_code == 200
    assert "grande demais" in cliente.post("/metas", data={**CORRIDA, "alvo": "1e308"}).text


def test_excluir_registro(cliente, conexao, livros):
    cliente.post("/metas/livros/registros", data={"valor": "5", "dia": "2027-07-01", "modo": "total"})
    [registro] = repositorio.listar_registros(conexao, livros.id)

    cliente.post(f"/metas/livros/registros/{registro.id}/excluir")

    assert repositorio.listar_registros(conexao, livros.id) == []


def test_criar_concluir_e_excluir_acao(cliente, conexao, livros):
    cliente.post("/metas/livros/acoes", data={"titulo": " Montar a fila ", "prazo": ""})
    [acao] = repositorio.listar_acoes(conexao, livros.id)
    assert (acao.titulo, acao.prazo, acao.feita) == ("Montar a fila", None, False)

    cliente.post(f"/metas/livros/acoes/{acao.id}/alternar")
    assert repositorio.listar_acoes(conexao, livros.id)[0].feita

    cliente.post(f"/metas/livros/acoes/{acao.id}/excluir")
    assert repositorio.listar_acoes(conexao, livros.id) == []


def test_acao_em_branco_mostra_o_erro(cliente):
    resposta = cliente.post("/metas/livros/acoes", data={"titulo": "   "})

    assert resposta.status_code == 400
    assert "Escreva o que precisa ser feito" in resposta.text


def test_texto_digitado_nao_vira_html(cliente):
    resposta = cliente.post("/metas/livros/acoes", data={"titulo": "<script>oi</script>"})

    assert "<script>oi" not in resposta.text


def test_marcar_habito_na_semana(cliente):
    resposta = cliente.post("/semana/checks", data={"habito_id": "1", "dia": "2027-07-01"})

    assert resposta.status_code == 200
    assert "1 de 2" in resposta.text


@pytest.mark.parametrize(
    ("habito_id", "dia", "status"), [("1", "2027-07-03", 400), ("99", "2027-07-01", 404)]
)
def test_check_recusa_dia_futuro_e_habito_que_nao_existe(cliente, habito_id, dia, status):
    resposta = cliente.post("/semana/checks", data={"habito_id": habito_id, "dia": dia})

    assert resposta.status_code == status


def test_criar_e_excluir_habito(cliente, conexao):
    cliente.post("/semana/habitos", data={"nome": "Ler", "vezes_por_semana": "5"})
    pilates, ler = repositorio.listar_habitos(conexao)
    assert (ler.nome, ler.vezes_por_semana) == ("Ler", 5)

    cliente.post(f"/semana/habitos/{pilates.id}/excluir")
    assert repositorio.listar_habitos(conexao) == [ler]


# ---------- Voltar para o lugar certo ----------


@pytest.mark.parametrize("ver", ["tabela", "galeria", "quadro"])
def test_marcar_na_visao_geral_mantem_a_visualizacao(cliente, conexao, livros, ver):
    repositorio.criar_acao(conexao, livros.id, "Montar a fila")
    [acao] = repositorio.listar_acoes(conexao, livros.id)

    da_acao = cliente.post(f"/metas/livros/acoes/{acao.id}/alternar", data={"ver": ver})
    do_habito = cliente.post("/semana/checks", data={"habito_id": 1, "dia": "2027-07-02", "ver": ver})

    assert da_acao.url.params["ver"] == do_habito.url.params["ver"] == ver


def test_por_ideia_no_plano_mantem_a_rodada(cliente):
    resposta = cliente.post("/metas/livros/acoes", data={"titulo": "Ideia", "rodada": "2"})

    assert resposta.url.params["rodada"] == "2"


def test_erro_ao_registrar_mantem_o_que_foi_digitado(cliente, conexao, livros):
    cliente.post("/metas/livros/registros", data={"valor": "5", "dia": "2027-07-01", "modo": "total"})
    pagina = cliente.post(
        "/metas/livros/registros", data={"valor": "2.5", "dia": "2027-04-01", "modo": "somar"}
    ).text

    assert 'name="valor" value="2.5"' in pagina
    assert 'name="dia" value="2027-04-01"' in pagina


def test_editar_mostra_numeros_inteiros_sem_ponto(cliente):
    assert 'name="alvo" value="24"' in cliente.get("/metas/livros/editar").text


@pytest.mark.parametrize("formulario", ["registros", "acoes"])
def test_abrir_o_endereco_de_um_formulario_leva_a_meta(cliente, formulario):
    assert cliente.get(f"/metas/livros/{formulario}").url.path == "/metas/livros"


# ---------- Erros ----------


@pytest.mark.parametrize(
    ("endereco", "status"),
    [
        ("/nada", 404),
        ("/metas/nada", 404),
        ("/?ver=nada", 422),
        ("/semana?dia=abc", 422),
        ("/semana?dia=0001-01-01", 422),  # já derrubou o servidor
        ("/semana?dia=9999-12-31", 422),
    ],
)
def test_erros_mostram_uma_pagina_e_nao_json(cliente, endereco, status):
    resposta = cliente.get(endereco)

    assert resposta.status_code == status
    assert "Ir para a visão geral" in resposta.text


def test_navegador_confere_se_o_estilo_mudou(cliente):
    assert cliente.get("/static/estilo.css").headers["Cache-Control"] == "no-cache"


# ---------- Segurança ----------


@pytest.mark.parametrize(
    ("origem", "status"), [("http://127.0.0.1", 200), ("https://outro-site.com", 403), ("null", 403)]
)
def test_formulario_de_outro_site_e_recusado(cliente, origem, status):
    resposta = cliente.post("/ajudante/apagar", headers={"Origin": origem})

    assert resposta.status_code == status


def test_radar_sem_chave_explica_como_ligar(cliente, monkeypatch):
    monkeypatch.setattr("app.rotas.radar.CHAVE_DO_YOUTUBE", "")

    assert "Como ligar o radar" in cliente.get("/metas/livros/radar?nicho=python").text


# ---------- Aparência ----------


def test_links_tem_a_cor_do_painel_mesmo_sem_classe(cliente):
    """Já aconteceu de um link novo aparecer com o azul padrão do navegador."""
    css = cliente.get("/static/estilo.css").text

    assert re.search(r"^a \{ color: inherit;", css, re.MULTILINE)


def test_galeria_explica_a_falta_do_grafico(cliente, conexao, livros):
    assert "Ainda sem gráfico" in cliente.get("/?ver=galeria").text

    dados = {"valor": "5", "dia": "2027-07-01", "modo": "total"}
    cliente.post("/metas/livros/registros", data=dados)
    assert "Ainda sem gráfico" not in cliente.get("/?ver=galeria").text


def test_check_sem_habitos_nao_fala_em_editar(cliente, conexao):
    assert "Editar hábitos" in cliente.get("/semana").text

    conexao.execute("DELETE FROM habitos")
    assert "Novo hábito" in cliente.get("/semana").text
    assert "Editar hábitos" not in cliente.get("/semana").text


# ---------- Entradas que já derrubaram o app ----------


@pytest.mark.parametrize(
    ("campos", "aviso"),
    [
        ({"prazo": "9999-12-31"}, "Confira o ano da data: 9999"),
        ({"data_inicio": "0207-01-01"}, "Confira o ano da data: 0207"),
        ({"alvo": "0.0000001"}, "perto demais do valor inicial"),
    ],
)
def test_meta_que_nenhuma_tela_conseguiria_mostrar_e_recusada(cliente, conexao, campos, aviso):
    resposta = cliente.post("/metas", data={**CORRIDA, **campos})

    assert resposta.status_code == 400
    assert aviso in resposta.text
    assert repositorio.buscar_meta(conexao, "correr-na-praia") is None


def test_registro_com_o_ano_digitado_errado_e_recusado(cliente, conexao, livros):
    resposta = cliente.post(
        "/metas/livros/registros", data={"valor": "3", "dia": "0207-07-01", "modo": "total"}
    )

    assert "Confira o ano da data: 0207" in resposta.text
    assert repositorio.listar_registros(conexao, livros.id) == []


@pytest.mark.parametrize(
    "endereco", ["/semana/habitos/{}/excluir", "/metas/livros/acoes/{}/alternar", "/metas/livros/registros/{}/excluir"]
)
def test_numero_gigante_no_endereco_nao_derruba_o_app(cliente, endereco):
    assert cliente.post(endereco.format(2**63)).status_code == 422


def test_erro_inesperado_mostra_uma_pagina(cliente, monkeypatch):
    def quebrar(conexao):
        raise RuntimeError("detalhe interno")

    monkeypatch.setattr(repositorio, "listar_metas", quebrar)
    resposta = TestClient(cliente.app, base_url="http://127.0.0.1", raise_server_exceptions=False).get("/")

    assert resposta.status_code == 500
    assert "Algo deu errado por aqui" in resposta.text
    assert "detalhe interno" not in resposta.text


def test_so_responde_pelo_endereco_do_proprio_computador(cliente):
    assert cliente.get("/", headers={"Host": "localhost:8000"}).status_code == 200
    assert cliente.get("/", headers={"Host": "site-malicioso.com"}).status_code == 400
