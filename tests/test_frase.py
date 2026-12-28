"""Testes de criar escrevendo: a prévia, o que é gravado e o desfazer."""

from datetime import date

import pytest

from app import repositorio

FRASE = "juntar 6 mil até outubro e treinar 3x por semana"


def nomes(conexao):
    metas = [meta.nome for meta in repositorio.listar_metas(conexao)]
    return metas, [habito.nome for habito in repositorio.listar_habitos(conexao)]


def criar(cliente, texto):
    return cliente.post("/frase", data={"texto": texto})


def etiquetas(resposta) -> list[str]:
    return resposta.url.params.get_list("criado")


def test_previa_mostra_o_que_entendeu_sem_criar_nada(cliente, conexao):
    dinheiro, treino = cliente.get("/frase/previa", params={"texto": FRASE}).json()

    assert dinheiro["nome"] == "Dinheiro guardado"
    assert dinheiro["detalhe"] == "R$ 6.000 até 31 out 2027 · R$ 348 por semana"
    assert treino["detalhe"] == "Hábito, 3x por semana"
    assert nomes(conexao) == (["Livros lidos"], ["Pilates"])


def test_previa_marca_a_sugestao_e_a_duvida(cliente):
    sugestao, duvida = cliente.get("/frase/previa", params={"texto": "estudar, ser feliz"}).json()

    assert sugestao["sugerido"] is True
    assert duvida == {"entendi": False, "texto": "ser feliz", "dica": duvida["dica"], "ideias": duvida["ideias"], "nome": "Ser feliz"}


def test_previa_avisa_se_ja_existe_uma_meta_igual(cliente):
    [livros] = cliente.get("/frase/previa", params={"texto": "ler 10 livros"}).json()

    assert "já tem uma meta com esse nome" in livros["observacao"]


def test_criar_tudo_de_uma_vez_e_mostrar(cliente, conexao):
    resposta = criar(cliente, FRASE)

    assert resposta.url.path == "/"
    assert "Pronto, está criado" in resposta.text
    assert "/metas/dinheiro-guardado/editar" in resposta.text
    meta = repositorio.buscar_meta(conexao, "dinheiro-guardado")
    assert (meta.alvo, meta.prazo, meta.data_inicio) == (6000, date(2027, 10, 31), date(2027, 7, 2))
    passos = [acao.titulo for acao in repositorio.listar_acoes(conexao, meta.id)]
    assert passos == ["Listar os gastos fixos do mês", "Separar o valor no dia em que receber"]
    assert nomes(conexao)[1] == ["Pilates", "Treinar"]


@pytest.mark.parametrize(
    ("texto", "marcado"),
    [("quero economizar", True), ("economizar 100", False), ("meditar", True), ("meditar 2x por semana", False)],
)
def test_sugestao_continua_marcada_depois_de_criar(cliente, texto, marcado):
    assert ("Sugestão" in criar(cliente, texto).text) is marcado


def test_cria_o_que_entendeu_e_conta_o_que_faltou(cliente, conexao):
    resposta = criar(cliente, "estudar 100 horas, ser <b>feliz</b>")

    assert "Horas de estudo" in nomes(conexao)[0]
    assert "Falta completar" in resposta.text
    assert "“ser &lt;b&gt;feliz&lt;/b&gt;”</a>" in resposta.text


def test_completar_o_que_faltou_mostra_as_opcoes_sem_criar(cliente, conexao):
    antes = nomes(conexao)

    pagina = cliente.get("/frase", params={"texto": "moto <b>azul</b>"}).text

    assert ">moto &lt;b&gt;azul&lt;/b&gt;</textarea>" in pagina
    assert "Definir com detalhes" in pagina
    assert nomes(conexao) == antes


@pytest.mark.parametrize("texto", ["", "123", "melhorar 20%"])
def test_sem_entender_nada_oferece_os_modelos_e_guarda_o_texto(cliente, conexao, texto):
    resposta = criar(cliente, texto)

    assert resposta.status_code == 400
    assert '<details id="modelos" open>' in resposta.text
    assert f">{texto}</textarea>" in resposta.text
    assert nomes(conexao) == (["Livros lidos"], ["Pilates"])


def test_definir_com_detalhes_abre_o_formulario_com_o_nome(cliente):
    pagina = cliente.get("/metas/nova", params={"nome": 'Moto "azul"'}).text

    assert 'name="nome" value="Moto &#34;azul&#34;"' in pagina
    assert 'name="unidade" value="vezes"' in pagina


def test_so_o_assunto_oferece_ideias_sem_criar_nada(cliente, conexao):
    antes = repositorio.listar_metas(conexao)

    resposta = cliente.post("/frase", data={"texto": "carreira"})

    assert resposta.status_code == 200
    assert "Não entendi" not in resposta.text
    assert 'data-ideia="Enviar 60 candidaturas"' in resposta.text
    assert ">carreira</textarea>" in resposta.text  # o texto continua na caixa
    assert repositorio.listar_metas(conexao) == antes


def test_ideias_tambem_aparecem_na_previa(cliente):
    [livros, carreira] = cliente.get("/frase/previa", params={"texto": "leitura e carreira"}).json()

    assert livros["entendi"]
    assert "Enviar 60 candidaturas" in carreira["ideias"]


def test_abrir_de_novo_o_endereco_do_erro(cliente):
    assert cliente.get("/frase").url.path == "/metas/nova"


# ---------- Desfazer ----------


def test_desfazer_tudo(cliente, conexao):
    criado = etiquetas(criar(cliente, FRASE))

    resposta = cliente.post("/frase/desfazer", data={"criado": criado})

    assert "Desfeito" in resposta.text
    assert nomes(conexao) == (["Livros lidos"], ["Pilates"])


def test_desfazer_so_um_continua_mostrando_o_outro(cliente, conexao):
    criado = etiquetas(criar(cliente, FRASE))

    resposta = cliente.post("/frase/desfazer", data={"criado": criado, "so": criado[0]})

    assert etiquetas(resposta) == criado[1:]
    assert nomes(conexao) == (["Livros lidos"], ["Pilates", "Treinar"])


def test_desfazer_nao_apaga_o_que_ja_tem_progresso(cliente, conexao):
    """Um endereço antigo, no histórico do navegador, não pode apagar dados de verdade."""
    criado = etiquetas(criar(cliente, FRASE))
    meta = repositorio.buscar_meta(conexao, "dinheiro-guardado")
    repositorio.salvar_registro(conexao, meta.id, date(2027, 7, 2), 100)
    treinar = repositorio.listar_habitos(conexao)[-1]
    repositorio.alternar_check(conexao, treinar.id, date(2027, 7, 2))

    resposta = cliente.post("/frase/desfazer", data={"criado": criado})

    assert "“Dinheiro guardado” continua aqui" in resposta.text
    assert nomes(conexao) == (["Livros lidos", "Dinheiro guardado"], ["Pilates", "Treinar"])


def test_habito_que_ja_existia_muda_e_volta(cliente, conexao):
    def vezes():
        return repositorio.listar_habitos(conexao)[0].vezes_por_semana

    resposta = criar(cliente, "pilates 4x por semana")
    assert vezes() == 4
    assert "antes eram 2x" in resposta.text

    cliente.post("/frase/desfazer", data={"criado": etiquetas(resposta)})
    assert vezes() == 2


def test_sugestao_nao_muda_um_habito_que_a_pessoa_ja_definiu(cliente, conexao):
    repositorio.salvar_habito(conexao, "Meditar", 2)

    resposta = criar(cliente, "meditar")

    assert repositorio.listar_habitos(conexao)[-1].vezes_por_semana == 2
    assert "já existia" in resposta.text


@pytest.mark.parametrize("etiqueta", ["", "meta:nada", "habito:99:0", "habito:x:y", "outra:livros", "meta"])
def test_etiqueta_inventada_e_ignorada(cliente, conexao, etiqueta):
    cliente.post("/frase/desfazer", data={"criado": [etiqueta]})

    assert cliente.get("/", params={"criado": etiqueta}).status_code == 200
    assert nomes(conexao) == (["Livros lidos"], ["Pilates"])


# ---------- Telas ----------


def test_so_com_habitos_a_visao_geral_mostra_o_dia(cliente, conexao):
    conexao.execute("DELETE FROM metas")

    pagina = cliente.get("/").text

    assert "O que você quer para 2027?" in pagina
    assert "Pilates" in pagina
    assert "Próximos passos" not in pagina


def test_nova_meta_comeca_limpa(cliente):
    pagina = cliente.get("/metas/nova").text

    assert "data-entende" in pagina
    assert '<details id="modelos" >' in pagina
    assert "Seguidores no TikTok" in pagina
