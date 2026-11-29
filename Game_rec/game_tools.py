"""Deterministic local-catalog tools called by the LLM agent."""

from __future__ import annotations

from typing import Any

from recommender import rank_by_preferences, recommend_by_pearson


def search_games(games: list[dict[str, Any]], query: str) -> list[dict[str, Any]]:
    """Find catalog entries whose title, genre, platform, or description matches."""
    terms = query.lower().split()
    return [
        game for game in games
        if all(term in " ".join([
            game["title"], game["genre"], game["platforms"], game["description"],
        ]).lower() for term in terms)
    ][:25]


def filter_games(
    games: list[dict[str, Any]],
    *,
    platform: str | None = None,
    genre: str | None = None,
    max_price: float | None = None,
    players: str | None = None,
    max_esrb: str | None = None,
) -> list[dict[str, Any]]:
    """Enforce explicit catalog constraints; absent data is never guessed."""
    esrb_order = {"E": 0, "E10+": 1, "T": 2, "M": 3}
    results = []
    for game in games:
        if platform and platform not in game["platforms"].split(";"):
            continue
        if genre and genre.lower() != game["genre"].lower():
            continue
        if max_price is not None and float(game["price_usd"]) > max_price:
            continue
        if players and players.lower() not in game["players"].lower():
            continue
        if max_esrb and esrb_order.get(game["esrb_rating"], 99) > esrb_order.get(max_esrb, -1):
            continue
        results.append(game)
    return results


def compare_games(
    games: list[dict[str, Any]],
    game_ids: list[str],
) -> list[dict[str, Any]]:
    """Return all known attributes for the requested game IDs."""
    by_id = {game["game_id"]: game for game in games}
    return [by_id[game_id] for game_id in game_ids if game_id in by_id]


def recommend_games(
    games: list[dict[str, Any]],
    user_ratings: dict[str, float],
    all_ratings: dict[str, dict[str, float]],
    *,
    platform: str | None = None,
    genre: str | None = None,
    max_price: float | None = None,
    players: str | None = None,
    max_esrb: str | None = None,
    limit: int = 5,
) -> dict[str, Any]:
    """Use Pearson predictions for rated profiles and preference matching otherwise."""
    candidates = filter_games(
        games,
        platform=platform,
        genre=genre,
        max_price=max_price,
        players=players,
        max_esrb=max_esrb,
    )
    if not candidates:
        return {"method": "none", "games": []}

    if len(user_ratings) >= 2:
        predictions = recommend_by_pearson(
            user_ratings,
            all_ratings,
            candidates,
            limit=limit,
        )
        if predictions:
            return {"method": "pearson_user_based", "games": predictions}

    preferences = {
        key: value for key, value in {
            "platform": platform,
            "genres": [genre] if genre else [],
            "players": players,
        }.items() if value
    }
    ranked = rank_by_preferences(candidates, preferences)[:limit]
    return {"method": "catalog_match_no_pearson_neighbors", "games": ranked}
