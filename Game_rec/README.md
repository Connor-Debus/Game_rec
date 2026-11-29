# Game Finder — CS 319 Agentic AI Shopping Recommender

Game Finder is a Streamlit web app that uses OpenAI function calling with local Python tools to search a game catalog, enforce constraints, recommend games, compare options, and retain follow-up context.

## Run locally

### 1. Open the project

```bash
cd ~/Desktop/Game_rec
```

### 2. Activate the environment

```bash
source .venv/bin/activate
```

If `.venv` does not exist:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

### 3. Configure the API key

Create the local environment file:

```bash
cp .env.example Gamerec.env
```

Open `Gamerec.env` and replace `paste-your-key-here` with a valid key.

Never commit `Gamerec.env` or add a real key to `.env.example`.

### 4. Start the app

```bash
./.venv/bin/python -m streamlit run app.py --server.headless true --server.address 127.0.0.1 --server.port 8501
```

Open: <http://127.0.0.1:8501>

Press `Control+C` to stop the server.

## Run tests

```bash
cd ~/Desktop/Game_rec
./.venv/bin/python -m unittest -v
```

This runs 31 offline tests covering Pearson calculations, catalog tools, agent routing, constraints, follow-ups, and evaluation scenarios. It does not call OpenAI or require an API key.

## Project study guides

- [PRESENTATION_STUDY_GUIDE.md](./PRESENTATION_STUDY_GUIDE.md) — architecture, algorithms, demos, likely questions, and file map
- [PROJECT_GUIDE.md](./PROJECT_GUIDE.md) — detailed setup, evaluation, and submission notes

## Main files

| File | Purpose |
|---|---|
| `app.py` | Streamlit interface, chat, session state, and tool traces |
| `agent.py` | OpenAI agent, tool schemas, tool loop, and follow-up parsing |
| `game_tools.py` | Search, filtering, recommendation, and comparison tools |
| `recommender.py` | Pearson collaborative filtering and fallback ranking |
| `data/games.csv` | 343-row game catalog |
| `data/ratings.csv` | Synthetic example ratings |
| `test_recommender.py` | Recommendation and catalog-tool tests |
| `test_agent.py` | Agent-routing tests |
| `test_evaluation.py` | 12 offline evaluation scenarios |
| `.env.example` | Safe API configuration template |

## How it works

1. Streamlit sends the user's message and chat history to the OpenAI agent.
2. The agent selects one or more local tools.
3. Python tools search and enforce hard constraints.
4. Python performs Pearson recommendations or catalog-match fallback ranking.
5. The model explains the grounded results and does not invent catalog values.

Open the **Agent tool-call trace** expander in the app to inspect real tool calls.

## Dataset limitations

- 100 catalog entries are fictional teaching data.
- 243 additional entries are real titles with unverified or estimated attributes.
- 242 added entries currently use `PC` as their platform label.
- 243 added entries have blank ESRB values.
- Prices for added titles are rough estimates.
- Ratings are synthetic and should not be treated as real customer opinions.
- Missing specifications remain unknown rather than being guessed.

## Before submission

- [ ] Capture at least two live agent traces.
- [ ] Capture screenshots of a recommendation, comparison, follow-up, and no-match case.
- [ ] Run the 31 offline tests.
- [ ] Record at least 10 natural-language evaluation scenarios.
- [ ] Include the final report and this source package.
- [ ] Exclude `.venv/`, `__pycache__/`, `Gamerec.env`, `.streamlit/secrets.toml`, API keys, and caches.

## Windows

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example Gamerec.env
.\.venv\Scripts\python.exe -m streamlit run app.py --server.headless true --server.address 127.0.0.1 --server.port 8501
```
