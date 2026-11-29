"""Pearson user-based collaborative filtering and simple catalog ranking."""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Any

RatingMap = dict[str, dict[str, float]]


def pearson_similarity(
    first: dict[str, float],
    second: dict[str, float],
    min_overlap: int = 2,
) -> tuple[float, int] | None:
    """Return Pearson correlation and co-rated count, or None if undefined."""
    common = sorted(first.keys() & second.keys())
    if len(common) < min_overlap:
        return None

    first_mean = sum(first[game_id] for game_id in common) / len(common)
    second_mean = sum(second[game_id] for game_id in common) / len(common)
    numerator = sum(
        (first[game_id] - first_mean) * (second[game_id] - second_mean)
        for game_id in common
    )
    first_norm = sum((first[game_id] - first_mean) ** 2 for game_id in common)
    second_norm = sum((second[game_id] - second_mean) ** 2 for game_id in common)
    denominator = math.sqrt(first_norm * second_norm)
    if denominator == 0:
        return None
    return numerator / denominator, len(common)


def recommend_by_pearson(
    target_ratings: dict[str, float],
    all_ratings: RatingMap,
    games: list[dict[str, Any]],
    *,
    k: int = 5,
    overlap_threshold: int = 5,
    min_overlap: int = 2,
    limit: int = 5,
) -> list[dict[str, Any]]:
    """Predict unrated game scores using Pearson neighbors and overlap weighting.

    Neighbor weight = Pearson similarity * min(shared_count / threshold, 1).
    Predictions add neighbors' mean-centered rating differences to the target
    user's mean, matching the course's user-based collaborative filtering steps.
    """
    if not target_ratings:
        return []

    target_mean = sum(target_ratings.values()) / len(target_ratings)
    neighbors: list[tuple[float, int, dict[str, float]]] = []
    for ratings in all_ratings.values():
        similarity_result = pearson_similarity(target_ratings, ratings, min_overlap)
        if similarity_result is None:
            continue
        similarity, overlap = similarity_result
        if similarity <= 0:
            continue
        weight = similarity * min(overlap / overlap_threshold, 1.0)
        neighbors.append((weight, overlap, ratings))
    neighbors.sort(key=lambda item: item[0], reverse=True)
    neighbors = neighbors[:k]

    predictions = []
    for game in games:
        game_id = game["game_id"]
        if game_id in target_ratings:
            continue
        numerator = 0.0
        denominator = 0.0
        for weight, _, neighbor_ratings in neighbors:
            if game_id not in neighbor_ratings:
                continue
            neighbor_mean = sum(neighbor_ratings.values()) / len(neighbor_ratings)
            numerator += weight * (neighbor_ratings[game_id] - neighbor_mean)
            denominator += abs(weight)
        if denominator == 0:
            continue
        prediction = max(1.0, min(5.0, target_mean + numerator / denominator))
        predictions.append({**game, "predicted_rating": round(prediction, 3)})
    return sorted(predictions, key=lambda item: item["predicted_rating"], reverse=True)[:limit]


def rank_by_preferences(
    games: list[dict[str, Any]],
    preferences: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Use transparent deterministic matching when Pearson history is unavailable."""
    preferences = preferences or {}
    preferred_genres = set(preferences.get("genres", []))
    preferred_platform = preferences.get("platform")
    ranked = []
    for game in games:
        score = 0.0
        if game["genre"] in preferred_genres:
            score += 2.0
        if preferred_platform and preferred_platform in game["platforms"].split(";"):
            score += 2.0
        preferred_players = preferences.get("players")
        if preferred_players and preferred_players.lower() in game["players"].lower():
            score += 1.0
        ranked.append({**game, "match_score": round(score, 2)})
    return sorted(ranked, key=lambda item: (-item["match_score"], item["title"]))


def get_user_neighbors(
    target_ratings: dict[str, float],
    all_ratings: RatingMap,
    limit: int = 5,
) -> list[dict[str, Any]]:
    """Explain which dataset profiles are closest to the user's ratings."""
    neighbors = []
    for user_id, ratings in all_ratings.items():
        result = pearson_similarity(target_ratings, ratings)
        if result is None or result[0] <= 0:
            continue
        similarity, overlap = result
        neighbors.append({
            "user_id": user_id,
            "pearson": round(similarity, 3),
            "shared_games": overlap,
            "adjusted_weight": round(similarity * min(overlap / 5, 1.0), 4),
        })
    return sorted(neighbors, key=lambda item: item["adjusted_weight"], reverse=True)[:limit]
