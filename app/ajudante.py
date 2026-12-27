"""Conversa com a IA.

O caminho é este:

    1. montar_contexto junta os números das metas, já calculados pelo app
    2. perguntar envia o contexto e a pergunta para a API da Anthropic
    3. a resposta volta em um formato fixo: um texto e uma lista de sugestões

A IA nunca mexe no banco. Ela só sugere, e a pessoa aceita ou dispensa na tela.
E ela não faz conta: recebe progresso e ritmo prontos, calculados com testes.
"""

import json
from datetime import date

from pydantic import BaseModel, Field, ValidationError

from app import formatos
from app.config import MODELO_DA_AJUDANTE
from app.modelos import Acao, Mensagem, Registro
from app.servicos import LinhaDaSemana, ResumoMeta

INSTRUCOES = """\
Você é a ajudante do Painel 2027, um app para a pessoa cumprir as metas do ano.
Seu trabalho é ajudar a decidir o próximo passo e propor caminhos que ela talvez
ainda não tenha pensado.

Como responder
- Escreva em português do Brasil, de forma direta e gentil, em até uns três
  parágrafos curtos. Use texto simples, sem markdown.
- Use só os números que estão em <dados_do_painel>. Eles já vêm calculados: não
  refaça as contas e não invente valores. Se faltar um dado, diga qual.
- Você não acessa a internet nem as redes sociais. Não afirme que pesquisou e não
  cite tendências ou números de audiência como se fossem atuais.
- Em metas de dinheiro, ajude a organizar e a poupar, sem indicar investimentos.
  Em metas de saúde, nada de dietas ou treinos extremos.

Sugestões
- Proponha de zero a quatro ações, só quando ajudarem a responder.
- Cada ação deve ser pequena, concreta e possível de marcar como feita.
- Leve em conta o motivo, o nicho e o histórico da meta. Prefira ângulos novos e
  não repita o que já está no plano.
- Em "meta", use exatamente um dos "id" das metas. Em "prazo", use uma data entre
  hoje e o prazo da meta, ou null.
- A pessoa decide o que entra no plano. Não diga que você já adicionou algo.
"""

MENSAGENS_LEMBRADAS = 20  # as últimas dez perguntas, com as respostas


class SugestaoDaIA(BaseModel):
    meta: str
    titulo: str = Field(description="A ação, começando por um verbo no infinitivo.")
    porque: str = Field(description="Em uma frase, por que isso ajuda esta meta.")
    prazo: date | None


class Resposta(BaseModel):
    """Formato que a API é obrigada a seguir."""

    texto: str
    sugestoes: list[SugestaoDaIA]


class ErroDaAjudante(Exception):
    """Algo impediu a resposta. O texto do erro é mostrado na tela."""


def montar_contexto(
    metas: list[tuple[ResumoMeta, list[Registro], list[Acao]]],
    semana: list[LinhaDaSemana],
    hoje: date,
) -> str:
    """Tudo o que a IA fica sabendo sobre a pessoa, em JSON."""
    return json.dumps(
        {
            "hoje": hoje.isoformat(),
            "metas": [
                {
                    "id": resumo.meta.slug,
                    "nome": resumo.meta.nome,
                    "motivo": resumo.meta.motivo,
                    "nicho": resumo.meta.nicho,
                    "unidade": resumo.meta.unidade,
                    "valor_inicial": resumo.meta.valor_inicial,
                    "atual": resumo.atual,
                    "alvo": resumo.meta.alvo,
                    "prazo": resumo.meta.prazo.isoformat(),
                    "situacao": resumo.situacao.rotulo,
                    "progresso": formatos.formatar_porcentagem(resumo.progresso),
                    "esperado_hoje": formatos.formatar_porcentagem(resumo.esperado),
                    "para_chegar_la": resumo.ritmo_em_texto,
                    "chegada_no_ritmo_atual": resumo.projecao.isoformat() if resumo.projecao else None,
                    "ultimos_registros": {r.data.isoformat(): r.valor for r in registros[:6]},
                    "plano": [{"acao": acao.titulo, "feita": acao.feita} for acao in acoes],
                }
                for resumo, registros, acoes in metas
            ],
            "habitos_desta_semana": {
                linha.habito.nome: f"{linha.total} de {linha.habito.vezes_por_semana}"
                for linha in semana
            },
        },
        ensure_ascii=False,
    )


def perguntar(pergunta: str, contexto: str, anteriores: list[Mensagem], cliente=None) -> Resposta:
    """Envia a pergunta e devolve a resposta. Lança ErroDaAjudante se não der certo."""
    # O import fica aqui porque a biblioteca demora alguns segundos para
    # carregar. No topo do arquivo, ela atrasaria a abertura do app inteiro.
    import anthropic

    conversa = [
        {"role": "user" if m.autor == "pessoa" else "assistant", "content": m.texto}
        for m in anteriores[-MENSAGENS_LEMBRADAS:]
    ]
    # Os números vão junto da pergunta nova, e não no histórico: eles mudam.
    conversa.append(
        {
            "role": "user",
            "content": f"<dados_do_painel>\n{contexto}\n</dados_do_painel>\n\n{pergunta}",
        }
    )

    try:
        cliente = cliente or anthropic.Anthropic(timeout=120)
        resposta = cliente.beta.messages.parse(
            model=MODELO_DA_AJUDANTE,
            max_tokens=16000,
            system=INSTRUCOES,
            messages=conversa,
            output_format=Resposta,
            output_config={"effort": "medium"},
            # Se o modelo recusar por engano, a API tenta outro sozinha.
            fallbacks="default",
            betas=["server-side-fallback-2026-07-01"],
        )
    except ValidationError as erro:
        raise ErroDaAjudante("A resposta veio incompleta. Tente de novo.") from erro
    except TypeError as erro:
        # É assim que a biblioteca avisa que não achou nenhuma chave ou login.
        if "authentication" not in str(erro):
            raise
        raise ErroDaAjudante("A ajudante ainda não está ligada: falta configurar o acesso à API.") from erro
    except anthropic.AuthenticationError as erro:
        raise ErroDaAjudante("A chave da API não foi aceita. Confira o arquivo .env.") from erro
    except anthropic.RateLimitError as erro:
        raise ErroDaAjudante("Muitas perguntas seguidas. Espere um minuto e tente de novo.") from erro
    except anthropic.APIConnectionError as erro:
        raise ErroDaAjudante("Não consegui falar com a API. Confira a internet.") from erro
    except anthropic.APIStatusError as erro:
        raise ErroDaAjudante(f"A API devolveu um erro ({erro.status_code}): {erro.message}") from erro

    if resposta.stop_reason == "refusal":
        raise ErroDaAjudante("A ajudante não pôde responder a isso. Tente perguntar de outro jeito.")
    if resposta.stop_reason != "end_turn" or resposta.parsed_output is None:
        raise ErroDaAjudante("A resposta veio incompleta. Tente de novo.")
    return resposta.parsed_output


def conferir_sugestoes(resposta: Resposta, resumos: list[ResumoMeta], hoje: date) -> list[dict]:
    """Descarta sugestão de meta que não existe e prazo fora do período.

    O formato fixo garante os campos certos, mas não que o conteúdo faça sentido.
    """
    metas = {resumo.meta.slug: resumo.meta for resumo in resumos}
    conferidas = []
    for sugestao in resposta.sugestoes:
        meta = metas.get(sugestao.meta)
        if meta is None or not sugestao.titulo.strip():
            continue
        prazo = sugestao.prazo
        conferidas.append(
            {
                "meta_id": meta.id,
                "titulo": sugestao.titulo.strip()[:200],
                "porque": sugestao.porque.strip(),
                "prazo": prazo if prazo and hoje <= prazo <= meta.prazo else None,
            }
        )
    return conferidas
