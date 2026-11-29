# Presentation Study Guide — Game Finder

Use this guide to explain the project in a live presentation and to know exactly where each implementation detail lives.

## 1. Project in one sentence

Game Finder is a Streamlit web application that uses an OpenAI function-calling agent to translate natural-language game requests into local Python tool calls, hard filtering, ranking, collaborative-filter predictions, comparisons, explanations, and follow-up responses.

## 2. Short presentation pitch

> Unlike a fixed search box, the agent interprets the user's request and chooses tools dynamically. Search and filters retrieve and constrain data, the recommender performs deterministic calculations in Python, and the OpenAI model combines tool observations into a grounded response. The interface maintains the conversation and user ratings during the Streamlit session.

## 3. Architecture

```text
User browser
    |
    v
Streamlit UI (app.py)
    |  - stores chat and ratings in session state
    |  - loads CSV data
    |  - sends conversation to agent
    v
OpenAI function-calling agent (agent.py)
    |  - interprets natural language
    |  - selects tools
    |  - coordinates multiple calls
    v
Python tools (game_tools.py)
    |  - search_games
    |  - filter_games
    |  - recommend_games
    |  - compare_games
    v
CSV catalog and ratings
    |  - data/games.csv
    |  - data/ratings.csv
    v
Deterministic recommendation logic (recommender.py)
```

## 4. File map

| File | Responsibility | Be ready to explain |
|---|---|---|
| [app.py](app.py) | Streamlit interface and session state | Page setup, CSV loading, chat, sidebar ratings, secret loading, tool-trace display |
| [agent.py](agent.py) | OpenAI function-calling workflow | System prompt, tool schemas, tool-routing loop, hard-constraint extraction, traces, failure handling |
| [game_tools.py](game_tools.py) | Local deterministic catalog tools | Search, hard filtering, comparison, recommendation orchestration |
| [recommender.py](recommender.py) | Recommendation algorithms | Pearson similarity, prediction formula, fallback ranking |
| [seed_data.py](seed_data.py) | Recreates the original 100 fictional games | Synthetic catalog and synthetic ratings |
| [data/games.csv](data/games.csv) | Product catalog | Catalog fields and known data-quality limitations |
| [data/ratings.csv](data/ratings.csv) | Synthetic ratings | User/game/rating rows; missing means unrated |
| [test_recommender.py](test_recommender.py) | Offline recommender/tool tests | Pearson and hard-filter behavior |
| [test_agent.py](test_agent.py) | Mocked agent-routing tests | Tool routing and forced recommendation behavior |
| [test_evaluation.py](test_evaluation.py) | Assignment-oriented offline scenarios | Constraints, follow-ups, no-match, comparison, and multi-step cases |
| [README.md](README.md) | Setup and overview | Run commands, tests, submission cleanup |
| [PROJECT_GUIDE.md](PROJECT_GUIDE.md) | Detailed project and demo documentation | Architecture, algorithm, evaluation ideas, demo flow |

## 5. What happens when the user sends a message

1. Streamlit receives the message in [app.py](app.py).
2. The prompt is appended to Streamlit session chat history.
3. The app loads the catalog and synthetic ratings from CSV files.
4. [run_agent](agent.py) creates the OpenAI client and builds a conversation containing:
   - the system prompt,
   - prior chat messages,
   - the current request.
5. The agent receives four tool definitions.
6. OpenAI decides whether to answer directly or call one or more tools.
7. [agent.py](agent.py) dispatches each tool call to a local Python function in [game_tools.py](game_tools.py).
8. Tool observations are appended to the conversation.
9. The agent receives those observations and writes a grounded final answer.
10. Streamlit displays the answer and a readable tool trace.

Key code area: [app.py](app.py), the chat-input block; [agent.py](agent.py), `run_agent`.

## 6. Why this is agentic

It differs from a fixed search–filter–rank screen because:

- the LLM interprets natural language,
- the LLM chooses tools rather than following only a hard-coded UI path,
- the workflow can involve multiple tool calls,
- tool observations are fed back into the model,
- prior conversation context remains available,
- follow-up constraints are carried across turns.

The numerical recommendation result is still produced by Python, not invented by the model.

## 7. Tool descriptions

### `search_games`

Searches title, genre, platform, and description text.

- Every supplied search term must appear somewhere in the searchable fields.
- Results are limited to 25 entries.
- This is discovery, not a hard-filter engine.

Key code: [game_tools.py](game_tools.py), `search_games`.

### `filter_games`

Applies hard constraints:

- platform,
- genre,
- maximum price,
- player mode,
- maximum ESRB level.

Important behavior:

- Xbox labels are not split incorrectly around `|`.
- Missing ESRB data is not treated as a match for a restricted ESRB request.
- An empty result means no item passed every hard constraint.

Key code: [game_tools.py](game_tools.py), `filter_games`.

### `recommend_games`

First applies hard constraints. It then chooses one of three outcomes:

- **Pearson user-based:** two or more user ratings and a qualifying positive neighbor can produce predictions.
- **Catalog-match fallback:** the user lacks enough ratings or positive neighbors.
- **No match:** no candidate passed the hard constraints.

Key code: [game_tools.py](game_tools.py), `recommend_games`.

### `compare_games`

Retrieves known catalog attributes for requested game IDs.

- Unknown IDs are ignored.
- The tool does not invent missing values.

Key code: [game_tools.py](game_tools.py), `compare_games`.

## 8. Pearson collaborative filtering

The user can rate at least two games. The system compares that rating vector with each synthetic sample profile.

### Pearson similarity

The implementation uses only games rated by both profiles:

```text
common_games = intersection(user_ratings, neighbor_ratings)
pearson = sum((user_i - user_mean) * (neighbor_i - neighbor_mean))
          / sqrt(sum((user_i - user_mean)^2) * sum((neighbor_i - neighbor_mean)^2))
```

Requirements:

- at least two shared games,
- non-zero variance in both profiles,
- positive similarity.

Constant rating profiles return no similarity.

Key code: [recommender.py](recommender.py), `pearson_similarity`.

### Neighbor overlap discount

```text
adjusted_weight = Pearson_similarity * min(shared_games / 5, 1)
```

The five strongest positive neighbors are used.

Key code: [recommender.py](recommender.py), `recommend_by_pearson`.

### Predicted rating

For each unrated candidate:

```text
neighbor_mean-centered rating = neighbor_rating - neighbor_mean
prediction = user_mean + weighted_average(neighbor_mean-centered ratings)
prediction = clamp(prediction, 1, 5)
```

Already-rated games are excluded. The result is rounded to three decimal places.

## 9. Catalog-match fallback

When Pearson predictions are unavailable, [rank_by_preferences](recommender.py) uses a transparent matching score:

- +2 for a preferred genre,
- +2 for a preferred platform,
- +1 for a player-mode match.

Games are sorted by descending match score and ascending title.

This fallback is not a Pearson prediction and must be described accurately.

## 10. Follow-up context

[extract_hard_constraints](agent.py) carries supported constraints across turns:

- platform,
- genre,
- maximum budget,
- player mode,
- maximum ESRB level.

A later turn can update an existing budget or platform instead of making the user repeat every requirement.

Example:

```text
User: Recommend a cozy Switch game under $30
Agent: recommend_games(platform=..., genre=Cozy, max_price=30)

User: Increase the budget to $50
Agent: update max_price and retain the existing Switch/cozy constraints
```

Be precise in the demo: mention that constraints are session-local and not stored permanently.

## 11. Dataset and limitations

### Current catalog

- [data/games.csv](data/games.csv) has 343 catalog rows.
- 100 are fictional starter entries created by [seed_data.py](seed_data.py).
- 243 are additional real-title entries whose catalog attributes have not all been verified.
- The sidebar says the catalog is based on fictional teaching data and real titles, not a verified store feed.

[ratings.csv](ratings.csv) contains synthetic example ratings.

### Known limitations

- 242 added titles may be marked as PC-only even where platform information is unverified.
- 243 added titles have blank ESRB values.
- Added prices are rough estimates based on release year rather than verified current prices.
- Real titles do not have synthetic sample ratings, so Pearson predictions usually cannot personalize those entries.
- Missing attributes remain missing rather than guessed.
- A synthetic profile is not a real customer or proof of popularity.

Do not present this app as an accurate real-world purchasing recommendation system. It is a demonstrable course system whose limitations are explicitly documented.

## 12. Test and evaluation plan

Run:

```bash
cd /Users/connordebusschere/Desktop/Game_rec
./.venv/bin/python -m unittest -v
```

### Test files

- [test_recommender.py](test_recommender.py): Pearson correlation, prediction range, exclusion of rated games, filters, fallback, comparison, and no-match behavior.
- [test_agent.py](test_agent.py): recommendation intent, non-recommendation intent, forced recommender tool selection, and mocked agent calls.
- [test_evaluation.py](test_evaluation.py): 12 compact assignment-oriented scenarios.

The suite has 31 tests. These are offline tests and do not require an OpenAI API key.

Live testing still requires separate natural-language evidence:

- simple request,
- combined constraints,
- exact budget boundary,
- missing data,
- conflict,
- no-match response,
- follow-up,
- multi-tool workflow,
- comparison.

Do not claim the unit tests prove live LLM behavior. They verify deterministic code and routing behavior; live traces verify actual tool execution.

## 13. Live demonstration sequence

### Demo 1 — simple recommendation

Ask:

```text
Find me a cozy game under $30
```

Point out:

- the app forces a recommendation tool call,
- Python applies the budget and fallback ranking,
- the model explains the observed results,
- no unavailable fact should be invented.

### Demo 2 — combined constraints

Ask:

```text
Recommend a Nintendo Switch puzzle game under $30 for one player
```

Point out:

- explicit requirements become tool parameters,
- filtering happens in Python,
- platform, genre, budget, and player mode are hard constraints.

Open the tool trace and identify arguments and result counts.

### Demo 3 — no match

Ask:

```text
Find me a PlayStation 5 racing game under $5
```

Point out:

- `recommend_games` returns `method=none` and no games,
- the app does not silently relax the budget,
- the assistant should ask which constraint to change.

### Demo 4 — comparison

Ask:

```text
Compare Echoes of Meridian and Foxfire Valley
```

Point out:

- the agent can call `compare_games`,
- output only uses known catalog fields,
- blank or unverified values remain unknown.

### Demo 5 — follow-up

First ask:

```text
Recommend a cozy Nintendo Switch game under $30
```

Then ask:

```text
Increase the budget to $50
```

Point out:

- conversation context is retained,
- hard constraints are updated in session state,
- previous platform and genre remain active.

### Demo 6 — personalized recommendation

Rate at least two games in the sidebar, then ask for a recommendation.

Point out:

- the user ratings and synthetic profiles feed Pearson calculations,
- the trace should show `method=pearson_user_based` if predictions exist,
- if neighbors are unavailable, it should show the fallback method.

Do not call the synthetic profiles real users.

## 14. Tool trace evidence to capture

Save at least two complete traces:

1. A multi-tool request, such as search and recommendation.
2. A recommendation or follow-up workflow showing constraints and the chosen method.

For the report, a trace is stronger when it includes:

- exact user input,
- tool names,
- arguments,
- result counts,
- recommendation method,
- final grounded response,
- screenshot of the running app.

## 15. Presentation answers to likely questions

### Is the LLM doing the recommendation math?

No. The LLM selects tools and writes the explanation. Pearson similarity and fallback ranking run in Python.

### Is this conventional or agentic?

It combines a conventional deterministic recommender with an agentic orchestration layer. The final recommendation may use Pearson or catalog matching, while the agent coordinates tools through natural language.

### How are hard requirements enforced?

They are passed to Python filtering functions. The LLM is instructed not to silently relax them and not to invent missing values.

### What happens with no match?

No candidates are returned. The app identifies `method=none` and asks whether the user wants to relax a constraint.

### How is follow-up context maintained?

Conversation messages and hard constraints remain in Streamlit session state. There is no permanent database.

### What is the advantage of the agent?

Natural-language interpretation, tool selection, multi-step execution, follow-ups, and explanations without a separate UI control for every possible constraint.

### What is the disadvantage?

The LLM can make tool-call mistakes, API calls cost money and require internet access, responses vary, and the quality depends on catalog accuracy and synthetic data.

### What was difficult?

Likely answers:

- separating hard constraints from soft preferences,
- preserving context across turns,
- explaining the difference among Pearson, fallback, and no-match outcomes,
- representing unknown or unverified catalog fields honestly,
- verifying that tool calls, rather than prose alone, drive the workflow.

### What improvements would you make?

- verify real-title data and sources,
- replace synthetic ratings with real or opt-in anonymized ratings,
- store chat and ratings in a database,
- add a scoring explanation for every result,
- save/export tool traces,
- add end-to-end tests with mocked and live agent runs,
- improve fallback ranking beyond genre and platform,
- add test coverage for live OpenAI responses and malformed tool calls.

## 16. Where to change each thing

| I want to change... | Edit this file |
|---|---|
| Page text or sidebar | [app.py](app.py) |
| Tool schemas or system instructions | [agent.py](agent.py) |
| Follow-up constraint parsing | [agent.py](agent.py), `extract_hard_constraints` |
| Tool names or dispatch | [agent.py](agent.py), `TOOLS` and `_call_tool` |
| Hard filtering rules | [game_tools.py](game_tools.py), `filter_games` |
| Search behavior | [game_tools.py](game_tools.py), `search_games` |
| Candidate orchestration | [game_tools.py](game_tools.py), `recommend_games` |
| Pearson formula | [recommender.py](recommender.py), `recommend_by_pearson` |
| Pearson threshold or neighbor count | [recommender.py](recommender.py), constants and `k` |
| Fallback score | [recommender.py](recommender.py), `rank_by_preferences` |
| Catalog fields or values | [data/games.csv](data/games.csv) |
| Synthetic ratings | [data/ratings.csv](data/ratings.csv) |
| Recreate original 100 synthetic games | [seed_data.py](seed_data.py) |
| Unit tests | [test_recommender.py](test_recommender.py), [test_agent.py](test_agent.py), [test_evaluation.py](test_evaluation.py) |
| Setup instructions | [README.md](README.md) |
| Detailed demo/evaluation notes | [PROJECT_GUIDE.md](PROJECT_GUIDE.md) |

## 17. Pre-presentation checklist

- [ ] Start the app with the README command.
- [ ] Open <http://127.0.0.1:8501>.
- [ ] Verify the API key is configured privately.
- [ ] Test one recommendation, one follow-up, one no-match, and one comparison.
- [ ] Open at least one agent tool trace.
- [ ] Run the offline test suite.
- [ ] Keep two sanitized trace screenshots for the report.
- [ ] Clearly state that the added catalog attributes and ratings are synthetic or unverified.
- [ ] Keep the report and README free of secrets.
- [ ] Know where to explain or change every major component.
