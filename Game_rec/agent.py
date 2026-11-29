"""OpenAI function-calling agent that coordinates local recommendation tools."""

from __future__ import annotations

import json
import os
import re
from typing import Any

from openai import OpenAI

from game_tools import compare_games, filter_games, recommend_games, search_games

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_games",
            "description": "Search the local game catalog by title, genre, platform, or description.",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "filter_games",
            "description": "Apply hard requirements to catalog games. Use for platforms, genres, max budget, player modes, and ESRB limits.",
            "parameters": {
                "type": "object",
                "properties": {
                    "platform": {"type": ["string", "null"], "enum": [
                        "PlayStation 5", "PlayStation 4", "Xbox Series X|S",
                        "Xbox One", "Nintendo Switch", "PC", None,
                    ]},
                    "genre": {"type": ["string", "null"], "enum": [
                        "Action", "Adventure", "RPG", "Strategy", "Platformer",
                        "Puzzle", "Racing", "Simulation", "Sports", "Cozy", "Survival", None,
                    ]},
                    "max_price": {"type": ["number", "null"]},
                    "players": {"type": ["string", "null"]},
                    "max_esrb": {"type": ["string", "null"], "enum": ["E", "E10+", "T", "M", None]},
                },
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "recommend_games",
            "description": "Recommend up to five games after applying hard platform, genre, and budget requirements. Uses Pearson collaborative filtering when user ratings support it.",
            "parameters": {
                "type": "object",
                "properties": {
                    "platform": {"type": ["string", "null"]},
                    "genre": {"type": ["string", "null"]},
                    "max_price": {"type": ["number", "null"]},
                    "players": {"type": ["string", "null"]},
                    "max_esrb": {"type": ["string", "null"]},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 10},
                },
                "required": ["limit"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "compare_games",
            "description": "Compare games using only their known catalog attributes.",
            "parameters": {
                "type": "object",
                "properties": {
                    "game_ids": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["game_ids"],
                "additionalProperties": False,
            },
        },
    },
]

SYSTEM_PROMPT = """You are a helpful video-game shopping recommendation agent.
Use the available tools to ground responses in the local catalog. The
recommend_games result includes the actual recommendation method; accurately
describe it as Pearson user-based collaborative filtering only when its method
is "pearson_user_based". Otherwise say it is a catalog-match fallback and not a
Pearson prediction. Use search_games for title or topic discovery,
filter_games for strict requirements, and compare_games when the user asks to
compare specific options. You may make multiple tool calls when useful. Never
invent a title, price, platform, ESRB rating, or other spec.
Treat budgets/platforms and other explicit requirements as hard constraints.
If no games qualify, say so and ask which constraint the user wants to relax;
do not silently relax it. Explain Pearson recommendations as predictions from
similar synthetic user-rating profiles, not real popularity or real customers.
Keep explanations concise and distinguish a Pearson prediction from a simple
catalog match when there is not enough user rating history."""

_RECOMMENDATION_INTENT = re.compile(
    r"\b(?:recommend(?:ation|ations)?|suggest(?:ion|ions)?|"
    r"what should i (?:play|buy|try)|find me\b.*\bgames?\b|"
    r"show me\b.*\bgames?\b|give me\b.*\bgames?\b|"
    r"(?:increase|raise|lower|change|reduce|decrease|update|try)\b.*"
    r"(?:budget|price|platform|genre|esrb|player|cozy|switch|pc|playstation|xbox)\b)",
    re.IGNORECASE,
)


def is_recommendation_request(prompt: str) -> bool:
    """Identify requests for game suggestions, excluding questions about prior results."""
    normalized = prompt.strip().lower()
    if not normalized:
        return False
    if re.search(
        r"\b(?:is|are|was|were)\s+(?:this|that|these|those)\b.*"
        r"\b(?:based on|personalized|using)\b",
        normalized,
    ):
        return False
    return _RECOMMENDATION_INTENT.search(normalized) is not None


def extract_hard_constraints(messages: list[dict[str, Any]]) -> dict[str, Any]:
    """Carry supported hard constraints forward across conversation turns."""
    constraints: dict[str, Any] = {}
    text = " ".join(
        str(message.get("content", ""))
        for message in messages
        if message.get("role") == "user"
    ).lower()

    platform_aliases = {
        "nintendo switch": "Nintendo Switch",
        "switch": "Nintendo Switch",
        "playstation 5": "PlayStation 5",
        "ps5": "PlayStation 5",
        "playstation 4": "PlayStation 4",
        "ps4": "PlayStation 4",
        "xbox series": "Xbox Series X|S",
        "xbox one": "Xbox One",
        " pc": "PC",
    }
    for alias, platform in platform_aliases.items():
        if alias.strip() in text:
            constraints["platform"] = platform

    genre_names = (
        "Action", "Adventure", "RPG", "Strategy", "Platformer", "Puzzle",
        "Racing", "Simulation", "Sports", "Cozy", "Survival",
    )
    for genre in genre_names:
        if genre.lower() in text:
            constraints["genre"] = genre

    budget_match = re.search(
        r"(?:under|below|budget(?: of)?|at most|less than|max(?:imum)?(?: price)?(?: of)?|(?:raise|increase|change|update|reduce|lower|decrease).*?to)[^\d]*(\d+(?:\.\d+)?)",
        text,
    )
    if budget_match:
        constraints["max_price"] = float(budget_match.group(1))

    if re.search(r"single[- ]player|solo", text):
        constraints["players"] = "Single-player"
    if re.search(r"(?:online )?multiplayer|co[- ]?op", text):
        constraints["players"] = "Online multiplayer"

    esrb_match = re.search(r"(?:esrb|rating).*?\b(e10\+|everyone 10|e\b|t\b|m\b)", text)
    if esrb_match:
        rating = esrb_match.group(1).lower()
        constraints["max_esrb"] = {"e10+": "E10+", "everyone 10": "E10+", "e": "E", "t": "T", "m": "M"}[rating]

    return constraints


def _call_tool(
    name: str,
    arguments: dict[str, Any],
    games: list[dict[str, Any]],
    user_ratings: dict[str, float],
    all_ratings: dict[str, dict[str, float]],
    hard_constraints: dict[str, Any] | None = None,
) -> Any:
    if name == "search_games":
        return search_games(games, arguments["query"])
    if name == "filter_games":
        return filter_games(games, **arguments)
    if name == "recommend_games":
        constraints = dict(hard_constraints or {})
        constraints.update({
            key: value
            for key, value in arguments.items()
            if key in {"platform", "genre", "max_price", "players", "max_esrb"}
            and value is not None
        })
        return recommend_games(
            games, user_ratings, all_ratings,
            platform=constraints.get("platform"),
            genre=constraints.get("genre"),
            max_price=constraints.get("max_price"),
            players=constraints.get("players"),
            max_esrb=constraints.get("max_esrb"),
            limit=arguments.get("limit", 5),
        )
    if name == "compare_games":
        return compare_games(games, arguments["game_ids"])
    raise ValueError(f"Agent requested unsupported tool: {name}")


def run_agent(
    messages: list[dict[str, Any]],
    games: list[dict[str, Any]],
    user_ratings: dict[str, float],
    all_ratings: dict[str, dict[str, float]],
    *,
    model: str | None = None,
    api_key: str | None = None,
    hard_constraints: dict[str, Any] | None = None,
) -> tuple[str, list[str]]:
    """Run one chat turn and return its answer plus a readable tool trace."""
    resolved_api_key = api_key or os.getenv("OPENAI_API_KEY")
    if not resolved_api_key:
        raise RuntimeError(
            "OpenAI API key is missing. Add OPENAI_API_KEY to "
            ".streamlit/secrets.toml or your environment before chatting."
        )
    client = OpenAI(api_key=resolved_api_key)
    trace: list[str] = []
    conversation = [{"role": "system", "content": SYSTEM_PROMPT}, *messages]
    model_name = model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    latest_user_message = next(
        (message.get("content", "") for message in reversed(messages)
         if message.get("role") == "user"),
        "",
    )
    force_recommendation = is_recommendation_request(latest_user_message)
    recommendation_tool_called = False
    resolved_constraints = dict(hard_constraints or {})
    resolved_constraints.update(extract_hard_constraints(messages))

    for _ in range(6):
        response = client.chat.completions.create(
            model=model_name,
            messages=conversation,
            tools=TOOLS,
            tool_choice=(
                {
                    "type": "function",
                    "function": {"name": "recommend_games"},
                }
                if force_recommendation and not recommendation_tool_called
                else "auto"
            ),
        )
        message = response.choices[0].message
        if not message.tool_calls:
            return message.content or "I couldn't produce a response.", trace

        conversation.append(message.model_dump(exclude_none=True))
        for tool_call in message.tool_calls:
            tool_name = tool_call.function.name
            arguments = json.loads(tool_call.function.arguments or "{}")
            result = _call_tool(
                tool_name,
                arguments,
                games,
                user_ratings,
                all_ratings,
                resolved_constraints,
            )
            trace_entry = f"{tool_name}({json.dumps(arguments, ensure_ascii=False)})"
            if tool_name == "recommend_games":
                recommendation_tool_called = True
                trace_entry += (
                    f" [method={result['method']}]"
                    f" [matches={len(result.get('games', []))}]"
                )
            elif isinstance(result, list):
                trace_entry += f" [matches={len(result)}]"
            trace.append(trace_entry)
            conversation.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": json.dumps(result, ensure_ascii=False),
            })
    raise RuntimeError("The agent exceeded its six-step tool-call limit without replying.")
