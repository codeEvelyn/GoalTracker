"""Configuração do app, lida do arquivo .env.

Existem dois modos, para dados de exemplo e dados reais nunca se misturarem:

    exemplo  (padrão) banco de demonstração, como se hoje fosse 2 de julho de 2027
    real     seu banco, com a data de hoje de verdade
"""

import os
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).parent.parent
load_dotenv(RAIZ / ".env")

MODO = os.getenv("PAINEL_MODO", "exemplo")
if MODO not in ("exemplo", "real"):
    raise ValueError(f'PAINEL_MODO deve ser "exemplo" ou "real", e não "{MODO}".')

MODO_EXEMPLO = MODO == "exemplo"

PASTA_DADOS = RAIZ / "dados"
CAMINHO_BANCO = PASTA_DADOS / ("exemplo.db" if MODO_EXEMPLO else "painel.db")
PASTA_FOTOS = PASTA_DADOS / ("fotos-exemplo" if MODO_EXEMPLO else "fotos")

# A ajudante funciona de dois jeitos:
#     pronta  (padrão) escolhe entre respostas prontas, sem sair do computador
#     ia      conversa com uma IA pela internet, o que precisa de chave e é pago
AJUDANTE = os.getenv("PAINEL_AJUDANTE", "pronta")
if AJUDANTE not in ("pronta", "ia"):
    raise ValueError(f'PAINEL_AJUDANTE deve ser "pronta" ou "ia", e não "{AJUDANTE}".')
AJUDANTE_COM_IA = AJUDANTE == "ia"

# Serviços externos. As chaves ficam só no .env, que nunca vai para o GitHub.
# A chave da ajudante (ANTHROPIC_API_KEY) é lida direto pela biblioteca dela.
MODELO_DA_AJUDANTE = os.getenv("PAINEL_MODELO", "claude-opus-5-6")  # só no modo "ia"
CHAVE_DO_YOUTUBE = os.getenv("YOUTUBE_API_KEY", "")
CHAVE_DO_PIXABAY = os.getenv("PIXABAY_API_KEY", "")


def obter_hoje() -> date:
    """O "hoje" das metas. No modo exemplo, é sempre o mesmo dia."""
    return date(2027, 7, 2) if MODO_EXEMPLO else date.today()


def obter_pasta_de_fotos() -> Path:
    return PASTA_FOTOS
