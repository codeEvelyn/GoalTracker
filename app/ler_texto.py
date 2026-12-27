"""Acha números, prazos e frequências dentro de um texto escrito por uma pessoa.

Todas as funções "ler_..." seguem a mesma ideia: procuram uma parte da frase e
devolvem o que ela quer dizer junto com o resto do texto, já sem essa parte. No
fim, o que sobra é o nome do que a pessoa quer fazer.

    ler_prazo("ler 12 livros até outubro")  →  31/10, "ler 12 livros"
"""

import re
import unicodedata
from calendar import monthrange
from collections.abc import Callable
from datetime import date, timedelta

# ---------- Procurar sem ligar para acentos ----------


def simplificar(texto: str) -> str:
    """Minúsculas e sem acento, mas com o mesmo tamanho do original.

    Por isso, a posição de um trecho aqui é a mesma no texto da pessoa, e o nome
    da meta pode ficar com os acentos que ela digitou.
    """
    return "".join(unicodedata.normalize("NFD", letra)[0].lower()[0] for letra in texto)


def tirar(padrao: str, texto: str) -> tuple[re.Match | None, str]:
    """Procura o padrão e devolve o que achou e o texto sem esse trecho."""
    achado = re.search(padrao, simplificar(texto))
    if achado is None:
        return None, texto
    return achado, f"{texto[: achado.start()]} {texto[achado.end() :]}"


def trocar(padrao: str, funcao: Callable[[re.Match], str | None], texto: str) -> str:
    """Como re.sub, mas troca no texto original. Se a função der None, nada muda."""
    partes, fim = [], 0
    for achado in re.finditer(padrao, simplificar(texto)):
        novo = funcao(achado)
        if novo is not None:
            partes += [texto[fim : achado.start()], novo]
            fim = achado.end()
    return "".join(partes) + texto[fim:]


def _uma_destas(palavras) -> str:
    """Pedaço de regex que aceita qualquer uma das palavras."""
    return "(?:" + "|".join(sorted(palavras, key=len, reverse=True)) + ")"


# ---------- Gírias e abreviações ----------

GIRIAS = {
    "qro": "quero", "kero": "quero", "td": "todo", "tds": "todos", "hj": "hoje", "tb": "também",
    "tbm": "também", "fds": "fim de semana", "p/": "para", "c/": "com",
}  # fmt: skip


def trocar_girias(texto: str) -> str:
    return trocar(
        rf"(?<!\w){_uma_destas(GIRIAS)}(?!\w)", lambda achado: GIRIAS[achado.group()], texto
    )


# ---------- Números ----------

UNIDADES = {
    "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6, "sete": 7, "oito": 8,
    "nove": 9, "dez": 10, "onze": 11, "doze": 12, "treze": 13, "quatorze": 14, "catorze": 14,
    "quinze": 15, "dezesseis": 16, "dezessete": 17, "dezoito": 18, "dezenove": 19,
}  # fmt: skip
DEZENAS = {
    "vinte": 20, "trinta": 30, "quarenta": 40, "cinquenta": 50, "sessenta": 60, "setenta": 70,
    "oitenta": 80, "noventa": 90,
}  # fmt: skip
CENTENAS = {
    "cem": 100, "cento": 100, "duzentos": 200, "duzentas": 200, "trezentos": 300, "trezentas": 300,
    "quatrocentos": 400, "quatrocentas": 400, "quinhentos": 500, "quinhentas": 500, "seiscentos": 600,
    "seiscentas": 600, "setecentos": 700, "setecentas": 700, "oitocentos": 800, "oitocentas": 800,
    "novecentos": 900, "novecentas": 900,
}  # fmt: skip
VALORES = {"um": 1, "uma": 1, **UNIDADES, **DEZENAS, **CENTENAS}
MULTIPLICADORES = {
    "mil": 1000, "k": 1000, "milhao": 1_000_000, "milhoes": 1_000_000, "duzia": 12, "duzias": 12,
}  # fmt: skip

_UNIDADE = _uma_destas(["um", "uma", *UNIDADES])
_ABAIXO_DE_MIL = (
    rf"\b(?:{_uma_destas(CENTENAS)}(?: e {_uma_destas(DEZENAS)})?(?: e {_UNIDADE})?"
    rf"|{_uma_destas(DEZENAS)}(?: e {_UNIDADE})?"
    rf"|{_uma_destas(UNIDADES)})\b"
)
NUMERO = r"(?<![\w/:.])\d+(?:\.\d+)?(?![\d/:])"


def _escrever(valor: float) -> str:
    return str(int(valor)) if valor == int(valor) else str(round(valor, 2))


def _limpar_algarismos(achado: re.Match) -> str | None:
    """"6.000,50" vira "6000.5" e "1,5" vira "1.5"."""
    escrito = achado.group()
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d{1,3}(?:,\d{3})", escrito):
        return _escrever(float(re.sub(r"[.,](?=\d{3}(?!\d))", "", escrito).replace(",", ".")))
    if re.fullmatch(r"\d+[.,]\d+", escrito):
        return _escrever(float(escrito.replace(",", ".")))
    return None


def _multiplicar(achado: re.Match) -> str | None:
    """"6 mil" vira "6000", e "2 mil e 500" vira "2500"."""
    quantos, nome, resto = achado.groups()
    if nome == "k" and not quantos:
        return None
    valor = float(quantos or 1) * MULTIPLICADORES[nome]
    if resto is None:
        return _escrever(valor)
    # "6 mil e 500" é um número só, mas "6 mil e 12 livros" são duas metas.
    if MULTIPLICADORES[nome] == 1000 and int(resto) < 1000 and int(resto) % 50 == 0:
        return _escrever(valor + int(resto))
    return f"{_escrever(valor)} e {resto}"


def trocar_numeros(texto: str) -> str:
    """Deixa todo número em algarismos: "vinte e quatro" vira "24" e "5k", "5000"."""
    # "Um" quase sempre é artigo. Só é número em "uma vez", "um mês" ou "um livro por mês".
    texto = trocar(
        r"\buma?\b(?= (?:mil|milhao|duzia|vez|hora|dia|semana|mes|ano)\b"
        r"|(?: \w+){1,3} (?:(?:por|ao|a cada|cada|todo|toda) (?:dia|semana|mes|ano)|a cada \w+ \w+)\b)",
        lambda achado: "1",
        texto,
    )
    texto = trocar(r"\bmeia duzia(?: de)?\b", lambda achado: "6", texto)
    texto = trocar(r"\b(duzias?|milh(?:ao|oes)) de\b", lambda achado: achado[1], texto)
    texto = trocar(
        _ABAIXO_DE_MIL,
        lambda achado: str(sum(VALORES[palavra] for palavra in achado.group().split(" e "))),
        texto,
    )
    texto = trocar(r"\d[\d.,]*\d", _limpar_algarismos, texto)
    # Em "correr 5k", o "k" é de quilômetros.
    texto = trocar(
        r"\b((?:corr\w+|prova)(?: \w+){0,3}? \d+) ?k\b", lambda achado: f"{achado[1]} km", texto
    )
    texto = trocar(
        rf"(?:(?<![\w.])(\d+(?:\.\d+)?) ?|\b)({_uma_destas(MULTIPLICADORES)})\b(?: e (\d+)\b)?",
        _multiplicar,
        texto,
    )
    return trocar(
        r"\b(?:uns|umas|pelo menos|ao menos|no minimo|mais de|cerca de|tipo|quase) (?=\d)",
        lambda achado: "",
        texto,
    )


# ---------- Prazo ----------

MESES = [
    "janeiro", "fevereiro", "marco", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
]  # fmt: skip
NUMERO_DO_MES = {nome: i for i, nome in enumerate(MESES, 1)} | {
    nome[:3]: i for i, nome in enumerate(MESES, 1)
}
_MES = rf"(?P<mes>{_uma_destas(NUMERO_DO_MES)})\b"
_ANO = r"(?: (?:de )?(?P<ano>20[23]\d)\b)?"
# "até", "em", "para"… e, às vezes, "o": "até o dia 15", "para o fim do ano".
_ATE = r"\b(?:antes d[eo]|la (?:para|pra|por)|ate|em|no|na|para|pra|pro)(?: [oa])? "
_PARTE = r"(?:(?P<parte>comeco|inicio|meio|meados|metade|fim|final) de )?(?:mes de )?"
DIA_DE_CADA_PARTE = {"comeco": 10, "inicio": 10, "meio": 15, "meados": 15, "metade": 15}


def fim_do_mes(ano: int, mes: int) -> date:
    return date(ano, mes, monthrange(ano, mes)[1])


def _proxima(mes: int, dia: int | None, ano: int | None, inicio: date) -> date:
    """A data pedida, sempre depois do início. Sem o dia, vale o último do mês."""

    def montar(no_ano: int) -> date:
        ultimo = fim_do_mes(no_ano, mes)
        return ultimo.replace(day=min(dia, ultimo.day)) if dia else ultimo

    if ano:
        return montar(ano)
    return montar(inicio.year) if montar(inicio.year) > inicio else montar(inicio.year + 1)


def _somar_meses(dia: date, quantos: int) -> date:
    total = dia.month - 1 + quantos
    ano, mes = dia.year + total // 12, total % 12 + 1
    return date(ano, mes, min(dia.day, monthrange(ano, mes)[1]))


def _por_dia_e_mes(achado: re.Match, inicio: date) -> date:
    ano = achado["ano"]
    ano = int(ano) + (2000 if len(ano) == 2 else 0) if ano else None
    mes = achado["mes"]
    numero = int(mes) if mes.isdigit() else NUMERO_DO_MES[mes]
    return _proxima(numero, int(achado["dia"]), ano, inicio)


def _por_mes(achado: re.Match, inicio: date) -> date:
    ano = int(achado["ano"]) if achado["ano"] else None
    return _proxima(NUMERO_DO_MES[achado["mes"]], DIA_DE_CADA_PARTE.get(achado["parte"]), ano, inicio)


def _por_duracao(achado: re.Match, inicio: date) -> date:
    quantos, unidade = int(achado["quantos"]), achado["unidade"]
    if unidade.startswith("dia"):
        return inicio + timedelta(days=quantos)
    if unidade.startswith("semana"):
        return inicio + timedelta(weeks=quantos)
    return _somar_meses(inicio, quantos * (12 if unidade.startswith("ano") else 1))


def _por_dia(achado: re.Match, inicio: date) -> date:
    dia = int(achado["dia"])
    neste_mes = _proxima(inicio.month, dia, inicio.year, inicio)
    return neste_mes if neste_mes > inicio else _somar_meses(neste_mes, 1)


# Do mais específico para o mais geral: vale o primeiro que combinar.
PRAZOS = [
    (rf"(?:{_ATE})?(?:dia )?\b(?P<dia>\d{{1,2}})/(?P<mes>\d{{1,2}})(?:/(?P<ano>20\d\d|\d\d))?\b", _por_dia_e_mes),
    (rf"(?:{_ATE})?(?:dia )?\b(?P<dia>\d{{1,2}}) de {_MES}{_ANO}", _por_dia_e_mes),
    (r"\b(?:ate(?: o)?|no|antes do) natal\b", lambda achado, inicio: _proxima(12, 25, None, inicio)),
    (rf"{_ATE}{_PARTE}(?P<mes>{_uma_destas(MESES)})\b{_ANO}", _por_mes),
    # A abreviação só vale depois de "até": "no mar" é na praia, e não em março.
    (rf"\bate (?:o )?{_PARTE}{_MES}{_ANO}", _por_mes),
    (
        r"\b(?:em ate|em|dentro de|daqui a|daqui|durante|por|nos proximos|nas proximas)"
        r" (?P<quantos>\d{1,3}) (?P<unidade>dias?|semanas?|mes(?:es)?|anos?)\b(?! (?:por|na|da) sem)",
        _por_duracao,
    ),
    (rf"{_ATE}dia (?P<dia>\d{{1,2}})\b(?!/)", _por_dia),
    (
        rf"(?:{_ATE})?(?:meio|metade) do ano\b|\b(?:(?:ate|no|o) )*(?:primeiro|1o) semestre\b",
        lambda achado, inicio: _proxima(6, 30, None, inicio),
    ),
    (
        rf"(?:{_ATE})?\b(?:proximo mes|mes que vem)\b",
        lambda achado, inicio: fim_do_mes(*_somar_meses(inicio, 1).timetuple()[:2]),
    ),
    (
        rf"(?:{_ATE})?(?:fim|final) d[oe](?:sse|ste)? mes\b|\bn?es[st]e mes\b",
        lambda achado, inicio: fim_do_mes(inicio.year, inicio.month),
    ),
    (
        rf"(?:{_ATE}|\bde )(?:(?:fim|final) de )?(?P<ano>20[23]\d)\b",
        lambda achado, inicio: date(int(achado["ano"]), 12, 31),
    ),
    (
        # Antes de 2027, as metas começam em 1º de janeiro, e 2027 é o "ano que vem".
        rf"(?:{_ATE})?(?:(?:fim|final) do )?\bano que vem\b",
        lambda achado, inicio: date(inicio.year + ((inicio.month, inicio.day) != (1, 1)), 12, 31),
    ),
    (
        rf"(?:{_ATE})?(?:(?:fim|final) d(?:o|este|esse) )?(?:\b(?:n?es[st]e|o|no|do|ao|por) )?"
        r"(?<!\d )(?<!meu )\bano(?: (?:todo|inteiro|novo))?\b",
        lambda achado, inicio: date(inicio.year, 12, 31),
    ),
]  # fmt: skip


def ler_prazo(texto: str, inicio: date) -> tuple[date | None, int, str]:
    """Devolve o prazo, a posição em que ele começa e o resto do texto."""
    for padrao, calcular in PRAZOS:
        achado, resto = tirar(padrao, texto)
        if achado:
            try:
                return calcular(achado, inicio), achado.start(), resto
            except ValueError:  # um dia que não existe, como 15/20
                continue
    return None, -1, texto


# ---------- Frequência ----------

_DIA_DA_SEMANA = (
    r"(?:segunda|terca|quarta|quinta|sexta)(?:[- ]feira)?s?\b|sabados?\b|domingos?\b"
    r"|\b(?:seg|ter|qua|qui|sex|sab|dom)\b"
)

# Cada linha diz quantas vezes por semana o trecho significa.
FREQUENCIAS = [
    (r"\b(?:de |da )?(?:segunda|seg) a (?:sexta|sex)\b(?:[- ]feira)?", 5),
    (r"\b(?:em |nos )?dias uteis\b|\btodo dia util\b", 5),
    (r"\b(?:de |da )?(?:segunda|seg) a (?:sabado|sab)\b", 6),
    (r"\bdia sim,? dia nao\b|\b(?:em )?dias alternados\b|\ba cada 2 dias\b", 3),
    (r"\b(?:(?:todos?|nos|no|aos|em) )*(?:os )?(?:fi(?:m|ns)|fina(?:l|is)) de semana\b", 2),
    (r"\btod[oa]s? (?:os |as |santo )?(?:dias?|noites?|manhas?|tardes?)\b(?: da semana)?|\bdiariamente\b|\bcada dia\b", 7),
]  # fmt: skip


def ler_vezes_por_semana(texto: str) -> tuple[int | None, str]:
    """"treinar 3x por semana" devolve 3 e "treinar"."""
    ligacao = r"(?:(?:por|na|a|pela|em cada|cada|toda) |/ ?)"
    achado, resto = tirar(
        rf"\b(\d+) ?(?:x|vez(?:es)?|dias?) ?(?:{ligacao}sem\b|{ligacao}?semana(?:l|is|lmente)?\b)", texto
    )
    if achado:
        return min(max(int(achado[1]), 1), 7), resto

    for padrao, vezes in FREQUENCIAS:
        achado, resto = tirar(padrao, texto)
        if achado:
            return vezes, resto

    # "segunda, quarta e sexta" ou "toda terça". Um dia solto, sem "toda" ou "às",
    # pode ser outra coisa: "segunda graduação".
    ligacao = r"(?:toda |todas as |todo |todos os |as |aos |nas |na |no |de )*"
    achado, resto = tirar(
        rf"\b{ligacao}(?:{_DIA_DA_SEMANA})(?:(?: ?, ?| e |, e | )(?:{ligacao}(?:{_DIA_DA_SEMANA})))*", texto
    )
    if achado:
        dias = {dia[:3] for dia in re.findall(_DIA_DA_SEMANA, achado.group())}
        if len(dias) > 1 or re.match(r"tod[oa]s?|as|aos|nas|na|no", achado.group()):
            return len(dias), resto
    return None, texto


# ---------- Período ----------

DIA, SEMANA, MES = 1, 7, 30.4375  # em dias; o mês é a média do ano

# "No diário" é um caderno; "treino diário" é todo dia.
PERIODOS = [
    (r" ?(?:/|\b(?:por|ao|a|p) )(?:dia|noite)\b|(?<!\bno )(?<!\bo )(?<!\bmeu )(?<!\bum )\bdiari[oa]s?\b", DIA),
    (r" ?(?:/ ?|\b(?:por|na|a|pela|cada|toda|toda a) )sem(?:ana)?\b|\bsemana(?:l|is|lmente)\b", SEMANA),
    (r" ?(?:/ ?|\b(?:por|ao|no|a cada|cada|todo|todo o) )mes\b|\btodos os meses\b|\bmensa(?:l|is|lmente)\b", MES),
]  # fmt: skip


def ler_periodo(texto: str) -> tuple[float | None, str]:
    """De quantos em quantos dias: "500 por mês" devolve MES e "500"."""
    achado, resto = tirar(r"\ba cada (\d+) (dia|semana|mes)(?:s|es)?\b", texto)
    if achado:
        return int(achado[1]) * {"dia": DIA, "semana": SEMANA, "mes": MES}[achado[2]], resto
    for padrao, dias in PERIODOS:
        achado, resto = tirar(padrao, texto)
        if achado:
            return dias, resto
    return None, texto
