"""Testes da ajudante de IA, sem chamar a API de verdade.

A biblioteca da Anthropic é usada normalmente, mas a internet é trocada por uma
função que devolve uma resposta pronta. Assim, o teste confere também o pedido
que seria enviado.
"""

import json
from datetime import date

import anthropic
import httpx2
import pytest

from app import ajudante, config, repositorio, servicos
from app.modelos import Mensagem

HOJE = date(2027, 7, 2)
RESPOSTA = {
    "texto": "Comece por um livro curto.",
    "sugestoes": [
        {"meta": "livros", "titulo": "Ler um conto", "porque": "É rápido.", "prazo": "2027-07-10"},
        {"meta": "livros", "titulo": "Ler outro", "porque": "Embala.", "prazo": "2020-01-01"},
        {"meta": "inventada", "titulo": "Correr", "porque": "Faz bem.", "prazo": None},
    ],
}


def criar_cliente(responder) -> anthropic.Anthropic:
    return anthropic.Anthropic(
        api_key="chave-de-teste",
        max_retries=0,
        http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(responder)),
    )


def resposta_da_api(texto: str, stop_reason: str = "end_turn") -> httpx2.Response:
    return httpx2.Response(
        200,
        json={
            "id": "msg_teste",
            "type": "message",
            "role": "assistant",
            "model": "claude-opus-5-6",
            "content": [{"type": "text", "text": texto}] if texto else [],
            "stop_reason": stop_reason,
            "stop_sequence": None,
            "usage": {"input_tokens": 10, "output_tokens": 10},
        },
    )


def test_pedido_leva_o_historico_e_os_numeros():
    pedidos = []

    def responder(pedido):
        pedidos.append(json.loads(pedido.content))
        return resposta_da_api(json.dumps(RESPOSTA))

    anteriores = [Mensagem(1, "pessoa", "Oi"), Mensagem(2, "ajudante", "Olá!")]
    resposta = ajudante.perguntar("E agora?", '{"hoje": "x"}', anteriores, criar_cliente(responder))

    assert resposta.texto == "Comece por um livro curto."
    [pedido] = pedidos
    assert [m["role"] for m in pedido["messages"]] == ["user", "assistant", "user"]
    assert '{"hoje": "x"}' in pedido["messages"][-1]["content"]
    assert pedido["messages"][-1]["content"].endswith("E agora?")
    assert pedido["output_config"]["format"]["type"] == "json_schema"


@pytest.mark.parametrize(
    ("resposta", "mensagem"),
    [
        (httpx2.Response(401, json={"error": {"message": "x"}}), "não foi aceita"),
        (httpx2.Response(429, json={"error": {"message": "x"}}), "Espere um minuto"),
        (httpx2.Response(500, json={"error": {"message": "x"}}), "erro \\(500\\)"),
        (resposta_da_api("", "refusal"), "outro jeito"),
        (resposta_da_api("", "schema_enforcement_failed"), "incompleta"),
        (resposta_da_api('{"texto": "cort', "max_tokens"), "incompleta"),
    ],
)
def test_falhas_viram_mensagens_claras(resposta, mensagem):
    with pytest.raises(ajudante.ErroDaAjudante, match=mensagem):
        ajudante.perguntar("Oi", "{}", [], criar_cliente(lambda pedido: resposta))


def test_sem_internet():
    def cair(pedido):
        raise httpx2.ConnectError("sem rede")

    with pytest.raises(ajudante.ErroDaAjudante, match="internet"):
        ajudante.perguntar("Oi", "{}", [], criar_cliente(cair))


def test_contexto_traz_os_numeros_ja_calculados(livros):
    resumo = servicos.resumir_meta(livros, [], HOJE)
    contexto = json.loads(ajudante.montar_contexto([(resumo, [], [])], [], HOJE))

    [meta] = contexto["metas"]
    assert (meta["id"], meta["esperado_hoje"], meta["situacao"]) == ("livros", "50%", "Atrasada")


def test_sugestoes_sem_sentido_sao_descartadas(livros):
    resumo = servicos.resumir_meta(livros, [], HOJE)
    sugestoes = ajudante.conferir_sugestoes(ajudante.Resposta(**RESPOSTA), [resumo], HOJE)

    assert [(s["titulo"], s["prazo"]) for s in sugestoes] == [
        ("Ler um conto", date(2027, 7, 10)),
        ("Ler outro", None),  # o prazo já tinha passado
    ]  # a da meta inventada ficou de fora


# ---------- Na página ----------


@pytest.fixture
def ia_ligada(monkeypatch):
    monkeypatch.setattr(config, "AJUDANTE_COM_IA", True)


@pytest.fixture
def ia_pronta(monkeypatch, ia_ligada):
    monkeypatch.setattr(ajudante, "perguntar", lambda *args: ajudante.Resposta(**RESPOSTA))


def test_sugestao_so_entra_no_plano_se_a_pessoa_aceitar(cliente, conexao, livros, ia_pronta):
    resposta = cliente.post("/ajudante", data={"pergunta": "O que eu faço?"})

    assert "Comece por um livro curto." in resposta.text
    assert repositorio.listar_acoes(conexao, livros.id) == []

    aceita, dispensada = repositorio.listar_sugestoes(conexao)
    cliente.post(f"/ajudante/sugestoes/{aceita.id}", data={"decisao": "aceita"})
    cliente.post(f"/ajudante/sugestoes/{dispensada.id}", data={"decisao": "dispensada"})

    [acao] = repositorio.listar_acoes(conexao, livros.id)
    assert (acao.titulo, acao.prazo) == ("Ler um conto", date(2027, 7, 10))
    assert [s.situacao for s in repositorio.listar_sugestoes(conexao)] == ["aceita", "dispensada"]


def test_se_a_ia_falhar_a_pergunta_nao_se_perde(cliente, conexao, monkeypatch, ia_ligada):
    def falhar(*args):
        raise ajudante.ErroDaAjudante("Não consegui falar com a API.")

    monkeypatch.setattr(ajudante, "perguntar", falhar)
    resposta = cliente.post("/ajudante", data={"pergunta": "Pergunta comprida"})

    assert resposta.status_code == 400
    assert "Não consegui falar com a API." in resposta.text
    assert "Pergunta comprida</textarea>" in resposta.text
    assert repositorio.listar_mensagens(conexao) == []


def test_apagar_conversa_mantem_o_plano(cliente, conexao, livros, ia_pronta):
    cliente.post("/ajudante", data={"pergunta": "Oi"})
    [primeira, _] = repositorio.listar_sugestoes(conexao)
    cliente.post(f"/ajudante/sugestoes/{primeira.id}", data={"decisao": "aceita"})

    cliente.post("/ajudante/apagar")

    assert repositorio.listar_mensagens(conexao) == []
    assert repositorio.listar_sugestoes(conexao) == []
    assert len(repositorio.listar_acoes(conexao, livros.id)) == 1
