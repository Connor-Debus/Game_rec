"""Tests for recommendation-intent routing in the chat agent."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from agent import is_recommendation_request, run_agent


class RecommendationIntentTests(unittest.TestCase):
    def test_recommendation_request_is_detected(self):
        self.assertTrue(is_recommendation_request("Recommend a Switch game under $30"))
        self.assertTrue(is_recommendation_request("Find me games for PC"))
        self.assertTrue(is_recommendation_request("What should I play next?"))

    def test_search_and_comparison_requests_are_not_recommendations(self):
        self.assertFalse(is_recommendation_request("Search for Stardew Valley"))
        self.assertFalse(is_recommendation_request("Compare these two games"))

    def test_question_about_previous_personalization_is_not_rerouted(self):
        self.assertFalse(
            is_recommendation_request("Is this based on my recommendations?")
        )

    def test_recommendation_turn_forces_recommender_then_returns_to_auto_tools(self):
        games = [
            {"game_id": "G1", "title": "First", "platforms": "PC",
             "genre": "Puzzle", "price_usd": 20.0, "players": "Single-player",
             "esrb_rating": "E", "description": "Puzzle game"},
            {"game_id": "G2", "title": "Second", "platforms": "PC",
             "genre": "Puzzle", "price_usd": 20.0, "players": "Single-player",
             "esrb_rating": "E", "description": "Puzzle game"},
            {"game_id": "G3", "title": "Third", "platforms": "PC",
             "genre": "Puzzle", "price_usd": 20.0, "players": "Single-player",
             "esrb_rating": "E", "description": "Puzzle game"},
        ]
        tool_message = SimpleNamespace(
            tool_calls=[
                SimpleNamespace(
                    id="call-1",
                    function=SimpleNamespace(
                        name="recommend_games",
                        arguments='{"limit": 1}',
                    ),
                )
            ],
            content=None,
            model_dump=lambda **_: {"role": "assistant", "content": None},
        )
        final_message = SimpleNamespace(tool_calls=None, content="Here is a pick.")
        responses = [
            SimpleNamespace(choices=[SimpleNamespace(message=tool_message)]),
            SimpleNamespace(choices=[SimpleNamespace(message=final_message)]),
        ]
        client = SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(create=Mock(side_effect=responses))
            )
        )

        with patch("agent.OpenAI", return_value=client):
            answer, trace = run_agent(
                [{"role": "user", "content": "Recommend a game"}],
                games,
                {"G1": 1.0, "G2": 5.0},
                {"U1": {"G1": 1.0, "G2": 5.0, "G3": 5.0}},
                api_key="test-key",
            )

        calls = client.chat.completions.create.call_args_list
        self.assertEqual(
            calls[0].kwargs["tool_choice"],
            {"type": "function", "function": {"name": "recommend_games"}},
        )
        self.assertEqual(calls[1].kwargs["tool_choice"], "auto")
        self.assertEqual(answer, "Here is a pick.")
        self.assertIn("[method=pearson_user_based]", trace[0])


if __name__ == "__main__":
    unittest.main()
