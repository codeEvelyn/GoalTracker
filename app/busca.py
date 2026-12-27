"""Encontra os textos mais próximos de uma pergunta, sem IA e sem internet.

A ideia, em três passos:

    1. trocar cada texto por uma lista de radicais: "Estudando muito!" vira
       ["estud"], para "estudo", "estudar" e "estudando" valerem o mesmo
    2. dar mais peso às palavras raras: "entrevista" diz muito sobre o assunto,
       e "meta", que aparece em toda parte, diz pouco
    3. somar o peso das palavras que a pergunta e o texto têm em comum

Esse peso pela raridade se chama IDF e é usado em buscadores de verdade.
"""

import math
import re
import unicodedata
from dataclasses import dataclass

# Palavras que aparecem em qualquer pergunta e não dizem qual é o assunto.
PALAVRAS_VAZIAS = set(
    """
    quanto quanta quantos quantas a o as os um uma uns umas de do da dos das em no na nos
    nas por pelo pela para pra pro pros com sem que e ou mas se eu voce vc ele ela me meu
    minha meus minhas mim seu sua te ta to estou esta esse essa isso este isto aquilo ser
    sou era foi ter tenho tem tive ha vou vai ir como qual quais quando onde quem porque
    ainda ja so mais muito muita muitos muitas nao sim ao aos quero queria preciso consigo
    consegui posso devo deve fazer faco faz coisa coisas algo tudo nada bem super tao ate la
    aqui agora entao tambem vez vezes
    """.split()
)

# Onde a palavra aparece também conta: no título ela diz mais do que no corpo.
PESOS_DOS_CAMPOS = {"titulo": 4, "variacoes": 3, "corpo": 1}
TAMANHO_DO_RADICAL = 5


def _separar_palavras(texto: str) -> list[str]:
    sem_acento = unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()
    return re.findall(r"[a-z0-9]+", sem_acento)


def separar_radicais(texto: str) -> list[str]:
    """Tira acentos, pontuação e palavras vazias, e corta cada palavra no radical.

    Cortar nas cinco primeiras letras é uma aproximação grosseira. Funciona bem em
    português porque as palavras da mesma família mudam mais no fim.
    """
    return [
        palavra.removesuffix("s")[:TAMANHO_DO_RADICAL]
        for palavra in _separar_palavras(texto)
        if palavra not in PALAVRAS_VAZIAS and len(palavra) > 1
    ]


@dataclass(frozen=True)
class Resultado:
    id: str
    nota: float  # de 0 a 1: quanto da pergunta o texto cobre


class Buscador:
    """Guarda os textos já separados em radicais, para cada busca ser rápida."""

    def __init__(self, textos: dict[str, dict[str, str]]):
        """Recebe, para cada id, um texto para cada campo de PESOS_DOS_CAMPOS."""
        self._textos = {id: self._pesar_radicais(campos) for id, campos in textos.items()}

    @staticmethod
    def _pesar_radicais(campos: dict[str, str]) -> dict[str, int]:
        """Cada radical do texto com o peso do melhor campo em que aparece."""
        pesos = {}
        for campo, peso in PESOS_DOS_CAMPOS.items():
            for radical in separar_radicais(campos[campo]):
                pesos[radical] = max(peso, pesos.get(radical, 0))
        return pesos

    def _raridade(self, radical: str) -> float:
        """O IDF: quanto menos textos têm o radical, maior o valor."""
        quantos = sum(radical in pesos for pesos in self._textos.values())
        return math.log(1 + len(self._textos) / (1 + quantos))

    def buscar(self, pergunta: str, quantidade: int = 3, nota_minima: float = 0.15) -> list[Resultado]:
        """Do mais próximo para o menos. Lista vazia se nada chegar à nota mínima."""
        raridades = {radical: self._raridade(radical) for radical in separar_radicais(pergunta)}
        if not raridades:
            return []
        nota_maxima = max(PESOS_DOS_CAMPOS.values()) * sum(raridades.values())

        resultados = []
        for id, pesos in self._textos.items():
            pontos = sum(raridade * pesos.get(r, 0) for r, raridade in raridades.items())
            if pontos / nota_maxima >= nota_minima:
                resultados.append(Resultado(id, pontos / nota_maxima))

        resultados.sort(key=lambda resultado: resultado.nota, reverse=True)
        return resultados[:quantidade]

    def completar(self, texto: str, quantidade: int = 5) -> list[Resultado]:
        """Como buscar, mas para um texto que a pessoa ainda está digitando.

        A última palavra pode estar pela metade, então vale o começo dela: "mot"
        já encontra "motivação". As palavras já terminadas contam o dobro, porque
        nelas não há dúvida.
        """
        *terminadas, ultima = _separar_palavras(texto) or [""]
        if not texto[-1:].isalnum() or len(ultima) < 2:  # espaço ou "?" encerram a palavra
            return self.buscar(texto, quantidade)

        comeco = ultima[:TAMANHO_DO_RADICAL]
        inteiras = {r.id: r.nota for r in self.buscar(" ".join(terminadas), len(self._textos))}

        resultados = []
        for id, pesos in self._textos.items():
            peso = max((p for radical, p in pesos.items() if radical.startswith(comeco)), default=0)
            nota = (2 * inteiras.get(id, 0) + peso / max(PESOS_DOS_CAMPOS.values())) / 3
            if nota > 0:
                resultados.append(Resultado(id, nota))

        resultados.sort(key=lambda resultado: resultado.nota, reverse=True)
        return resultados[:quantidade]
