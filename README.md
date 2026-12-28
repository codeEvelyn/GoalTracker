# Painel 2027

**Português** · [English](README.en.md)

App web para cumprir minhas metas de 2027: mostra quanto já avancei, se estou no
ritmo, o que falta por semana e quais caminhos ainda não tentei.

É também um projeto de estudo, parte do meu caminho para me tornar AI engineer.

![Visão geral: a meta que precisa de foco e a tabela com a situação, o progresso e o ritmo de cada meta](docs/imagens/visao-geral.png)

> Em construção. Todos os números deste repositório são de exemplo.

## O que já faz

- **Criar escrevendo:** "ler 24 livros, juntar 6 mil até outubro e treinar 3x por
  semana" vira duas metas e um hábito, com prazo, ritmo e primeiros passos. Dá para
  editar ou desfazer em um clique, e nada sai do seu computador.
- **Definir metas com detalhes:** do zero ou a partir de 20 modelos, com a prévia do
  ritmo enquanto você preenche.
- **Visão geral:** a meta que precisa de foco, os próximos passos e os hábitos de
  hoje. As metas aparecem em tabela, galeria ou quadro.
- **Vision board:** um mosaico com o que você quer viver em 2027. Dá para buscar fotos
  na web, enviar as suas ou colar com Ctrl + V, pôr legenda e ligar cada uma a uma meta,
  para ver na própria foto quanto já avançou. As mais novas aparecem na visão geral.
- **Página de cada meta:** gráfico de evolução, projeção de chegada, simulador
  "E se…", plano de ação e ideias para testar.
- **Ajudante:** os assuntos aparecem enquanto você digita, e cada um abre um guia
  completo: análise com os números da sua meta, passo a passo, exemplo e o que
  evitar. São 50 guias, de graça, e nada sai do seu computador. Quem quiser pode
  trocar por uma conversa com IA.
- **Radar do nicho:** os vídeos mais vistos do YouTube sobre o seu assunto.
- **Check da semana** e **tema claro e escuro**.

### Escrever em vez de preencher formulário

![A frase "ler 24 livros, juntar 6 mil até outubro e treinar 3x por semana" vira duas metas e um hábito](docs/imagens/criar-escrevendo.png)

### Saber se dá tempo

![Página da meta "Livros lidos", com a projeção de chegada e o gráfico comparado ao plano](docs/imagens/pagina-da-meta.png)

### Pedir ajuda sem depender de IA

![A ajudante responde "estou sem tempo para ler" com um guia e uma análise dos números da meta](docs/imagens/ajudante.png)

## Por que não usar o Notion?

O Notion guarda metas muito bem, e a interface daqui é parecida de propósito. A
diferença está no que acontece com os números: o painel já vem pronto para metas,
calcula o ritmo com código testado, projeta a data de chegada e propõe caminhos. A
visão completa está em [docs/visao.md](docs/visao.md).

## Como rodar

Precisa de Python 3.12 ou mais novo. No Windows, com PowerShell:

```powershell
git clone https://github.com/codeEvelyn/GoalTracker.git
cd GoalTracker
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Depois abra <http://127.0.0.1:8000>. O app começa no modo exemplo, com dados
inventados e como se hoje fosse 2 de julho de 2027.

## Como usar com metas reais

Copie `.env.exemplo` para `.env`, troque para `PAINEL_MODO=real` e reinicie o app.
Ele abre vazio, pronto para a sua primeira meta. O `.env`, os bancos `.db` e as fotos do
vision board estão no `.gitignore` e nunca vão para o GitHub.

O app ainda não tem login. Use só no seu computador.

### Recursos opcionais

O app funciona inteiro sem eles.

- **Radar do nicho:** precisa de uma `YOUTUBE_API_KEY` no `.env`, com a YouTube Data
  API v3 ativada. É gratuita, com um limite de buscas por dia.
- **Busca de fotos do vision board:** precisa de uma `PIXABAY_API_KEY` no `.env`. É
  gratuita e aparece na [documentação do Pixabay](https://pixabay.com/api/docs/) para quem
  entra na conta. Só a palavra buscada vai para a internet. As fotos escolhidas são
  baixadas e ficam no seu computador, com o crédito de quem fez.
- **Conversa com IA:** ponha `PAINEL_AJUDANTE=ia` e uma `ANTHROPIC_API_KEY` no `.env`.
  A API é paga por uso. Nesse modo, vão para ela a sua pergunta, as últimas mensagens da
  conversa e os dados das metas: números, motivo, nicho, plano e hábitos da semana.

## Como testar

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Os testes usam um banco em memória e respostas simuladas da IA, do YouTube e do Pixabay. Não
gastam nada nem tocam nos seus dados.

## Como o código se organiza

| Arquivo | Responsabilidade |
|---|---|
| `app/main.py` | Liga o app e junta as rotas |
| `app/rotas/` | Recebe cada pedido e devolve a página, um arquivo por assunto |
| `app/servicos.py` | Regras das metas, juntando dados e cálculos |
| `app/calculos.py` | Progresso, situação, ritmo e projeção, só com funções puras |
| `app/graficos.py` | Posições dos gráficos |
| `app/interpretar.py` | Transforma uma frase em metas e hábitos |
| `app/ler_texto.py` | Acha números, prazos e frequências em um texto |
| `app/criacao.py` | Cria, descreve e desfaz o que veio da frase |
| `app/fotos.py` | Confere, guarda e apaga as fotos do vision board |
| `app/fotos_da_web.py` | Busca fotos no Pixabay e baixa a escolhida |
| `app/busca.py` | Busca por semelhança, escrita do zero |
| `app/respostas.py` | Guias prontos e escolha da meta |
| `app/analise.py` | Transforma os números da meta em frases |
| `app/ajudante.py` | Conversa com a IA (opcional) |
| `app/youtube.py` | Busca do radar |
| `app/repositorio.py` | Único lugar com SQL |
| `app/banco.py` | Conexão, tabelas e versões do SQLite |
| `dados/` | Guias da ajudante, ideias, modelos de meta, palavras de cada assunto e dados de exemplo |

Feito com Python, FastAPI, SQLite e Jinja2, com um pouco de JavaScript puro e sem
framework de front-end.

### Como uma frase vira meta

São regras escritas à mão, sem IA:

1. Troca os números por algarismos: "vinte e quatro" vira 24 e "6 mil" vira 6000.
2. Separa os pedidos. Uma vírgula ou um "e" só separa se o que vem depois começar
   outra vontade: "segunda, quarta e sexta" continua junto.
3. De cada pedido, tira o prazo, a frequência, o ponto de partida e o alvo. O que
   sobra é o nome.
4. Acha o modelo parecido pelas palavras de `dados/assuntos.json`, que completa a
   categoria, os primeiros passos e, se faltar o número, um alvo marcado como sugestão.

O que a pessoa escreve vale mais do que o modelo. Quando só há um assunto, como "carreira"
ou "moto", o app não inventa: oferece frases prontas e o formulário já com o nome.

A taxa de acerto é medida com frases informais, em
[tests/frases_de_teste.json](tests/frases_de_teste.json). Uma frase só conta como certa
se o alvo, a unidade, a categoria, o prazo e a sugestão estiverem todos certos.

| Grupo | Acertos |
|---|---|
| Frases usadas para ajustar as regras | 146 de 146 |
| **Frases inéditas, nunca usadas para corrigir as regras** | **30 de 40** |

O segundo número é o que vale: com uma frase nova, espere que o app acerte cerca de 3 em
cada 4. Dos 10 erros, 3 são só a categoria trocada, 1 é um pedido que ele diz não ter
entendido e 6 criam algo diferente do que a pessoa quis. É por isso que existem a prévia
e o desfazer. As frases são todas da mesma autoria, então falta medir com as de pessoas
de verdade.

**O que ainda erra:** um pedido dividido em dois verbos ("começar na academia e ir 3
vezes por semana"), um número que só descreve ("reserva de 6 meses de salário"), a
unidade que não se repete ("juntar 2 mil até março e 5 mil até julho") e períodos como
"por semestre".

### Como a ajudante escolhe a resposta

1. Tira acentos e palavras vazias e corta cada palavra no radical: "estudando" e
   "estudo" viram `estud`.
2. Dá mais peso às palavras raras (IDF) e às que aparecem no título.
3. Se a melhor resposta combinar bem, abre o guia. Na dúvida, pergunta "Você quis
   dizer…". Se não houver nada parecido, diz que não sabe.
4. Enquanto a pessoa digita, a última palavra pode estar pela metade: "mot" já
   encontra "motivação".

O guia é o mesmo para todo mundo, mas o bloco "No seu caso" não: ele é escrito a
partir do histórico da meta, em `app/analise.py`.

A qualidade é medida, e não suposta: [tests/perguntas_de_teste.json](tests/perguntas_de_teste.json)
tem 61 perguntas escritas de um jeito informal, com a resposta esperada.

| Medida | Resultado |
|---|---|
| Resposta certa em primeiro lugar | 54 de 61 |
| Resposta certa entre as três primeiras | 60 de 61 |
| Acertos quando a ajudante abre o guia direto | 46 de 49 |

As perguntas foram escritas por quem fez as respostas, então o número é otimista. O
próximo passo é trocar parte delas por perguntas de pessoas de verdade.

**Limite conhecido:** a busca compara palavras, e não significados. Se a pergunta usar
um termo que nenhuma resposta tem, ela não encontra. O caminho natural seria usar
embeddings, medindo com as mesmas perguntas se compensa.

### Decisões sobre a conversa com IA

- **A IA não faz contas.** Ela recebe progresso, ritmo e projeção já calculados.
- **A resposta tem formato fixo** (structured outputs): um texto e uma lista de
  ações, que viram cartões com botão.
- **A pessoa decide.** O código confere cada sugestão e só grava com um clique.

## Próximos passos

- Timer de estudo que soma as horas à meta sozinho
- Estante e leitor de livros gratuitos
- Mais guias, a partir de perguntas reais
- Revisão da semana
- Publicação online, com login

A lista completa está em [docs/ideias.md](docs/ideias.md).
