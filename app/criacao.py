"""Cria, descreve e desfaz o que veio de uma frase.

interpretar.py só entende o texto. Aqui, o que ele entendeu vira meta e hábito.

Para dar para desfazer, cada coisa criada ganha uma etiqueta, que vai no
endereço da página seguinte. Assim, nada precisa ser guardado no banco:

    meta:livros-lidos    uma meta nova
    habito:5:0           um hábito novo
    habito:5:2           um hábito que já existia, com 2 vezes por semana

Quando o número veio do app, e não da pessoa, ela termina em ":sugestao".
"""

import re
import sqlite3
from datetime import date

from app import calculos, formatos, repositorio, servicos
from app.interpretar import HabitoEntendido, Item, MetaEntendida, NaoEntendido
from app.modelos import CATEGORIAS, Habito, Meta

# ---------- Descrever ----------


def descrever_meta(meta: Meta | MetaEntendida, hoje: date) -> str:
    """"24 livros até 31 dez 2027 · 1 a cada 15 dias"."""
    texto = formatos.formatar_quantidade(meta.alvo, meta.unidade)
    if meta.valor_inicial:
        texto = f"de {formatos.formatar_numero(meta.valor_inicial, meta.unidade)} a {texto}"
    texto += f" até {formatos.formatar_data(meta.prazo)}"

    falta = meta.alvo - meta.valor_inicial
    if falta > 1:
        ritmo = calculos.calcular_ritmo_necessario(
            meta.valor_inicial, meta.alvo, meta.data_inicio, meta.prazo, hoje
        )
        texto += f" · {formatos.descrever_ritmo(ritmo, falta, meta.unidade)}"
    return texto


def descrever_item(item: Item, hoje: date, nomes_das_metas: set[str]) -> dict:
    """Uma linha da prévia. A tela só desenha: os textos nascem todos aqui."""
    if isinstance(item, NaoEntendido):
        return {"entendi": False, "texto": item.texto, "dica": item.dica}

    linha = {"entendi": True}
    linha |= {campo: getattr(item, campo) for campo in ("nome", "sugerido", "observacao")}
    if isinstance(item, HabitoEntendido):
        return {**linha, "icone": "check", "detalhe": f"Hábito, {item.vezes_por_semana}x por semana"}
    if item.nome.casefold() in nomes_das_metas:
        linha["observacao"] = "Você já tem uma meta com esse nome. Esta seria outra."
    return {**linha, "icone": CATEGORIAS[item.categoria].icone, "detalhe": descrever_meta(item, hoje)}


# ---------- Criar ----------


def _criar_meta(conexao: sqlite3.Connection, item: MetaEntendida) -> str:
    usados = {meta.slug for meta in repositorio.listar_metas(conexao)}
    slug = servicos.criar_slug(item.nome, usados)
    meta = repositorio.criar_meta(conexao, {**vars(item), "slug": slug, "motivo": "", "nicho": "", "link": ""})
    for passo in item.passos:
        repositorio.criar_acao(conexao, meta.id, passo)
    return f"meta:{meta.slug}"


def _criar_habito(conexao: sqlite3.Connection, item: HabitoEntendido) -> str:
    def procurar():
        habitos = repositorio.listar_habitos(conexao)
        return next((h for h in habitos if h.nome.casefold() == item.nome.casefold()), None)

    antes = procurar()
    # A frequência que a pessoa já tinha escolhido vale mais do que uma sugestão.
    if antes is None or not item.sugerido:
        repositorio.salvar_habito(conexao, item.nome, item.vezes_por_semana)
    return f"habito:{procurar().id}:{antes.vezes_por_semana if antes else 0}"


def criar(conexao: sqlite3.Connection, itens: list[Item]) -> list[str]:
    """Cria tudo o que foi entendido e devolve as etiquetas."""
    etiquetas = []
    for item in itens:
        if isinstance(item, NaoEntendido):
            continue
        criar_um = _criar_meta if isinstance(item, MetaEntendida) else _criar_habito
        etiquetas.append(criar_um(conexao, item) + (":sugestao" if item.sugerido else ""))
    return etiquetas


# ---------- Mostrar e desfazer ----------


def _abrir(conexao: sqlite3.Connection, etiqueta: str) -> tuple[Meta | Habito | None, int]:
    """A meta ou o hábito da etiqueta (None se não existir mais) e as vezes que ele tinha antes."""
    # Os textos vazios no fim completam uma etiqueta curta ou escrita à mão.
    tipo, qual, antes, *_ = [*etiqueta.split(":"), "", ""]
    if tipo == "meta":
        return repositorio.buscar_meta(conexao, qual), 0
    habitos = {str(habito.id): habito for habito in repositorio.listar_habitos(conexao)}
    habito = habitos.get(qual) if tipo == "habito" else None
    return habito, int(antes) if re.fullmatch("[1-7]", antes) else 0


def listar_criados(conexao: sqlite3.Connection, etiquetas: list[str], hoje: date) -> list[dict]:
    """O que mostrar no aviso depois de criar. O que já foi apagado não aparece."""
    criados = []
    for etiqueta in etiquetas:
        achado, antes = _abrir(conexao, etiqueta)
        if achado is None:
            continue
        sugerido = etiqueta.endswith(":sugestao") and not antes
        linha = {"etiqueta": etiqueta, "nome": achado.nome, "sugerido": sugerido, "slug": ""}
        if isinstance(achado, Meta):
            linha |= {"slug": achado.slug, "icone": achado.icone, "detalhe": descrever_meta(achado, hoje)}
        else:
            linha |= {"icone": "check", "detalhe": f"Hábito, {achado.vezes_por_semana}x por semana"}
            if antes == achado.vezes_por_semana:
                linha["detalhe"] += " · já existia"
            elif antes:
                linha["detalhe"] += f" · antes eram {antes}x"
        criados.append(linha)
    return criados


def desfazer(conexao: sqlite3.Connection, etiquetas: list[str]) -> list[str]:
    """Apaga o que a frase criou e devolve os nomes do que ficou.

    Uma meta com registros, ou um hábito já marcado, não some por aqui: um
    endereço antigo no histórico do navegador apagaria dados de verdade.
    """
    mantidos = []
    marcados = {habito_id for habito_id, _ in repositorio.listar_checks(conexao, date.min, date.max)}
    for etiqueta in reversed(etiquetas):
        achado, antes = _abrir(conexao, etiqueta)
        if achado is None:
            continue
        if isinstance(achado, Meta):
            feitas = any(acao.feita for acao in repositorio.listar_acoes(conexao, achado.id))
            if feitas or repositorio.listar_registros(conexao, achado.id):
                mantidos.append(achado.nome)
            else:
                repositorio.excluir_meta(conexao, achado.id)
        elif antes:  # já existia: só volta a frequência
            repositorio.salvar_habito(conexao, achado.nome, antes)
        elif achado.id in marcados:
            mantidos.append(achado.nome)
        else:
            repositorio.excluir_habito(conexao, achado.id)
    return mantidos
