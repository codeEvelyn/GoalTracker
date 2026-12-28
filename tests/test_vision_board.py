"""Testes do vision board: enviar, ver, editar e excluir fotos."""

import httpx2
import pytest

from app import fotos, fotos_da_web, repositorio
from app.rotas import vision_board

# Só o começo do arquivo importa: é por ele que o app reconhece o formato.
PNG = b"\x89PNG\r\n\x1a\n" + b"resto da foto"
COMECOS = {
    "jpg": b"\xff\xd8\xff\xe0",
    "png": PNG,
    "gif": b"GIF89a",
    "webp": b"RIFF\x00\x00\x00\x00WEBP",
    "avif": b"\x00\x00\x00\x20ftypavif",
}


def enviar(cliente, *arquivos):
    return cliente.post("/vision-board", files=[("arquivos", arquivo) for arquivo in arquivos])


@pytest.fixture
def foto(cliente, conexao):
    enviar(cliente, ("praia.png", PNG))
    return repositorio.listar_fotos(conexao)[0]


# ---------- Enviar ----------


@pytest.mark.parametrize("formato", COMECOS)
def test_reconhece_o_formato_pelo_conteudo(formato):
    assert fotos.descobrir_formato(COMECOS[formato]) == formato


@pytest.mark.parametrize("conteudo", [b"", b"texto", b"<svg onload='alert(1)'/>", b"%PDF-1.7", b"RIFF1234WAVE"])
def test_recusa_o_que_nao_e_foto(tmp_path, conteudo):
    assert fotos.guardar(tmp_path, conteudo) is None
    assert list(tmp_path.iterdir()) == []


def test_foto_enviada_aparece_e_abre(cliente, foto, pasta_de_fotos):
    assert (pasta_de_fotos / foto.arquivo).read_bytes() == PNG
    assert foto.arquivo in cliente.get("/vision-board").text

    resposta = cliente.get(f"/vision-board/arquivos/{foto.arquivo}")
    assert resposta.content == PNG
    assert resposta.headers["content-type"] == "image/png"


def test_varias_fotos_de_uma_vez_e_a_mais_nova_vem_primeiro(cliente, conexao):
    enviar(cliente, ("a.png", PNG), ("b.jpg", COMECOS["jpg"]))

    assert [f.arquivo[-3:] for f in repositorio.listar_fotos(conexao)] == ["jpg", "png"]


def test_arquivo_ruim_nao_impede_os_outros(cliente, conexao):
    resposta = enviar(cliente, ("<b>nota</b>.txt", b"texto"), ("praia.png", PNG))

    assert len(repositorio.listar_fotos(conexao)) == 1
    assert "Não deu para adicionar “&lt;b&gt;nota&lt;/b&gt;.txt”" in resposta.text


def test_foto_grande_demais_e_recusada(cliente, conexao, monkeypatch):
    monkeypatch.setattr(fotos, "TAMANHO_MAXIMO", len(PNG) - 1)

    assert "Não deu para adicionar “praia.png”" in enviar(cliente, ("praia.png", PNG)).text
    assert repositorio.listar_fotos(conexao) == []


def test_enviar_sem_escolher_nada_so_volta_para_a_pagina(cliente, conexao):
    resposta = cliente.post("/vision-board")

    assert resposta.status_code == 200
    assert repositorio.listar_fotos(conexao) == []


def test_so_abre_arquivos_que_estao_no_banco(cliente, foto, pasta_de_fotos):
    (pasta_de_fotos / "segredo.png").write_bytes(PNG)

    assert cliente.get("/vision-board/arquivos/segredo.png").status_code == 404
    assert cliente.get("/vision-board/arquivos/..%2F..%2Fexemplo.db").status_code == 404


def test_foto_apagada_da_pasta_da_404_e_a_pagina_continua_abrindo(cliente, foto, pasta_de_fotos):
    (pasta_de_fotos / foto.arquivo).unlink()

    assert cliente.get(f"/vision-board/arquivos/{foto.arquivo}").status_code == 404
    assert cliente.get("/vision-board").status_code == 200


@pytest.mark.parametrize(
    ("texto", "medidas"),
    [("1600x1000", (1600, 1000)), ("", None), ("0x10", None), ("10x", None), ("999999x1", None), ("axb", None)],
)
def test_ler_medidas(texto, medidas):
    assert vision_board.ler_medidas(texto) == medidas


def test_cada_foto_guarda_a_sua_medida(cliente, conexao):
    arquivos = [("arquivos", ("a.png", PNG)), ("arquivos", ("b.png", PNG)), ("arquivos", ("c.png", PNG))]
    cliente.post("/vision-board", files=arquivos, data={"medidas": "1000x2000,,9000x1000"})

    # A primeira tem a proporção certa, a segunda não foi medida e a terceira passa do limite.
    assert [f.proporcao for f in reversed(repositorio.listar_fotos(conexao))] == [0.5, 1, 2.2]


# ---------- Buscar na web ----------


def item(id: int, autor: str = "Ana") -> dict:
    return {
        "id": id,
        "tags": "praia, mar",
        "user": autor,
        "pageURL": f"https://pixabay.com/photos/{id}/",
        "webformatURL": f"https://pixabay.com/get/{id}_640.jpg",
        "largeImageURL": f"https://pixabay.com/get/{id}_1280.jpg",
        "webformatWidth": 640,
        "webformatHeight": 320,
    }


@pytest.fixture
def pixabay(monkeypatch):
    """Um Pixabay de mentira. Guarda os pedidos e deixa cada teste trocar a resposta."""

    class Pixabay:
        pedidos = []
        resposta = httpx2.Response(200, json={"hits": [item(7)]})
        imagem = httpx2.Response(200, content=PNG)

        def responder(self, pedido):
            self.pedidos.append(pedido.url)
            return self.resposta if pedido.url.path == "/api/" else self.imagem

    falso = Pixabay()
    falso.pedidos = []
    monkeypatch.setattr(fotos_da_web, "_buscas_guardadas", {})
    monkeypatch.setattr(fotos_da_web, "CHAVE_DO_PIXABAY", "chave-secreta")
    monkeypatch.setattr(vision_board, "CHAVE_DO_PIXABAY", "chave-secreta")
    monkeypatch.setattr(
        fotos_da_web,
        "_abrir_cliente",
        lambda: httpx2.Client(transport=httpx2.MockTransport(falso.responder)),
    )
    return falso


def test_busca_em_portugues_mostra_as_fotos_e_a_origem(cliente, pixabay):
    pagina = cliente.get("/vision-board", params={"busca": "praia"}).text

    assert 'src="https://pixabay.com/get/7_340.jpg"' in pagina
    assert "Fotos do <a href=\"https://pixabay.com/\"" in pagina
    [pedido] = pixabay.pedidos
    assert (pedido.params["q"], pedido.params["lang"], pedido.params["safesearch"]) == ("praia", "pt", "true")


def test_a_mesma_busca_nao_e_pedida_de_novo_no_mesmo_dia(cliente, pixabay, monkeypatch):
    cliente.get("/vision-board", params={"busca": "praia"})
    cliente.get("/vision-board", params={"busca": "Praia "})
    assert len(pixabay.pedidos) == 1

    amanha = fotos_da_web.time.time() + fotos_da_web.UM_DIA + 1
    monkeypatch.setattr(fotos_da_web.time, "time", lambda: amanha)
    cliente.get("/vision-board", params={"busca": "praia"})
    assert len(pixabay.pedidos) == 2


def test_escolher_uma_foto_guarda_uma_copia_com_o_credito(cliente, conexao, pixabay, pasta_de_fotos):
    pagina = cliente.post("/vision-board/web", data={"foto": 7, "busca": "praia"}).text

    [foto] = repositorio.listar_fotos(conexao)
    assert (foto.credito, foto.link, foto.proporcao) == ("Ana", "https://pixabay.com/photos/7/", 2)
    assert (pasta_de_fotos / foto.arquivo).read_bytes() == PNG
    assert "No seu mural: praia, mar" in pagina  # continua nos resultados, com a foto marcada


def test_escolher_a_mesma_foto_duas_vezes_nao_repete(cliente, conexao, pixabay):
    for _ in range(2):
        cliente.post("/vision-board/web", data={"foto": 7, "busca": "praia"})

    assert len(repositorio.listar_fotos(conexao)) == 1


def test_resposta_que_nao_e_foto_nao_entra_no_mural(cliente, conexao, pixabay):
    pixabay.imagem = httpx2.Response(200, text="<html>bloqueado</html>")

    resposta = cliente.post("/vision-board/web", data={"foto": 7, "busca": "praia"})

    assert resposta.status_code == 400
    assert "Não consegui guardar essa foto" in resposta.text
    assert repositorio.listar_fotos(conexao) == []


@pytest.mark.parametrize(
    ("resposta", "aviso"),
    [
        (httpx2.Response(429, text="API rate limit exceeded"), "Espere um minuto"),
        (httpx2.Response(400, text="[ERROR 400] Invalid or missing API key"), "Confira a PIXABAY_API_KEY"),
        (httpx2.Response(500), "Tente mais tarde"),
    ],
)
def test_erro_do_pixabay_vira_aviso_sem_mostrar_a_chave(cliente, pixabay, resposta, aviso):
    pixabay.resposta = resposta

    pagina = cliente.get("/vision-board", params={"busca": "praia"}).text

    assert aviso in pagina
    assert "chave-secreta" not in pagina


def test_sem_internet_a_pagina_avisa(cliente, pixabay, monkeypatch):
    def cair(pedido):
        raise httpx2.ConnectError("sem rede")

    monkeypatch.setattr(pixabay, "responder", cair)

    assert "Confira a internet" in cliente.get("/vision-board", params={"busca": "praia"}).text


def test_busca_sem_resultado_da_uma_dica(cliente, pixabay):
    pixabay.resposta = httpx2.Response(200, json={"hits": []})

    assert "Nenhuma foto encontrada" in cliente.get("/vision-board", params={"busca": "xyz"}).text


def test_sem_chave_nada_sai_do_app_e_a_pagina_mostra_outro_caminho(cliente, pixabay, monkeypatch):
    monkeypatch.setattr(vision_board, "CHAVE_DO_PIXABAY", "")

    pagina = cliente.get("/vision-board", params={"busca": 'casa & "jardim"'}).text

    assert pixabay.pedidos == []
    assert "pinterest.com/search/pins/?q=casa+%26+%22jardim%22" in pagina
    assert "Copiar imagem" in pagina


def test_sugestoes_comecam_pelas_metas_da_pessoa(livros):
    assert fotos_da_web.sugerir_buscas([livros, livros])[:2] == ["livros", "praia"]


# ---------- Editar e excluir ----------


def test_legenda_e_meta_aparecem_na_foto(cliente, conexao, foto, livros):
    pagina = cliente.post(
        f"/vision-board/{foto.id}", data={"legenda": "  Ler <mais>  ", "meta_id": livros.id}
    ).text

    assert repositorio.listar_fotos(conexao)[0].legenda == "Ler <mais>"
    assert "<strong>Ler &lt;mais&gt;</strong>" in pagina
    assert pagina.count('href="http://127.0.0.1/metas/livros"') == 2  # no menu e na foto


def test_escolher_nenhuma_desliga_a_foto_da_meta(cliente, conexao, foto, livros):
    cliente.post(f"/vision-board/{foto.id}", data={"meta_id": livros.id})
    cliente.post(f"/vision-board/{foto.id}", data={"legenda": "Só a foto", "meta_id": ""})

    assert repositorio.listar_fotos(conexao)[0].meta_id is None


def test_meta_ou_foto_que_nao_existe_da_404(cliente, foto):
    assert cliente.post(f"/vision-board/{foto.id}", data={"meta_id": 999}).status_code == 404
    assert cliente.post("/vision-board/999", data={"legenda": "x"}).status_code == 404
    assert cliente.post("/vision-board/999/excluir").status_code == 404


def test_excluir_apaga_tambem_o_arquivo(cliente, conexao, foto, pasta_de_fotos):
    cliente.post(f"/vision-board/{foto.id}/excluir")

    assert repositorio.listar_fotos(conexao) == []
    assert list(pasta_de_fotos.iterdir()) == []


def test_excluir_a_meta_mantem_a_foto(cliente, conexao, foto, livros):
    cliente.post(f"/vision-board/{foto.id}", data={"legenda": "Biblioteca", "meta_id": livros.id})

    cliente.post("/metas/livros/excluir")

    [restante] = repositorio.listar_fotos(conexao)
    assert (restante.legenda, restante.meta_id) == ("Biblioteca", None)
    assert cliente.get("/vision-board").status_code == 200


# ---------- Visão geral ----------


def test_visao_geral_so_mostra_a_faixa_quando_ha_fotos(cliente, foto, livros):
    assert "faixa-de-fotos" in cliente.get("/").text
    assert f"/vision-board#foto-{foto.id}" in cliente.get("/").text

    cliente.post(f"/vision-board/{foto.id}/excluir")
    assert "faixa-de-fotos" not in cliente.get("/").text


def test_faixa_mostra_no_maximo_cinco(cliente):
    enviar(cliente, *[(f"{i}.png", PNG) for i in range(7)])

    assert cliente.get("/").text.count("/vision-board/arquivos/") == 5
