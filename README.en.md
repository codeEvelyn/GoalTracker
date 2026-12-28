# Painel 2027

[Português](README.md) · **English**

A web app to help me reach my 2027 goals. It shows how far I have come, whether I am on
pace, how much is left per week and which paths I have not tried yet.

It is also a study project, part of my path to becoming an AI engineer. The interface is
in Brazilian Portuguese.

![Overview: the goal that needs focus and a table with the status, progress and pace of each goal](docs/imagens/visao-geral.png)

> Work in progress. Every number in this repository is sample data.

## What it does

- **Create by writing:** "ler 24 livros, juntar 6 mil até outubro e treinar 3x por semana"
  (read 24 books, save 6 thousand by October and work out 3 times a week) becomes two
  goals and one habit, with deadlines, pace and first steps. You can edit or undo it.
- **Goal page:** progress chart, projected finish date, a "what if…" simulator, an action
  plan and ideas to try.
- **Vision board:** a photo mosaic of what you want for the year. Search the web, upload
  or paste photos and link each one to a goal, so the photo shows your progress.
- **Helper:** 50 ready-made guides plus an analysis of your own numbers, free and offline.
  A chat with an AI model is optional and off by default.
- **Weekly habits**, **niche radar** (most viewed YouTube videos on your topic) and
  **light and dark themes**.

![One sentence becoming two goals and one habit](docs/imagens/criar-escrevendo.png)

![Goal page with the projected finish date and the progress chart compared to the plan](docs/imagens/pagina-da-meta.png)

## Technical highlights

- **Rules before AI, with measured accuracy.** The sentence parser is plain Python and
  regular expressions. It gets 146 of 146 sentences right in the set used to tune it, and
  **30 of 40 in a held-out set that was never used to fix the rules**. The second number is
  the honest one, so the app always shows a preview and an undo button.
- **Search written from scratch.** The helper finds the right guide with word stems and
  rarity weights (IDF), and says so when it is not sure.
- **Pure functions for the math.** Pace, status and projection never read the clock or the
  database, so tests can simulate any day of the year.
- **Local and private by default.** Goals live in a SQLite file and photos in a folder,
  both ignored by Git. Forms sent by other websites are rejected.
- **Server-rendered pages** with FastAPI and Jinja2, and a small amount of plain
  JavaScript. No front-end framework.

## Run it

You need Python 3.12 or newer. On Windows, with PowerShell:

```powershell
git clone https://github.com/codeEvelyn/GoalTracker.git
cd GoalTracker
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Then open <http://127.0.0.1:8000>. The app starts with sample data. To use your own
goals, copy `.env.exemplo` to `.env` and set `PAINEL_MODO=real`.

There is no login yet, so run it only on your own computer.

## Run the tests

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Tests use an in-memory database and simulated responses from the external services. They
cost nothing and never touch your data.

The [Portuguese README](README.md) explains how the parser and the helper work in more
detail, including what they still get wrong.
