"""Small, readable tests for the recommendation and catalog tools."""

import unittest

from game_tools import compare_games, filter_games, recommend_games, search_games
from recommender import pearson_similarity, recommend_by_pearson


SAMPLE_GAMES = [
    {
        "game_id": "G1", "title": "Pine Puzzle", "platforms": "Nintendo Switch;PC",
        "genre": "Puzzle", "price_usd": 20.0, "players": "Single-player",
        "esrb_rating": "E", "description": "Solve thoughtful challenges.",
    },
    {
        "game_id": "G2", "title": "Xbox Action", "platforms": "Xbox Series X|S",
        "genre": "Action", "price_usd": 40.0, "players": "Single-player|Online multiplayer",
        "esrb_rating": "T", "description": "Fast-paced combat.",
    },
    {
        "game_id": "G3", "title": "PlayStation Puzzle", "platforms": "PlayStation 5",
        "genre": "Puzzle", "price_usd": 30.0, "players": "Single-player",
        "esrb_rating": "E10+", "description": "A thoughtful puzzle adventure.",
    },
]


class PearsonTests(unittest.TestCase):
    def test_perfect_positive_correlation(self):
        result = pearson_similarity({"a": 1, "b": 2, "c": 3}, {"a": 2, "b": 4, "c": 6})
        self.assertAlmostEqual(result[0], 1.0)

    def test_perfect_negative_correlation(self):
        result = pearson_similarity({"a": 1, "b": 2, "c": 3}, {"a": 3, "b": 2, "c": 1})
        self.assertAlmostEqual(result[0], -1.0)

    def test_uses_only_shared_games(self):
        result = pearson_similarity({"a": 1, "b": 2, "x": 5}, {"a": 2, "b": 4, "y": 1})
        self.assertEqual(result[1], 2)

    def test_too_little_overlap_is_undefined(self):
        self.assertIsNone(pearson_similarity({"a": 4}, {"a": 5}))

    def test_constant_ratings_are_undefined(self):
        self.assertIsNone(pearson_similarity({"a": 3, "b": 3}, {"a": 1, "b": 2}))

    def test_prediction_excludes_games_already_rated(self):
        user = {"G1": 5, "G2": 1}
        population = {"U1": {"G1": 4, "G2": 2, "G3": 5}}
        picks = recommend_by_pearson(user, population, SAMPLE_GAMES, min_overlap=2)
        self.assertTrue(all(game["game_id"] not in user for game in picks))

    def test_prediction_clamps_to_rating_range(self):
        user = {"G1": 5, "G2": 1}
        population = {"U1": {"G1": 4, "G2": 2, "G3": 5}}
        picks = recommend_by_pearson(user, population, SAMPLE_GAMES, min_overlap=2)
        self.assertTrue(all(1 <= game["predicted_rating"] <= 5 for game in picks))


class ToolTests(unittest.TestCase):
    def test_search_matches_title_and_genre(self):
        self.assertEqual([g["game_id"] for g in search_games(SAMPLE_GAMES, "puzzle")], ["G1", "G3"])

    def test_filters_enforce_all_hard_constraints(self):
        picks = filter_games(SAMPLE_GAMES, platform="PlayStation 5", genre="Puzzle", max_price=30)
        self.assertEqual([game["game_id"] for game in picks], ["G3"])

    def test_price_ceiling_excludes_over_budget(self):
        picks = filter_games(SAMPLE_GAMES, max_price=25)
        self.assertEqual([game["game_id"] for game in picks], ["G1"])

    def test_xbox_series_label_is_not_split_as_a_delimiter(self):
        picks = filter_games(SAMPLE_GAMES, platform="Xbox Series X|S")
        self.assertEqual([game["game_id"] for game in picks], ["G2"])

    def test_compare_ignores_unknown_ids(self):
        picks = compare_games(SAMPLE_GAMES, ["G2", "missing"])
        self.assertEqual([game["game_id"] for game in picks], ["G2"])

    def test_recommendation_falls_back_without_enough_user_ratings(self):
        result = recommend_games(SAMPLE_GAMES, {}, {}, platform="Nintendo Switch", limit=3)
        self.assertEqual(result["method"], "catalog_match_no_pearson_neighbors")
        self.assertTrue(all("Nintendo Switch" in game["platforms"].split(";") for game in result["games"]))

    def test_recommendation_uses_pearson_when_a_positive_neighbor_can_predict(self):
        user_ratings = {"G1": 1, "G2": 5}
        sample_profiles = {
            "U1": {"G1": 1, "G2": 5, "G3": 5},
        }
        result = recommend_games(SAMPLE_GAMES, user_ratings, sample_profiles, limit=3)
        self.assertEqual(result["method"], "pearson_user_based")
        self.assertEqual([game["game_id"] for game in result["games"]], ["G3"])

    def test_empty_hard_filter_does_not_relax_constraints(self):
        result = recommend_games(SAMPLE_GAMES, {}, {}, platform="Xbox One", max_price=1)
        self.assertEqual(result["games"], [])


if __name__ == "__main__":
    unittest.main()
