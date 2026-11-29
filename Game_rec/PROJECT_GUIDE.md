# Game Finder Project Guide

This guide explains what the project does, how its parts work together, how to
run and test it, and what to prepare for the course submission. The main
[README.md](./README.md) remains the quick setup reference.

## 1. What the project does

Game Finder is a conversational shopping recommender for video games. A user
describes what they want in ordinary language, such as:

> Find a cozy Nintendo Switch game under $30.

An OpenAI model interprets the request and can call Python tools to search,
filter, recommend, or compare games in the local catalog. The Python code
enforces supported constraints and calculates recommendation scores. The model
then explains the results using the tool output.

The model does not have direct authority to invent catalog facts. If no games
meet the hard constraints, the intended behavior is to say that none qualify
and ask which constraint the user wants to change.

## 2. How the parts fit together

```text
User
  |
  v
Streamlit interface (app.py)
  |-- reads games.csv and ratings.csv
  |-- keeps chat and this session's ratings in memory
  |-- sends the request and conversation to the agent
  v
OpenAI agent (agent.py)
  |-- interprets the request
  |-- chooses one or more declared tools
  |-- receives tool results and writes the response
  v
Local Python tools (game_tools.py)
  |-- search/filter/compare catalog entries
  |-- request personalized or preference-based rankings
  v
Recommendation logic (recommender.py)
  |-- computes Pearson similarity and rating predictions
  |-- ranks catalog matches when collaborative filtering is unavailable
  |
  v
Results and tool-call trace shown in Streamlit
```

The agent may make multiple tool calls in a turn. Recommendation-style
requests are routed through `recommend_games` first, so the recommendation
logic—not a general catalog search—determines the candidate results. The
application records the calls and displays them in the **Agent tool-call
trace** expander, and labels whether recommendations used Pearson or the
catalog-match fallback. The agent's tool loop is limited to six model-response
steps per turn.

## 3. Main project components

- `app.py` is the Streamlit web interface. It loads local CSV data and secrets,
  shows the chat, lets a user rate games, and displays tool traces. Chat and
  ratings are held in Streamlit session state; they are not saved to a database
  and may be lost when the session ends.
- `agent.py` declares the model's available tools and instructions, calls the
  OpenAI API, executes requested local tools, and returns the response plus a
  readable trace. The default model is `gpt-4o-mini`; `OPENAI_MODEL` can
  override it.
- `game_tools.py` implements deterministic catalog search, hard filtering,
  comparisons, and recommendation orchestration.
- `recommender.py` implements Pearson user-based collaborative filtering,
  predicted ratings, a preference-match fallback, and neighbor details for the
  sidebar.
- `data/games.csv` is the product catalog. Its fields include game ID, title,
  platforms, genre, release year, price, player modes, ESRB rating, and
  description.
- `data/ratings.csv` contains example ratings keyed by user and game ID.
- `seed_data.py` generates the original 321 fictional games and synthetic
  ratings. **Do not run it casually:** it overwrites both CSV files, including
  the expanded catalog and any manual data corrections.
- `test_recommender.py` contains offline unit tests for recommendation
  calculations and catalog tools.
- `requirements.txt` lists the Python libraries needed by the application.
- `Gamerec.env` or `.env` holds the local OpenAI API key. Both are ignored by
  Git and must remain private.

## 4. What the four tools do

1. **`search_games`** searches title, genre, platform, and description text. A
   multiword query requires each word to match somewhere in those fields.
2. **`filter_games`** enforces supported constraints: platform, genre, maximum
   price, player mode, and maximum ESRB rating. A game with unknown data is not
   treated as if the requirement were satisfied.
3. **`recommend_games`** applies supported hard filters first, then ranks the
   qualifying candidates using Pearson predictions when possible, or a simple
   catalog-match fallback otherwise.
4. **`compare_games`** returns the known catalog fields for the requested game
   IDs. Unknown IDs are omitted.

The agent chooses tools based on the request. For example, a "what should I
buy?" request should use `recommend_games`; a request to compare named options
should use `compare_games`. A multi-step workflow can search for candidates and
then compare a few of them.

## 5. Recommendation method

### Pearson user-based collaborative filtering

The application compares the current user's ratings with synthetic sample
profiles. It calculates Pearson correlation using games both profiles rated.
At least two shared games are needed for a correlation, and constant rating
patterns do not produce a defined correlation. Only positive-correlation
neighbors are used.

The neighbor weight discounts profiles with little rating overlap:

```text
neighbor weight = Pearson correlation * min(shared games / 5, 1)
```

The five highest-weight neighbors are considered. For an eligible game the
user has not rated, the application adjusts the user's average rating by the
neighbors' weighted, mean-centered ratings for that game. It clamps the
prediction to the 1-to-5 rating scale and sorts recommendations by predicted
rating. A missing rating means "not rated," not zero.

In the current app, the user must rate at least two games before this
collaborative-filtering path is attempted. Even then, it may not yield a
prediction if no suitable neighbors rated eligible games.

For recommendation-style chat requests, the app calls the recommender first.
The method label beneath the response and the trace entry show whether the
result used Pearson (`pearson_user_based`), fell back to catalog matching
(`catalog_match_no_pearson_neighbors`), or found no eligible products. Searches
and comparisons remain separate operations and do not automatically apply
Pearson ranking.

### Catalog-match fallback

When Pearson predictions are unavailable, the app returns games that pass the
hard filters and applies a basic preference-match ranking. The current
recommendation fallback scores a genre match and a platform match, then breaks
ties by title. Because genre and platform are already used as hard filters when
specified, this fallback may mostly be a title ordering rather than a strong
personalized ranking. It should be described honestly as a catalog match, not a
learned prediction.

## 6. Data and limitations

The project README reports 343 catalog rows. The original 100 entries and
sample ratings are synthetic teaching data. The additional 243 entries are real
game titles, but their attributes have not been verified against store or
publisher sources:

- Many added entries are marked as available on PC regardless of actual
  platform availability.
- Added prices are estimates based on release year, not verified current
  prices.
- Added ESRB ratings are blank.
- Added titles do not have sample ratings, so they generally cannot receive a
  Pearson prediction.

These limitations can make platform and price filters misleading. Before
presenting recommendations as accurate real-world shopping advice, verify the
data, record its sources, document cleaning/preprocessing, and represent
unknown values as unknown. Do not claim that synthetic ratings represent real
customers or popularity.

## 7. Run the application

### First-time setup on macOS or Linux

From Terminal:

```bash
cd ~/Desktop/Game_rec
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Make sure `Gamerec.env` in the project folder contains your own private key:

```dotenv
OPENAI_API_KEY=your-openai-api-key
```

The application reads `Gamerec.env` automatically. Do not post the key in chat,
add it to a report, or commit it to source control. API requests require
internet access and may incur OpenAI usage charges.

Start the app:

```bash
streamlit run app.py
```

Open the local URL printed in the terminal, usually
<http://localhost:8501>. Keep the terminal open while using the app. Stop it
with **Control+C**.

### First-time setup on Windows PowerShell

```powershell
cd "$HOME\Desktop\Game_rec"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
notepad Gamerec.env
```

In Notepad, put your key on one line as `OPENAI_API_KEY=your-openai-api-key`,
save the file, then return to PowerShell and start the app:

```powershell
streamlit run app.py
```

Open the URL shown in the terminal, usually
<http://localhost:8501>. Press **Ctrl+C** in that terminal to stop the app.

### If the original terminal is unavailable

On macOS/Linux, identify the process listening on Streamlit's default port:

```bash
lsof -nP -iTCP:8501 -sTCP:LISTEN
```

On Windows Command Prompt:

```bat
netstat -ano | findstr :8501
```

On Windows PowerShell:

```powershell
Get-NetTCPConnection -LocalPort 8501 -State Listen
```

Use the PID reported for the Streamlit listener to stop that process:

```bash
kill <PID>
```

```powershell
Stop-Process -Id <PID>
```

Replace `<PID>` with the process ID number; do not type the angle brackets. On
Windows, `taskkill /PID <PID> /F` is an alternative if a normal stop does not
work. Check that the PID belongs to the Streamlit process before stopping it.

## 8. Test the project

With the virtual environment activated, run the offline unit tests:

```bash
python -m unittest -v
```

These tests do not call OpenAI and do not need the API key. They cover such
things as Pearson correlation, rating bounds, filters, search, comparison, and
the no-results behavior. The repository currently reports 14 unit tests.

Unit tests are not the same as the assignment's natural-language evaluation.
The assignment still calls for at least 10 end-to-end scenarios, with results
recorded for constraint satisfaction, relevance, tool correctness, grounding,
and reliability.

## 9. How to demonstrate the app

For a clear demonstration:

1. Start the app and show the catalog and rating controls.
2. Ask for a recommendation with multiple hard constraints, such as a
   platform, genre, and budget.
3. Expand **Agent tool-call trace** and explain which local tools were called
   and why. Capture complete traces as evidence.
4. Rate at least two games, then request recommendations again to demonstrate
   the personalized path if suitable sample neighbors and unrated games exist.
5. Ask a follow-up that changes a preference or asks to compare two results.
   Explain that conversation context is kept only for the current Streamlit
   session.
6. Include a case with no qualifying products and show that the app does not
   silently relax a hard constraint.
7. Be transparent about unverified catalog fields and synthetic ratings.

## 10. Assignment submission checklist

Check the instructor's exact prompt and rubric as the final authority. The
project README identifies these expected areas:

- [ ] At least 100 products with useful comparison attributes.
- [ ] Data sources, synthetic data, and cleaning/preprocessing documented.
- [ ] At least three usable tools and a real workflow with at least two tool
  calls; include at least two complete traces or annotated screenshots.
- [ ] A working web interface for requests, recommendations, comparisons,
  explanations, and follow-ups.
- [ ] Follow-up context demonstrated.
- [ ] At least 10 natural-language evaluation scenarios, including simple
  requests, multiple constraints, budgets, conflicts, missing data, follow-ups,
  and multi-tool workflows.
- [ ] Evaluation results recorded for constraint satisfaction, relevance, tool
  selection, explanation grounding, and reliability.
- [ ] Evidence that the app returns enough qualifying results when available
  and never silently relaxes hard constraints.
- [ ] A report covering the problem, architecture, data/preprocessing, agent and
  tools, algorithm, interface and interactions, test methods/results,
  limitations/improvements, team contributions, and AI-assistance disclosure.
- [ ] A presentation covering the architecture, tool execution, algorithm,
  recommendation behavior, multi-step workflows, follow-ups, evaluation, and
  each member's contribution.

The README summarizes the rubric categories as dataset/database (10 points),
interface/conversation (10), agent/tool calling (25),
recommendation/personalization (15), testing/evaluation (15),
presentation/demo (15), and report/documentation (10). Verify the point values
against the actual course rubric.

## 11. Important safety and maintenance notes

- Never commit `Gamerec.env`, `.env`, or any API key. If a key is exposed,
  revoke it and replace it with a new one.
- Do not run `python seed_data.py` unless you intend to replace both CSV files
  with the original synthetic dataset.
- Keep hard constraints separate from soft preferences. A budget, platform, or
  other explicit requirement should not be silently relaxed.
- Do not describe synthetic ratings as real users' opinions or real popularity.
- Keep track traces and evaluation evidence with the project report, but remove
  secrets and personal information from screenshots.
