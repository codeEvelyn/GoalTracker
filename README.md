# GoalTracker

Write a goal the way you would say it. GoalTracker turns the sentence into goals and
habits, tells you whether you are on pace, and projects the day you will get there.

![Overview: the goal that needs focus and a table with the status, progress and pace of each goal](docs/imagens/visao-geral.png)

I built it for my own 2027 goals and as part of my path to becoming an AI engineer. The
interface is in Brazilian Portuguese, where the app is called *Painel 2027*. All the data in
this repository is sample data.

## Features

- **Create by writing.** "Ler 24 livros, juntar 6 mil até outubro e treinar 3x por semana"
  (read 24 books, save 6 thousand by October and work out 3 times a week) becomes two goals
  and one habit, with a live preview and an undo button.
- **Know if you will make it.** Each goal has a progress chart against the plan, the pace
  you need, a projected finish date and a "what if…" simulator.
- **Vision board.** A photo mosaic for the year. Search the web, upload or paste photos, and
  link each one to a goal so the photo shows your progress.
- **Helper that works without AI.** 50 guides, found by a search engine written from scratch,
  plus an analysis of your own numbers. An AI chat is available but off by default.
- **Overview** with the goal that needs focus, next steps and today's habits, as a table, a
  gallery or a board.
- **Niche radar** with the most viewed YouTube videos on your topic.
- **Light and dark themes**, on desktop and mobile.

![One sentence becoming two goals and one habit, in the live preview](docs/imagens/criar-escrevendo.png)

![Goal page with the projected finish date and the progress chart compared to the plan](docs/imagens/pagina-da-meta.png)

![The helper answering "I have no time to read" with a guide and an analysis of the goal](docs/imagens/ajudante.png)

## Quick start

You need Python 3.12 or newer. On Windows, with PowerShell:

```powershell
git clone https://github.com/codeEvelyn/GoalTracker.git
cd GoalTracker
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000>. The app starts in sample mode, as if today were July 2, 2027.

To track your own goals, copy `.env.exemplo` to `.env`, set `PAINEL_MODO=real` and restart
the app. Your `.env`, database and photos are ignored by Git. There is no login yet, so run
it only on your own computer.

### Optional services

Everything above works without them. Each key goes in `.env`.

| Service | Key | Cost | What it adds |
|---|---|---|---|
| Pixabay | `PIXABAY_API_KEY` | Free | Photo search in the vision board |
| YouTube Data API v3 | `YOUTUBE_API_KEY` | Free, with a daily limit | Niche radar |
| Anthropic API | `ANTHROPIC_API_KEY` and `PAINEL_AJUDANTE=ia` | Paid per use | AI chat in the helper |

With the AI chat on, your question, the recent messages and your goal data are sent to the
API. With the photo search, only the search term is sent.

## How it works

Built with Python, FastAPI, SQLite and Jinja2, plus a little plain JavaScript. There is no
front-end framework and no ORM.

### From a sentence to goals

The parser is made of hand-written rules, with no AI involved:

1. Turn written numbers into digits: "vinte e quatro" becomes 24, and "6 mil" becomes 6000.
2. Split the requests. A comma or an "e" (and) only splits when a new intention follows, so
   "segunda, quarta e sexta" (Monday, Wednesday and Friday) stays together.
3. Take the deadline, the frequency, the starting point and the target out of each request.
   What is left is the name.
4. Find the closest template, which fills in the category, the first steps and, if there is
   no number, a target clearly marked as a suggestion.

What the person writes always wins over the template. If there is only a topic, such as
"carreira" (career), the app offers ready-made sentences instead of guessing.

Accuracy is measured with informal sentences. One counts as correct only if the target, unit,
category, deadline and suggestion are all right.

| Test set | Correct |
|---|---|
| Sentences used to tune the rules | 146 of 146 |
| **Held-out sentences, never used to fix the rules** | **30 of 40** |

The second number is the one that matters: expect about 3 out of 4 on a new sentence. That is
why the preview and the undo button exist. All the sentences come from a single author, so
the next step is to measure with other people's.

### How the helper finds an answer

1. Remove accents and common words, and cut each word to its stem.
2. Give more weight to rare words (IDF) and to words in the title.
3. Open the guide if the match is strong. If not, ask "Did you mean…?" or admit that there is
   no answer.

| 61 informal questions | Correct |
|---|---|
| Right guide in first place | 54 of 61 |
| Right guide in the top three | 60 of 61 |
| Right when the helper opens a guide directly | 46 of 49 |

The questions and the guides come from the same author, so these numbers are optimistic. The
search also compares words, not meanings. Embeddings are the natural next experiment, measured with the
same questions.

### Design decisions

- **Rules before AI.** The app is free and private by default, and the measured accuracy
  shows where a model would actually help.
- **The AI never does math.** In the optional chat, it receives the progress and the pace
  already calculated, and answers in a fixed format with structured outputs.
- **People decide.** Nothing the AI suggests is saved without a click.
- **Pure functions for the math.** They never read the clock or the database, so the tests can
  simulate any day of the year.
- **Versioned database.** Each schema change is a new step, applied without losing data.

### Project structure

| Path | Responsibility |
|---|---|
| `app/rotas/` | Routes, one file per subject |
| `app/interpretar.py`, `app/ler_texto.py` | From a sentence to goals and habits |
| `app/calculos.py` | Progress, status, pace and projection |
| `app/servicos.py` | Goal rules, joining data and calculations |
| `app/busca.py`, `app/respostas.py` | Search engine and the helper's guides |
| `app/analise.py` | Turns a goal's numbers into sentences |
| `app/repositorio.py`, `app/banco.py` | The only place with SQL, and the schema versions |
| `app/fotos.py`, `app/fotos_da_web.py` | Vision board photos and the web search |
| `dados/` | Guides, templates, keywords and sample data |

The code, comments and planning notes are in Portuguese.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest
```

They use an in-memory database and simulated external services, so they cost nothing and never
touch your data.

## Roadmap

- Study timer that adds the hours to the goal by itself
- Bookshelf and a reader for free books
- Weekly review
- Online version, with login
