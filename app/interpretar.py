"""Entende metas e hábitos escritos em uma frase, sem IA e sem internet.

    "ler 24 livros, juntar 6 mil até outubro e treinar 3x por semana"

O caminho é sempre o mesmo:

    1. trocar os números por algarismos: "6 mil" vira "6000"
    2. separar os pedidos: a frase acima tem três
    3. em cada pedido, ler o prazo, a frequência, o ponto de partida e o alvo
    4. achar o modelo parecido, pelas palavras de dados/assuntos.json, para
       completar o que a pessoa não disse

O que a pessoa escreveu vale sempre mais do que o modelo. Quando o alvo vem do
modelo, a meta sai marcada como sugestão. Só há funções puras aqui: quem grava
no banco é app/criacao.py.
"""

import json
import re
import unicodedata
from dataclasses import dataclass, replace
from datetime import date
from difflib import SequenceMatcher
from functools import cache

from app import ler_texto, servicos
from app.busca import PALAVRAS_VAZIAS
from app.config import PASTA_DADOS
from app.formatos import formatar_numero, passar_para_singular
from app.ler_texto import DIA, MES, NUMERO, SEMANA, simplificar, tirar


@dataclass(frozen=True)
class MetaEntendida:
    nome: str
    categoria: str
    unidade: str
    alvo: float
    data_inicio: date
    prazo: date
    valor_inicial: float = 0
    passos: tuple[str, ...] = ()
    sugerido: bool = False  # o alvo veio do modelo, e não da pessoa
    observacao: str = ""


@dataclass(frozen=True)
class HabitoEntendido:
    nome: str
    vezes_por_semana: int
    sugerido: bool = False  # a frequência foi escolhida pelo app
    observacao: str = ""


@dataclass(frozen=True)
class NaoEntendido:
    texto: str
    dica: str
    ideias: tuple[str, ...] = ()  # frases prontas para completar o pedido
    nome: str = ""  # como a meta se chamaria, se a pessoa preferir o formulário


Item = MetaEntendida | HabitoEntendido | NaoEntendido

DICA_COMUM = "Diga o que dá para contar, como “ler 12 livros”, ou escolha um modelo."
DICA_SO_O_ASSUNTO = "O que você quer fazer? Escolha uma ideia ou escreva a sua."
DICA_COMO_ACOMPANHAR = "Como você quer acompanhar? Escolha um jeito ou escreva o seu."
DICA_SO_CRESCE = "O painel conta o que cresce. Tente pelo avesso, como “guardar 300 por mês”."
DICA_PESO = "Escreva quanto você quer mudar, como “perder 5 kg”."
DICA_NUMERO_ENORME = "Esse número é grande demais para o painel."
DICA_PORCENTAGEM = "O painel não conta porcentagem. Escreva o valor, como “guardar 300 por mês”."


# ---------- Assunto ----------


@cache
def ler_assuntos() -> dict:
    """Palavras que indicam cada modelo, categoria e hábito."""
    return json.loads((PASTA_DADOS / "assuntos.json").read_text(encoding="utf-8"))


@cache
def combina(palavra: str, pista: str) -> bool:
    """Diz se a palavra é da família da pista, mesmo com um erro de digitação.

    "guard" combina com "guardar" e "guardando", e "seguidor", com "segidores".
    """
    if len(pista) <= 3:  # curta demais: "le" também começa "levar"
        return palavra == pista
    if palavra.startswith(pista):
        return True
    # "seguir" também se parece com "seguidor"; o tamanho desfaz a confusão.
    if len(palavra) < 6 or palavra[0] != pista[0] or abs(len(palavra) - len(pista)) > 1:
        return False
    return SequenceMatcher(None, palavra, pista).ratio() >= 0.83


def _palavras(texto: str) -> list[str]:
    return re.findall(r"[a-z]+", simplificar(texto))


def _tem(texto: str, pistas) -> bool:
    return any(combina(palavra, pista) for palavra in _palavras(texto) for pista in pistas)


def achar_modelo(texto: str, so_estes: list[dict] | None = None) -> tuple[dict | None, int]:
    """O modelo mais parecido e os pontos dele: 3 por coisa citada e 1 por verbo."""
    melhor, maior = None, 0
    for modelo in servicos.ler_modelos() if so_estes is None else so_estes:
        pistas = ler_assuntos()["modelos"][modelo["nome"]]
        pontos = 3 * sum(_tem(palavra, pistas["coisas"]) for palavra in _palavras(texto))
        pontos += sum(_tem(palavra, pistas["verbos"]) for palavra in _palavras(texto))
        if pontos > maior:
            melhor, maior = modelo, pontos
    return melhor, maior


def achar_categoria(texto: str) -> str:
    for categoria, pistas in ler_assuntos()["categorias"].items():
        if _tem(texto, pistas):
            return categoria
    return "outra"


def achar_ideias(texto: str) -> tuple[str, ...]:
    """Frases prontas para quem escreveu só o assunto, como "carreira"."""
    for tema in ler_assuntos()["temas"]:
        if _tem(texto, tema["pistas"]):
            return tuple(tema["ideias"])
    return ()


# ---------- Separar os pedidos ----------

SEPARADOR = r" *(?:[;\n!?]|\.(?= |\n|$)|,| [+&] | [eE] ) *"
NAO_SAO_VERBOS = set(
    """ar bar mar lar par celular lugar mulher qualquer lazer prazer acucar regular escolar
    familiar militar""".split()
)
VERBOS_SEM_R = set("junta guarda le corre treina estuda perde ganha bebe toma faz posta".split())
# Trechos que completam o pedido anterior em vez de começar outro.
COMPLEMENTO = (
    r"(?:mas |so que )?(?:(?:eu )?ja\b|hoje\b|atualmente\b|(?:eu )?tenho\b(?! que)|(?:es)?tou? com\b"
    r"|ate\b|em \d|tudo\b|comecando\b|partindo\b|por\b|para\b|pra\b|no\b|na\b|de\b|com\b|sem\b|dia nao\b)"
)
PONTO_DE_PARTIDA = r"\s*(?:hoje |atualmente )?(?:eu )?(?:ja\b(?! quero)|tenho\b(?! que)|(?:es)?tou? com\b)"
SO_UM_NUMERO = (
    r"(?:(?:sao|custa|total de) )?(?:r\$ ?)?\d+(?:\.\d+)? ?(?:reais|x|vezes)?"
    r"(?: ?(?:/|(?:por|na|ao) )(?:sem(?:ana)?|mes|dia))?"
)
INTRODUCAO = (
    r"^[\s:,-]*(?:(?:eu|e|ai|entao|tambem|depois|minhas?|meus?|objetivos?|metas?|sonho|quero|queria"
    r"|gostaria|pretendo|preciso|desejo|vou|tenho que|de|tentar|finalmente|muito|ainda|mais (?=\d))\b"
    r"[\s:,-]*)+"
)


def _parece_verbo(palavra: str) -> bool:
    if palavra in VERBOS_SEM_R:
        return True
    return re.fullmatch(r"\w*[aei]r", palavra) is not None and palavra not in NAO_SAO_VERBOS


def _tirar_introducao(texto: str) -> str:
    """"Quero também ler mais" vira "ler mais"."""
    return tirar(INTRODUCAO, texto)[1].strip()


def _ler_assunto_solto(texto: str) -> tuple | None:
    """O assunto de um texto que é só um tema, como "carreira" ou "redes sociais"."""
    palavras = [p for p in _palavras(texto) if p not in PALAVRAS_VAZIAS]
    if not 1 <= len(palavras) <= 2 or re.search(r"\d", texto) or _parece_verbo(palavras[0]):
        return None
    modelo = achar_modelo(texto)[0]
    assunto = (achar_ideias(texto), modelo["nome"] if modelo else "")
    return assunto if any(assunto) else None


def _comeca_outro(pedaco: str, anterior: str, forte: bool) -> bool:
    """Diz se o pedaço é um pedido novo ou a continuação do anterior."""
    simples = simplificar(pedaco)
    if re.match(COMPLEMENTO, simples):
        return False
    # "Já li 3 livros e quero chegar em 20" é um pedido só.
    antes = simplificar(anterior)
    if re.match(PONTO_DE_PARTIDA, antes) and not re.search(r"\bquero\b", antes):
        return False
    if re.search(r"\bsair de (?:r\$ ?)?\d", antes) and re.match(r"(?:chegar|ir) ", simples):
        return False
    if re.fullmatch(SO_UM_NUMERO, simples) and not re.search(r"\d", anterior):
        return False
    if forte or re.match(INTRODUCAO, simples):
        return True
    primeira = simples.split()[0]
    if primeira[0].isdigit() or primeira in ("r$", "nao") or _parece_verbo(primeira):
        return True
    # "Carreira, família e saúde". Já em "jantar com a família e amigos", é um pedido só.
    solto, de_antes = _ler_assunto_solto(pedaco), _ler_assunto_solto(anterior)
    if solto and de_antes and solto != de_antes:
        return True
    # "Livros, academia e inglês": cada assunto diferente é um pedido.
    modelo, pontos = achar_modelo(pedaco)
    return pontos >= 3 and modelo != achar_modelo(anterior)[0]


def separar_pedidos(texto: str) -> list[str]:
    pedidos, ligacao = [], ""
    # Com parênteses, re.split devolve também os separadores: pedaço, separador, pedaço…
    # Aqui o acento importa: "é" não separa nada, e "e" separa.
    for i, parte in enumerate(re.split(f"({SEPARADOR})", texto)):
        if i % 2:
            ligacao = parte
        elif parte.strip():
            forte = not re.fullmatch(r" *(?:,| [eE] ) *", ligacao)
            if not pedidos or _comeca_outro(parte.strip(), pedidos[-1], forte):
                pedidos.append(parte.strip())
            else:
                pedidos[-1] += ligacao + parte.strip()
    return pedidos


# ---------- Desmontar um pedido ----------

UNIDADES = {
    "R$": [
        "reais", "real", "conto", "contos", "pila", "pilas", "dinheiro",
        "guardados", "economizados", "investidos",
    ],
    "km": ["km", "kms", "quilometro", "quilometros", "kilometros"],
    "horas": ["h", "hr", "hrs", "hora", "horas"],
    "kg": ["kg", "kgs", "quilo", "quilos", "kilo", "kilos"],
    "minutos": ["min", "mins", "minuto", "minutos"],
    "vezes": ["vez", "vezes", "x"],
}  # fmt: skip
NAO_SAO_UNIDADES = set("a o e de do da em no na por para pra pro ate com sem que mais ao".split())


@dataclass(frozen=True)
class Partes:
    """Um pedido desmontado. O texto é o que sobrou, sem prazo, frequência e partida."""

    texto: str
    sem_alvo: str  # o texto, também sem o número
    alvo: float | None
    unidade: str  # "" se a pessoa não disse
    escrita: str  # a unidade como a pessoa escreveu
    inicial: float
    de_para: bool  # veio de "de 1000 para 5000"
    vezes: int | None  # por semana
    periodo: float | None  # em dias: "500 por mês" tem o período MES
    inicio: date
    prazo: date
    disse_prazo: bool
    observacao: str


def ler_inicial(texto: str) -> tuple[float, bool, str]:
    """Ponto de partida, se ele veio de "de X para Y" e o resto do texto."""
    achado, resto = tirar(
        rf"(?:\b(?:sair|ir|passar|crescer|aumentar) )?\bde (?:r\$ ?)?({NUMERO})( ?[a-z]+)?"
        rf" (?:(?:e )?(?:chegar|ir) )?(?:para|pra|pro|a|ate|aos?|em|nos)(?: os)? (?=(?:r\$ ?)?{NUMERO})",
        texto,
    )
    if achado:
        # Em "de 350 seguidores para 2000", a unidade está só no primeiro número.
        unidade = achado[2] or ""
        return float(achado[1]), True, resto if unidade.strip() in resto else resto + unidade
    achado, resto = tirar(
        r"(?:\b(?:mas|so que) )?(?:\b(?:hoje|atualmente|agora) )?(?:\beu )?"
        r"\b(?:ja (?!quero)|tenho |(?:es)?tou? com |partindo de |comecando (?:de|com|em) |hoje )"
        rf"(?:(?!quero|ler)[a-z]+ ){{0,2}}?(?:r\$ ?)?({NUMERO})",
        texto,
    )
    return (float(achado[1]), False, resto) if achado else (0, False, texto)


def ler_quantidade(texto: str) -> tuple[float | None, str, str]:
    """Número, unidade como a pessoa escreveu ("" se não houver) e o texto sem o número."""
    achado = re.search(rf"(r\$ ?)?({NUMERO}) ?(?:nov[oa]s? |bons |boas )?([a-z]+)?", simplificar(texto))
    if achado is None:
        return None, "", texto
    escrita = texto[achado.start(3) : achado.end(3)] if achado[3] else ""
    if achado[1]:
        escrita = "R$"
    elif achado[3] in NAO_SAO_UNIDADES:
        escrita = ""
    return float(achado[2]), escrita, f"{texto[: achado.start()]}{texto[achado.end(2) :]}"


def padronizar_unidade(escrita: str) -> str:
    """"quilômetros" vira "km", e "paginas", "páginas". O que não conhece fica igual."""
    simples = simplificar(escrita)
    for unidade, formas in UNIDADES.items():
        if escrita == unidade or simples in formas:
            return unidade
    for modelo in servicos.ler_modelos():
        no_plural = simplificar(modelo["unidade"])
        no_singular = simplificar(passar_para_singular(modelo["unidade"]))
        parecidas = SequenceMatcher(None, simples, no_plural).ratio() >= 0.83
        if simples == no_singular or (len(simples) >= 5 and parecidas):
            return modelo["unidade"]
    return escrita.lower()[:20]  # o tamanho que cabe no formulário


def desmontar(pedido: str, inicio: date, prazo_geral: date) -> Partes:
    """Lê uma parte de cada vez. Cada leitura tira do texto o que já entendeu."""
    prazo, _, texto = ler_texto.ler_prazo(pedido, inicio)
    observacao = ""
    if prazo and prazo <= inicio:
        prazo, observacao = None, "O prazo que você escreveu já passou, então usei outro."
    if prazo is None:
        achado, texto = tirar(r"\bate (?:[oa]s? )?(?!\d)\D+$", texto)
        if achado:
            observacao = f"Não entendi “{achado.group().strip()}”, então usei outro prazo."
    inicial, de_para, texto = ler_inicial(texto)
    vezes, texto = ler_texto.ler_vezes_por_semana(texto)
    periodo, texto = ler_texto.ler_periodo(texto)
    alvo, escrita, sem_alvo = ler_quantidade(texto)
    unidade = padronizar_unidade(escrita)

    if alvo and vezes and unidade == "R$":  # "guardar 5 reais todo dia" se soma
        alvo, vezes, periodo = alvo * vezes, None, SEMANA
    if vezes and prazo:
        observacao = "Hábito não tem prazo: ele fica no check até você tirar."
    return Partes(
        texto=texto,
        sem_alvo=sem_alvo,
        alvo=alvo,
        unidade=unidade,
        escrita=escrita,
        inicial=inicial,
        de_para=de_para,
        vezes=vezes,
        periodo=periodo,
        inicio=inicio,
        prazo=prazo or prazo_geral,
        disse_prazo=prazo is not None,
        observacao=observacao,
    )


# ---------- Dar nome ----------

FORA_DO_NOME = {"R$", "km", "horas", "kg", "vezes"}  # já aparecem ao lado do alvo
REDES = ("instagram", "insta", "ig", "tiktok", "tik", "youtube", "yt", "canal")
DINHEIRO = {"nome": "Dinheiro guardado"}
PALAVRAS_COMUNS = PALAVRAS_VAZIAS | set(
    """ganhar conseguir chegar alcancar atingir bater ir sair crescer aumentar juntar guardar novo nova
    novos novas melhor bom boa total r meta metas sao""".split()
)


def _limpar_nome(texto: str, tamanho: int = 80) -> str:
    """Tira do texto o que não faz sentido no começo e no fim de um nome."""
    nome = re.sub(r"[()\"“”:;,.!?\s]+", " ", _tirar_introducao(texto)).strip(" -")
    pontas = r"(?: (?:de|do|da|em|no|na|por|para|pra|pro|a|o|e|com|ate|uns|umas|so))+$"
    nome = tirar(pontas, nome)[1].strip()
    nome = tirar(r"^(?:no|na|nos|nas|ao|em) ", nome)[1].strip()
    if len(nome) > tamanho:
        nome = nome[:tamanho].rsplit(" ", 1)[0]
    return nome[:1].upper() + nome[1:]


def _palavras_proprias(texto: str, modelo: dict, unidade: str) -> list[str]:
    """O que a pessoa disse além do modelo: em "ler 5 livros de terror", é "terror"."""
    do_modelo = ler_assuntos()["modelos"][modelo["nome"]]
    pistas = do_modelo["coisas"] + do_modelo["verbos"] + UNIDADES.get(unidade, [])
    return [
        palavra
        for palavra in _palavras(_tirar_introducao(texto))
        if palavra not in PALAVRAS_COMUNS and not _tem(palavra, pistas)
    ]


def dar_nome(texto: str, modelo: dict | None, unidade: str = "", escrita: str = "") -> str:
    """O nome do modelo, se ele disser tudo; senão, as palavras da pessoa."""
    if modelo and not _palavras_proprias(texto, modelo, unidade):
        if modelo["categoria"] == "redes" and not _tem(texto, REDES):
            return modelo["nome"].split(" no ")[0]  # não inventa o "no Instagram"
        return modelo["nome"]

    if unidade == "R$":  # em "juntar para viajar", o motivo é um nome melhor
        motivo = re.search(r"\b(?:para|pra|pro) (?:[oa]s? |uma? )?(.+)", simplificar(texto))
        if motivo and not _palavras_proprias(texto[: motivo.start()], DINHEIRO, unidade):
            texto = texto[motivo.start(1) :]
    if unidade in FORA_DO_NOME and escrita:
        texto = tirar(rf"(?<!\w){re.escape(simplificar(escrita))}(?!\w)(?: de\b)?", texto)[1]
    verbo_vago = r"^ *(?:ter|conseguir|alcancar|atingir|bater|chegar(?: aos?| em| nos?| na)?)\b"
    texto = tirar(verbo_vago, _tirar_introducao(texto))[1]
    return _limpar_nome(texto) or (modelo["nome"] if modelo else "")


# ---------- Decidir o que criar ----------

# Coisas que se fazem uma vez só, como "tirar a carteira": meta com alvo 1.
UMA_VEZ = (
    r"^(?:(?:comprar|tirar|conseguir|arrumar|casar|adotar|visitar|conhecer|trocar|mudar|terminar"
    r"|vender|abrir)\b(?! mais\b| \w+[aei]r\b)"
    r"|(?:escrever|publicar|gravar|criar|montar|correr|ler|lancar|participar|passar|entrar)"
    r" (?:um|uma|o|a|meu|minha|em|de|no|na)\b"
    r"|aprender a \w+[aei]r\b)"
)
FAZER_ALGO = r"^fazer (?:um|uma|o|a|meu|minha)\b"  # perde para um modelo: "fazer uma viagem"
HORARIO = r"\b(?:as|das|acordar|levantar|dormir) \d{1,2} ?(?:h|:|da|horas|$)"
PARTE_DO_DIA = r"\b(?:de|a|pela) (?:manha|noite|tarde)\b|\bantes de dormir\b|\bao acordar\b"
SO_DIMINUI = r"\bgast\w+\b.*\d|\bno maximo\b|\bmenos (?:de|que)\b|\b(?:reduz|diminu)\w+\b"
PERDER_PESO = r"\b(?:perd|emagrec|elimin|sec)\w+"

# Quantidades que se somam. As outras, como treinos e posts, são ocasiões: três
# por semana viram um hábito, e não uma meta.
SOMAM = {"R$", "km", "horas", "kg", "minutos", "livros", "páginas"}


def _criar_habito(texto: str, vezes: int, sugerido: bool = False, observacao: str = "") -> Item | None:
    # "Parar de fumar" vira "Não fumar", que é o que se marca a cada dia.
    pedido = _tirar_introducao(texto)
    parar = re.match(r"parar de (?=\w+[aei]r\b)", simplificar(pedido))
    nome = _limpar_nome(f"não {pedido[parar.end() :]}" if parar else pedido, tamanho=60)
    return HabitoEntendido(nome, vezes, sugerido, observacao) if nome else None


def _criar_uma_vez(partes: Partes) -> MetaEntendida:
    modelo, _ = achar_modelo(partes.texto)
    categoria = achar_categoria(partes.texto)
    if categoria == "outra" and modelo and modelo["categoria"] != "dinheiro":
        categoria = modelo["categoria"]
    return MetaEntendida(
        nome=_limpar_nome(partes.texto),
        categoria=categoria,
        unidade="vezes",
        alvo=1,
        data_inicio=partes.inicio,
        prazo=partes.prazo,
        observacao=partes.observacao or "Contei como algo para fazer uma vez.",
    )


def _criar_sem_numero(partes: Partes) -> Item | None:
    """Completa o que a pessoa não disse. O alvo do modelo sai marcado como sugestão."""
    pedido = simplificar(_tirar_introducao(partes.texto))
    if re.match(r"parar de |(?:nao|(?:ficar )?sem) \w+[aei]r\b", pedido) or re.search(PARTE_DO_DIA, pedido):
        return _criar_habito(partes.texto, 7, sugerido=True)

    modelo, pontos = achar_modelo(partes.texto)
    if re.match(UMA_VEZ, pedido) or (pontos < 3 and re.match(FAZER_ALGO, pedido)):
        return _criar_uma_vez(partes)
    if pontos < 3:
        for pista, vezes in ler_assuntos()["habitos"].items():
            if _tem(pedido, [pista]):
                return _criar_habito(partes.texto, vezes, sugerido=True)
    if modelo is None:
        # "Ir ao dentista em março": com um prazo, é algo para fazer até lá.
        comeca_com_verbo = _parece_verbo(re.sub(r"^(?:me|se) ", "", pedido).split(" ")[0])
        return _criar_uma_vez(partes) if partes.disse_prazo and comeca_com_verbo else None

    observacao = partes.observacao
    # Quantos quilos perder não é algo para o app sugerir.
    if modelo["unidade"] == "treinos" and re.search(PERDER_PESO, pedido):
        observacao = "Comecei pelos treinos. Para contar quilos, escreva “perder 5 kg”."
    ja_passou = partes.inicial >= modelo["alvo"]
    return MetaEntendida(
        nome=dar_nome(partes.texto, modelo, modelo["unidade"]),
        categoria=modelo["categoria"],
        unidade=modelo["unidade"],
        alvo=modelo["alvo"] + (partes.inicial if ja_passou else 0),
        data_inicio=partes.inicio,
        prazo=partes.prazo,
        valor_inicial=partes.inicial,
        passos=tuple(modelo["passos"]),
        sugerido=True,
        observacao=observacao,
    )


def _escolher_modelo(partes: Partes) -> dict | None:
    """Um modelo só serve se contar a mesma coisa que a pessoa."""
    if partes.unidade in ("", "vezes"):
        return achar_modelo(partes.sem_alvo)[0]
    iguais = [modelo for modelo in servicos.ler_modelos() if modelo["unidade"] == partes.unidade]
    if iguais:
        return achar_modelo(partes.sem_alvo, iguais)[0] or iguais[0]
    # "100 vídeos" combina com o modelo de posts, que tem "video" nas suas palavras.
    modelo, pontos = achar_modelo(partes.escrita)
    return modelo if pontos >= 3 else None


def _criar_de_peso(partes: Partes, pedido: str) -> Item | None:
    """"De 80 para 70 kg" vira perder 10. None se for outro uso, como "doar 20 kg"."""
    alvo = abs(partes.alvo - partes.inicial) if partes.de_para else partes.alvo
    perder = re.search(PERDER_PESO, pedido) or (partes.de_para and partes.inicial > partes.alvo)
    if not perder and not partes.de_para:
        pesar = re.match(r"pes\w+|chegar|ficar|estar|\d", pedido)
        return NaoEntendido(partes.texto, DICA_PESO) if pesar else None
    return MetaEntendida(
        nome="Quilos perdidos" if perder else "Quilos ganhos",
        categoria="saude",
        unidade="kg",
        alvo=alvo,
        data_inicio=partes.inicio,
        prazo=partes.prazo,
        observacao=partes.observacao,
    )


def _criar_com_numero(partes: Partes) -> Item | None:
    alvo, inicial, unidade = partes.alvo, partes.inicial, partes.unidade
    pedido = simplificar(_tirar_introducao(partes.texto))
    modelo = _escolher_modelo(partes)

    if unidade == "kg" or (not unidade and re.search(PERDER_PESO, pedido)):
        item = _criar_de_peso(partes, pedido)
        if item:
            return item

    if partes.de_para and inicial > alvo:  # só faz sentido diminuir uma dívida
        if modelo is None or modelo["nome"] != "Dívida quitada":
            return NaoEntendido(partes.texto, DICA_SO_CRESCE)
        alvo, inicial = inicial - alvo, 0
    elif inicial and (alvo <= inicial or re.search(r"\bmais \d", pedido)):
        alvo += inicial  # "já tenho 1000 e quero mais 500"

    ganhar_dinheiro = re.match(r"(?:ganh|fatur|receb)\w+\b", pedido) and unidade in ("", "R$")
    if ganhar_dinheiro and (modelo is None or unidade == "R$"):
        unidade, modelo = "R$", None  # os passos de quem guarda não servem para quem ganha
    elif unidade == "vezes" and modelo and modelo["unidade"] not in SOMAM:
        unidade = modelo["unidade"]  # "treinar 150 vezes"
    elif not unidade:
        if modelo is None:
            return NaoEntendido(partes.texto, "Faltou dizer o que esse número conta, como “12 livros”.")
        unidade = modelo["unidade"]

    # "100 horas de violão" só combina com o modelo de estudo pela unidade. Isso não
    # basta para copiar a categoria e os passos dele.
    mesmo_assunto = modelo is not None
    if unidade in ("km", "horas") and _palavras_proprias(partes.sem_alvo, modelo, unidade):
        sem_unidade = tirar(rf"\b{re.escape(simplificar(partes.escrita))}\b", partes.sem_alvo)[1]
        mesmo_assunto = achar_modelo(sem_unidade, [modelo])[1] > 0
    categoria = modelo["categoria"] if mesmo_assunto else achar_categoria(partes.texto)
    if unidade == "R$":
        categoria = "dinheiro"

    nome = dar_nome(partes.sem_alvo, modelo, unidade, partes.escrita)
    if ganhar_dinheiro and nome in ("Ganhar", "Faturar", "Receber"):
        nome = "Dinheiro ganho"
    return MetaEntendida(
        nome=nome or unidade.capitalize(),
        categoria=categoria,
        unidade=unidade,
        alvo=alvo,
        data_inicio=partes.inicio,
        prazo=partes.prazo,
        valor_inicial=inicial,
        passos=tuple(modelo["passos"]) if mesmo_assunto else (),
        observacao=partes.observacao,
    )


def _multiplicar_pelo_periodo(partes: Partes) -> Partes:
    """"500 por mês" vira o total até o prazo."""
    quantos = max(round((partes.prazo - partes.inicio).days / partes.periodo), 1)
    nomes = {DIA: "por dia", SEMANA: "por semana", MES: "por mês"}
    nome = nomes.get(partes.periodo, f"a cada {partes.periodo:.0f} dias")
    conta = f"Somei {formatar_numero(partes.alvo, partes.unidade)} {nome} até o prazo."
    return replace(partes, alvo=partes.alvo * quantos, observacao=partes.observacao or conta)


def entender(pedido: str, inicio: date, prazo_geral: date) -> Item:
    """Um pedido vira uma meta, um hábito ou um aviso de que não deu para entender."""
    partes = desmontar(pedido, inicio, prazo_geral)
    item = _decidir(partes)
    if item is None:
        return _pedir_mais(partes, pedido)
    if isinstance(item, NaoEntendido):
        return replace(item, texto=pedido)
    if isinstance(item, MetaEntendida):
        try:
            servicos.validar_definicao(item.alvo, item.valor_inicial, item.data_inicio, item.prazo, link="")
        except ValueError as erro:  # "ler 0 livros"
            return NaoEntendido(pedido, str(erro))
    return item


def _pedir_mais(partes: Partes, pedido: str) -> NaoEntendido:
    """Falta dizer o quê ou quanto. Em vez de um erro, oferece jeitos de completar."""
    escrito = _tirar_introducao(pedido).strip(" .,!?")[:80]
    if not re.search(r"[a-z]{2}", simplificar(escrito)) or re.search(r"\d", escrito):
        return NaoEntendido(pedido, DICA_COMUM)
    nome = escrito[0].upper() + escrito[1:]
    do_tema = achar_ideias(pedido)
    if do_tema:
        return NaoEntendido(pedido, DICA_SO_O_ASSUNTO, do_tema, nome)

    # Um assunto que o app não conhece, como "moto" ou "escrever": serve para qualquer palavra.
    if _parece_verbo(_palavras(nome)[0]):
        jeitos = [f"{nome} todo dia", f"{nome} 3x por semana"]
    else:
        jeitos = [f"Juntar 5 mil para {escrito}", f"{nome} 1x por semana"]
    # Só oferece o que o próprio app entenderia, como um pedido só.
    entendidos = tuple(
        jeito
        for jeito in jeitos
        if len(separar_pedidos(jeito)) == 1
        and isinstance(_decidir(desmontar(jeito, partes.inicio, partes.prazo)), MetaEntendida | HabitoEntendido)
    )
    return NaoEntendido(pedido, DICA_COMO_ACOMPANHAR, entendidos, nome)


def _decidir(partes: Partes) -> Item | None:
    simples = simplificar(_tirar_introducao(partes.texto))
    if not partes.de_para and re.search(SO_DIMINUI, simples):
        return NaoEntendido(partes.texto, DICA_SO_CRESCE)
    if re.search(r"\d ?%", simples):
        return NaoEntendido(partes.texto, DICA_PORCENTAGEM)
    if partes.vezes:
        return _criar_habito(partes.texto, partes.vezes, observacao=partes.observacao)
    if partes.periodo is None and re.search(HORARIO, simples):  # "acordar às 6h"
        return _criar_habito(partes.texto, 7, sugerido=True)

    if partes.alvo is None:
        if partes.periodo in (DIA, SEMANA):
            return _criar_habito(partes.texto, 7 if partes.periodo == DIA else 1)
        modelo = achar_modelo(partes.texto)[0]
        if partes.periodo is None or (modelo and modelo["unidade"] == "R$"):
            return _criar_sem_numero(partes)
        partes = replace(partes, alvo=1, unidade="vezes")  # "ir ao teatro todo mês"

    # Em "correr uma prova de 10 km", o número só descreve a prova. E "correr 5 km" é
    # uma distância para conseguir correr, e não a soma do ano.
    descreve = partes.unidade not in ("", "R$") and re.search(r"\b(?:de|com) \d", simples)
    distancia = partes.unidade == "km" and partes.alvo <= 42.2 and not partes.periodo
    if (descreve and re.match(f"{UMA_VEZ}|{FAZER_ALGO}", simples)) or (
        distancia and re.match(r"corre", simples)
    ):
        return _criar_uma_vez(partes)

    if partes.periodo == DIA and partes.unidade != "R$":  # "ler 10 páginas por dia"
        return _criar_habito(partes.texto, 7)
    if partes.unidade == "minutos" and partes.periodo is None:  # "ler 20 min antes de dormir"
        return _criar_habito(partes.texto, 7, sugerido=True)
    ocasioes = partes.unidade not in SOMAM and partes.alvo <= 7
    modelo = _escolher_modelo(partes)
    if ocasioes and not partes.unidade and modelo:
        ocasioes = modelo["unidade"] not in SOMAM
    tres_x = partes.unidade == "vezes" and partes.escrita.lower() == "x"  # "treinar 3x"
    if ocasioes and (partes.periodo == SEMANA or (tres_x and partes.periodo is None)):
        texto = partes.sem_alvo
        if partes.unidade == "vezes":
            texto = tirar(r"\b(?:x|vez|vezes)\b", texto)[1]
        return _criar_habito(texto, int(max(partes.alvo, 1)))
    return _criar_com_numero(_multiplicar_pelo_periodo(partes) if partes.periodo else partes)


# ---------- A frase inteira ----------


def _ler_prazo_geral(pedidos: list[str], inicio: date) -> tuple[date | None, list[str]]:
    """Prazo que vale para todos: "até junho, quero…" no começo ou "tudo até junho" no fim."""
    prazo, posicao, resto = ler_texto.ler_prazo(pedidos[0], inicio)
    antes = re.sub(r"\btudo(?: isso)?\b", "", _tirar_introducao(pedidos[0][: max(posicao, 0)]).lower())
    if prazo and prazo > inicio and not antes.strip() and resto.strip(" ,:"):
        return prazo, [re.sub(r"^[ ,:]*(?:tudo\b(?: isso)?[ ,:]*)?", "", resto), *pedidos[1:]]

    tudo = re.search(r"[, ]*(?:\be )?\btudo(?: isso)?\b", simplificar(pedidos[-1]))
    if tudo:
        prazo, posicao, _ = ler_texto.ler_prazo(pedidos[-1][tudo.end() :], inicio)
        # Só se o prazo vier logo depois: "ler tudo sobre plantas até junho" é outra coisa.
        if prazo and prazo > inicio and posicao <= 1:
            ultimo = pedidos[-1][: tudo.start()]
            return prazo, [*pedidos[:-1], *([ultimo] if ultimo.strip() else [])]
    return None, pedidos


def _repartir_frequencia(pedidos: list[str], itens: list[Item]) -> list[Item]:
    """Em "correr e nadar 2x por semana", as duas vezes valem também para correr."""
    itens = list(itens)
    for i in range(len(itens) - 2, -1, -1):
        seguinte = itens[i + 1]
        verbo = simplificar(_tirar_introducao(pedidos[i]))
        if not isinstance(seguinte, HabitoEntendido) or seguinte.sugerido or not _parece_verbo(verbo):
            continue
        # "Economizar", "casar" e "emagrecer" não são coisas de marcar no check.
        modelo = achar_modelo(verbo)[0]
        dinheiro = modelo is not None and modelo["categoria"] == "dinheiro"
        if not dinheiro and not re.match(f"{UMA_VEZ}|{PERDER_PESO}", verbo):
            itens[i] = _criar_habito(verbo, seguinte.vezes_por_semana)
    return itens


def interpretar(texto: str, inicio: date) -> list[Item]:
    """Tudo o que deu para entender da frase, na ordem em que foi escrito.

    Sem prazo na frase, vale o último dia do ano em que as metas começam.
    """
    texto = unicodedata.normalize("NFC", texto)
    texto = re.sub(r"(?m)^\s*(?:[-*•–]|\d+[.)])\s+", "", texto)  # marcadores de lista
    texto = re.sub(r"[^\S\n]+", " ", texto)
    if re.search(r"(?:\d[.,]?){16}", texto):  # nem o Python guardaria direito
        return [NaoEntendido(texto.strip(), DICA_NUMERO_ENORME)]
    pedidos = separar_pedidos(ler_texto.trocar_numeros(ler_texto.trocar_girias(texto)))
    if not pedidos:
        return []
    prazo_geral, pedidos = _ler_prazo_geral(pedidos, inicio)
    prazo_geral = prazo_geral or date(inicio.year, 12, 31)
    itens = []
    for pedido in pedidos:
        # Em "5 livros de fantasia e 5 de romance", a unidade só aparece uma vez.
        repete = re.match(rf"(?:mais ({NUMERO}))|({NUMERO})(?= de )", simplificar(pedido))
        item = entender(pedido, inicio, prazo_geral)
        if repete and isinstance(item, NaoEntendido) and itens and isinstance(itens[-1], MetaEntendida):
            unidade = itens[-1].unidade.replace("R$", "reais")
            completo = f"{repete[1] or repete[2]} {unidade}{pedido[repete.end() :]}"
            item = entender(completo, inicio, prazo_geral)
        itens.append(item)
    return _repartir_frequencia(pedidos, itens)
