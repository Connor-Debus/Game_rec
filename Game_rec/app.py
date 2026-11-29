"""Streamlit interface for the game recommendation project."""

from __future__ import annotations

import csv
import os
from pathlib import Path

from dotenv import load_dotenv
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

from agent import extract_hard_constraints, run_agent
from recommender import get_user_neighbors
from seed_data import main as seed_data

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")
load_dotenv(ROOT / "Gamerec.env")
GAMES_FILE = ROOT / "data" / "games.csv"
RATINGS_FILE = ROOT / "data" / "ratings.csv"


def get_openai_api_key() -> str | None:
    """Load the API key from the environment or Streamlit's private secrets."""
    environment_key = os.getenv("OPENAI_API_KEY")
    if environment_key:
        return environment_key
    try:
        return st.secrets.get("OPENAI_API_KEY")
    except StreamlitSecretNotFoundError:
        return None


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as source:
        return list(csv.DictReader(source))


def load_data() -> tuple[list[dict], dict[str, dict[str, float]]]:
    if not GAMES_FILE.exists() or not RATINGS_FILE.exists():
        seed_data()
    games = read_csv(GAMES_FILE)
    ratings_rows = read_csv(RATINGS_FILE)
    ratings: dict[str, dict[str, float]] = {}
    for row in ratings_rows:
        ratings.setdefault(row["user_id"], {})[row["game_id"]] = float(row["rating"])
    for game in games:
        game["price_usd"] = float(game["price_usd"])
        game["release_year"] = int(game["release_year"])
    return games, ratings


st.set_page_config(page_title="Game Finder", page_icon="🎮", layout="wide")
st.title("🎮 Game Finder")
st.caption("Ask for a game in your own words. The agent checks the catalog and explains its picks.")

games, all_ratings = load_data()
if "chat" not in st.session_state:
    st.session_state.chat = []
if "user_ratings" not in st.session_state:
    st.session_state.user_ratings = {}
if "tool_traces" not in st.session_state:
    st.session_state.tool_traces = []
if "hard_constraints" not in st.session_state:
    st.session_state.hard_constraints = {}

with st.sidebar:
    st.header("Your ratings")
    st.caption("Rate at least two games to enable Pearson user-based recommendations.")
    game_by_title = {game["title"]: game for game in games}
    selected_title = st.selectbox("Choose a game", list(game_by_title))
    selected_rating = st.slider("Your rating", 1, 5, 4)
    if st.button("Save rating"):
        game = game_by_title[selected_title]
        st.session_state.user_ratings[game["game_id"]] = float(selected_rating)
        st.success(f"Saved {selected_rating}/5 for {selected_title}.")

    if st.session_state.user_ratings:
        st.markdown("**Your saved ratings**")
        for game_id, rating in st.session_state.user_ratings.items():
            game = next(item for item in games if item["game_id"] == game_id)
            st.write(f"{game['title']}: {rating:g}/5")
        if len(st.session_state.user_ratings) >= 2:
            neighbors = get_user_neighbors(st.session_state.user_ratings, all_ratings, limit=3)
            if neighbors:
                st.caption("Closest sample profiles (Pearson, overlap-adjusted):")
                for neighbor in neighbors:
                    st.write(
                        f"{neighbor['user_id']}: r={neighbor['pearson']}, "
                        f"shared={neighbor['shared_games']}"
                    )

    st.divider()
    st.caption(f"Catalog: {len(games)} games (100 fictional, 243 real titles) · attributes and ratings are not fully verified or real.")
    st.caption("To personalize further, edit `data/games.csv` and `data/ratings.csv`.")

for message in st.session_state.chat:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if prompt := st.chat_input("Example: Find me a cozy Switch game under $30"):
    st.session_state.chat.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        try:
            with st.spinner("Checking the game catalog..."):
                st.session_state.hard_constraints.update(
                    extract_hard_constraints([{"role": "user", "content": prompt}])
                )
                answer, trace = run_agent(
                    st.session_state.chat,
                    games,
                    st.session_state.user_ratings,
                    all_ratings,
                    api_key=get_openai_api_key(),
                    hard_constraints=st.session_state.hard_constraints,
                )
            st.markdown(answer)
            if any("[method=pearson_user_based]" in call for call in trace):
                st.caption(
                    "Recommendation method: Pearson user-based collaborative "
                    "filtering using your ratings and similar synthetic profiles."
                )
            elif any(
                "[method=catalog_match_no_pearson_neighbors]" in call
                for call in trace
            ):
                st.caption(
                    "Recommendation method: catalog-match fallback; Pearson "
                    "could not produce predictions from the available ratings."
                )
            elif any("[method=none]" in call for call in trace):
                st.caption(
                    "Recommendation method: no games met the supplied hard "
                    "constraints."
                )
                if st.session_state.hard_constraints:
                    st.caption(
                        "Active constraints: "
                        + ", ".join(
                            f"{key}={value}"
                            for key, value in st.session_state.hard_constraints.items()
                        )
                    )
            st.session_state.chat.append({"role": "assistant", "content": answer})
            st.session_state.tool_traces.append({"request": prompt, "calls": trace})
            if trace:
                with st.expander("Agent tool-call trace"):
                    for call in trace:
                        st.code(call, language="text")
        except Exception as error:
            st.error(f"Could not complete the recommendation: {error}")

if st.session_state.tool_traces:
    with st.expander("Recent tool-call traces"):
        for turn in st.session_state.tool_traces[-5:]:
            st.markdown(f"**Request:** {turn['request']}")
            if turn["calls"]:
                for call in turn["calls"]:
                    st.code(call, language="text")
            else:
                st.write("No tool calls were returned for this turn.")
