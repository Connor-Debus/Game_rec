"""Offline evaluation scenarios for the shopping-recommendation workflow."""

import unittest

from agent import extract_hard_constraints, is_recommendation_request
from game_tools import compare_games, filter_games, recommend_games, search_games


GAMES = [
    {"game_id":"G1","title":"Cozy Puzzle","platforms":"Nintendo Switch;PC","genre":"Puzzle","release_year":2024,"price_usd":25.0,"players":"Single-player","esrb_rating":"E","description":"Relaxed puzzle challenges."},
    {"game_id":"G2","title":"Cozy Adventure","platforms":"Nintendo Switch","genre":"Adventure","release_year":2023,"price_usd":30.0,"players":"Single-player|Online multiplayer","esrb_rating":"E10+","description":"A friendly adventure."},
    {"game_id":"G3","title":"Tactical PC RPG","platforms":"PC","genre":"RPG","release_year":2022,"price_usd":45.0,"players":"Single-player","esrb_rating":"T","description":"Plan and build a character."},
    {"game_id":"G4","title":"Fast Racing","platforms":"Xbox Series X|S","genre":"Racing","release_year":2021,"price_usd":20.0,"players":"Online multiplayer","esrb_rating":"E","description":"Fast track racing."},
]


class EvaluationScenarios(unittest.TestCase):
    def test_simple_platform_search(self):
        result = search_games(GAMES, "Switch")
        self.assertGreaterEqual(len(result), 1)

    def test_combined_platform_and_budget(self):
        result = filter_games(GAMES, platform="Nintendo Switch", max_price=30)
        self.assertEqual({"G1", "G2"}, {game["game_id"] for game in result})

    def test_exact_budget_boundary_is_included(self):
        result = filter_games(GAMES, max_price=30)
        self.assertIn("G2", [game["game_id"] for game in result])

    def test_missing_esrb_data(self):
        result = filter_games(GAMES, max_esrb="E")
        self.assertEqual({"G1", "G4"}, {game["game_id"] for game in result})

    def test_conflicting_platform_and_genre(self):
        result = filter_games(GAMES, platform="PlayStation 5", genre="RPG")
        self.assertEqual([], result)

    def test_no_match_does_not_relax_budget(self):
        result = recommend_games(GAMES, {}, {}, platform="PC", max_price=1)
        self.assertEqual("none", result["method"])
        self.assertEqual([], result["games"])

    def test_comparison_returns_catalog_attributes(self):
        result = compare_games(GAMES, ["G1", "G3"])
        self.assertEqual(["G1", "G3"], [game["game_id"] for game in result])

    def test_budget_follow_up_is_detected(self):
        self.assertTrue(is_recommendation_request("Increase my budget to $50"))
        constraints = extract_hard_constraints([{"role":"user","content":"Increase my budget to $50"}])
        self.assertEqual(50.0, constraints["max_price"])

    def test_platform_follow_up_is_detected(self):
        constraints = extract_hard_constraints([{"role":"user","content":"Show me PC games instead"}])
        self.assertEqual("PC", constraints["platform"])

    def test_esrb_and_player_filters(self):
        result = filter_games(GAMES, players="Single-player", max_esrb="T")
        self.assertEqual({"G1", "G2", "G3"}, {game["game_id"] for game in result})

    def test_multistep_search_filter_workflow(self):
        found = search_games(GAMES, "cozy")
        filtered = filter_games(found, platform="Nintendo Switch", max_price=30)
        self.assertEqual(["G1", "G2"], [game["game_id"] for game in filtered])

    def test_recommendation_filter_supports_player_and_esrb(self):
        result = recommend_games(GAMES, {}, {}, players="Single-player", max_esrb="E10+", limit=5)
        actual_ids = {game["game_id"] for game in result["games"]}
        self.assertEqual({"G1", "G2"}, actual_ids)


if __name__ == "__main__":
    unittest.main()
