"""Prepara os gráficos: transforma datas e valores em posições na tela.

As posições são porcentagens, de 0 a 100, contadas a partir do canto de cima à
esquerda, como no SVG. O template só desenha. Assim, a parte que pode ter erro
de conta fica aqui, em funções puras e com testes.
"""

import math
from dataclasses import dataclass
from datetime import date

from app.formatos import MESES
from app.modelos import Meta, Registro


@dataclass(frozen=True)
class Marca:
    """Um risco do eixo com o seu texto."""

    posicao: float
    valor: float | str


@dataclass(frozen=True)
class Ponto:
    x: float
    y: float
    data: date
    valor: float
    planejado: float  # onde a linha do plano está nesse dia
    faixa_inicio: float  # área que reage ao mouse: vai até a metade
    faixa_largura: float  # do caminho entre este ponto e os vizinhos


@dataclass(frozen=True)
class Evolucao:
    pontos: list[Ponto]
    linha: str  # pontos no formato do <polyline> do SVG
    area: str
    plano: str  # linha reta do início ao alvo
    y_alvo: float
    x_hoje: float
    marcas_y: list[Marca]
    marcas_x: list[Marca]


@dataclass(frozen=True)
class Coluna:
    """Avanço em um mês."""

    nome: str
    mes: int  # 1 a 12
    valor: float
    base: float  # onde a coluna começa, em % a partir de baixo
    altura: float
    destaque: bool  # só o maior avanço leva o número escrito em cima


def escolher_marcas(minimo: float, maximo: float, quantidade: int = 4) -> list[float]:
    """Valores redondos (de 1, 2 ou 5 em 1, 2 ou 5...) que cobrem o intervalo."""
    bruto = (maximo - minimo) / quantidade
    potencia = 10 ** math.floor(math.log10(bruto))
    passo = next(n * potencia for n in (1, 2, 5, 10) if n * potencia >= bruto * 0.999)

    primeira = math.floor(round(minimo / passo, 6))
    ultima = math.ceil(round(maximo / passo, 6))
    return [round(n * passo, 6) for n in range(primeira, ultima + 1)]


def _primeiros_dias_dos_meses(inicio: date, fim: date) -> list[date]:
    dias = []
    ano, mes = inicio.year, inicio.month
    while date(ano, mes, 1) <= fim:
        if date(ano, mes, 1) >= inicio:
            dias.append(date(ano, mes, 1))
        ano, mes = (ano, mes + 1) if mes < 12 else (ano + 1, 1)
    return dias


def _valor_antes_de(meta: Meta, registros: list[Registro], dia: date) -> float:
    anteriores = [r for r in registros if r.data < dia]
    return max(anteriores, key=lambda r: r.data).valor if anteriores else meta.valor_inicial


def montar_evolucao(meta: Meta, registros: list[Registro], hoje: date) -> Evolucao | None:
    """Linha com os registros, comparada com o plano. None se não houver registros."""
    usados = sorted(
        (r for r in registros if meta.data_inicio <= r.data <= min(hoje, meta.prazo)),
        key=lambda r: r.data,
    )
    if not usados:
        return None

    serie = [(r.data, r.valor) for r in usados]
    if serie[0][0] > meta.data_inicio:
        serie.insert(0, (meta.data_inicio, _valor_antes_de(meta, registros, meta.data_inicio)))

    valores = [valor for _, valor in serie] + [meta.valor_inicial, meta.alvo]
    marcas = escolher_marcas(min(valores), max(valores))
    piso, teto = marcas[0], marcas[-1]
    total_de_dias = (meta.prazo - meta.data_inicio).days

    def x(dia: date) -> float:
        return round((dia - meta.data_inicio).days / total_de_dias * 100, 2)

    def y(valor: float) -> float:
        return round((teto - valor) / (teto - piso) * 100, 2)

    xs = [x(dia) for dia, _ in serie]
    meios = [0.0, *((a + b) / 2 for a, b in zip(xs, xs[1:])), 100.0]
    pontos = [
        Ponto(
            x=xs[i],
            y=y(valor),
            data=dia,
            valor=valor,
            planejado=meta.valor_inicial + (meta.alvo - meta.valor_inicial) * xs[i] / 100,
            faixa_inicio=meios[i],
            faixa_largura=round(meios[i + 1] - meios[i], 3),
        )
        for i, (dia, valor) in enumerate(serie)
    ]

    linha = " ".join(f"{ponto.x},{ponto.y}" for ponto in pontos)
    meses = _primeiros_dias_dos_meses(meta.data_inicio, meta.prazo)
    intervalo = max(1, math.ceil(len(meses) / 6))

    return Evolucao(
        pontos=pontos,
        linha=linha,
        area=f"{pontos[0].x},100 {linha} {pontos[-1].x},100",
        plano=f"0,{y(meta.valor_inicial)} 100,{y(meta.alvo)}",
        y_alvo=y(meta.alvo),
        x_hoje=min(max(x(hoje), 0), 100),
        marcas_y=[Marca(y(valor), valor) for valor in marcas],
        marcas_x=[Marca(x(dia), MESES[dia.month - 1]) for dia in meses[::intervalo]],
    )


def montar_avanco_por_mes(meta: Meta, registros: list[Registro], hoje: date) -> list[Coluna]:
    """Quanto a meta andou em cada um dos últimos 12 meses."""
    if not registros or hoje < meta.data_inicio:
        return []

    # Total no fim de cada mês: o último registro do mês ou, sem ele, o anterior.
    totais: dict[tuple[int, int], float] = {}
    crescente = sorted(registros, key=lambda r: r.data)
    fim = min(hoje, meta.prazo)
    primeiro = meta.data_inicio.replace(day=1)
    partida = total = _valor_antes_de(meta, registros, primeiro)
    for mes in _primeiros_dias_dos_meses(primeiro, fim):
        chave = (mes.year, mes.month)
        do_mes = [r.valor for r in crescente if (r.data.year, r.data.month) == chave and r.data <= fim]
        total = do_mes[-1] if do_mes else total
        totais[chave] = total

    avancos = []
    anterior = partida
    for (_, mes), total in totais.items():
        avancos.append((mes, round(total - anterior, 2)))
        anterior = total
    avancos = avancos[-12:]

    maior = max(0, *(valor for _, valor in avancos))
    menor = min(0, *(valor for _, valor in avancos))
    if maior == menor:
        return []

    escala = 100 / (maior - menor)
    zero = -menor * escala
    return [
        Coluna(
            nome=MESES[mes - 1],
            mes=mes,
            valor=valor,
            base=round(zero if valor >= 0 else zero + valor * escala, 2),
            altura=round(abs(valor) * escala, 2),
            destaque=valor == maior,
        )
        for mes, valor in avancos
    ]
