"""Create a reproducible, clearly synthetic catalog and user-rating dataset."""

from __future__ import annotations

import csv
import random
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data"

TITLES = [
    "Ashen Harbor", "Aurora Circuit", "Bastion of Embers", "Below the Canopy",
    "Beyond the Rift", "Blackglass Frontier", "Blue Comet Rally", "Brass & Bone",
    "Breachpoint Zero", "Brightwater Tales", "Clockwork Orchard", "Cloudline Drift",
    "Copperhead Canyon", "Crimson Signal", "Crown of Cinders", "Crystal Wilds",
    "Dawn Patrol", "Deepwood Keep", "Driftglass", "Echoes of Meridian",
    "Emberline", "Evernight Express", "Fable of the Fallen Star", "Far Horizon",
    "Fathomlight", "Fern & Frost", "Fireside Friends", "Fjordrunner",
    "Forgotten Frequency", "Foxfire Valley", "Garden of Giants", "Glasswing",
    "Goldleaf Grove", "Gravestone Galaxy", "Greenhouse Rally", "Hollow Crown",
    "Honeycomb Harbor", "Ironwood Rebellion", "Jade Monsoon", "Juniper Junction",
    "Kingdoms of Kestrel", "Lantern Lake", "Last Light Outpost", "Lighthouse Keeper",
    "Little Comet Club", "Lumenfall", "Marble Moon", "Midnight Dispatch",
    "Mossbound", "Mountain & Machine", "Neon Orchard", "Night Market Mysteries",
    "Northstar Nomads", "Obsidian Skies", "Oldgrowth", "Onyx Run",
    "Paper Kingdom", "Parcel Panic", "Pinecone Pass", "Prism Divide",
    "Quiet Tides", "Ravenrock", "Redshift Racers", "Rime & Ruin",
    "Riverstone", "Rooftop Rumble", "Rust & Stardust", "Sable Coast",
    "Saltwind Stories", "Sapphire Circuit", "Shadowglass", "Shoreline Shift",
    "Silverpine", "Skybound Courier", "Slow Bloom", "Solaris Station",
    "Sparrow's End", "Starling Vale", "Stone & Song", "Stormglass",
    "Sunken Signal", "Sunrise Speedway", "Tanglewood", "Thistle & Thorn",
    "Three Rivers", "Thunderhead", "Tidepool Town", "Timberline Trials",
    "Tin Can Galaxy", "Underbridge", "Violet Voltage", "Wanderlight",
    "Warmachine Valley", "Westward Wake", "Whispering Pines", "Wildflower Way",
    "Winter's Lantern", "Woven Worlds", "Yellow Kite", "Zephyr's Crossing",
]

GENRES = [
    "Action", "Adventure", "RPG", "Strategy", "Platformer",
    "Puzzle", "Racing", "Simulation", "Sports", "Cozy",
]
PLATFORMS = [
    "PlayStation 5", "PlayStation 4", "Xbox Series X|S", "Xbox One",
    "Nintendo Switch", "PC",
]
DESCRIPTIONS = {
    "Action": "Fast-paced combat and skill-based challenges.",
    "Adventure": "Explore a story-rich world and uncover its secrets.",
    "RPG": "Build a character, make choices, and grow through a long campaign.",
    "Strategy": "Plan ahead, manage resources, and outthink your opponents.",
    "Platformer": "Jump, explore, and master carefully designed levels.",
    "Puzzle": "Solve thoughtful challenges at your own pace.",
    "Racing": "Compete on varied tracks with a focus on speed and control.",
    "Simulation": "Create, manage, or customize a detailed world.",
    "Sports": "Play a team sport in solo or competitive modes.",
    "Cozy": "Enjoy a relaxed, friendly experience with low-pressure goals.",
}


def create_games() -> list[dict[str, str | int | float]]:
    """Return 100 fictional games with varied, useful comparison attributes."""
    games = []
    for index, title in enumerate(TITLES):
        genre = GENRES[index % len(GENRES)]
        primary_platform = PLATFORMS[index % len(PLATFORMS)]
        secondary_platform = PLATFORMS[(index + 2) % len(PLATFORMS)]
        platforms = [primary_platform]
        if index % 3 != 0:
            platforms.append(secondary_platform)
        if index % 4 == 0 and "PC" not in platforms:
            platforms.append("PC")

        games.append({
            "game_id": f"G{index + 1:03}",
            "title": title,
            "platforms": ";".join(platforms),
            "genre": genre,
            "release_year": 2017 + (index * 7 % 10),
            "price_usd": f"{9.99 + (index * 13 % 61):.2f}",
            "players": "Single-player" if index % 3 == 0 else "Single-player|Online multiplayer",
            "esrb_rating": ["E", "E10+", "T", "M"][index % 4],
            "description": DESCRIPTIONS[genre],
        })
    return games


def create_ratings(games: list[dict[str, str | int | float]]) -> list[dict[str, int | str]]:
    """Create stable example ratings; they are not real customer data."""
    rng = random.Random(319)
    user_favorites = {
        "U001": {"Action", "RPG", "Adventure"},
        "U002": {"Puzzle", "Cozy", "Simulation"},
        "U003": {"Racing", "Sports", "Action"},
        "U004": {"Strategy", "RPG", "Simulation"},
        "U005": {"Adventure", "Platformer", "Cozy"},
        "U006": {"Action", "Strategy", "Racing"},
        "U007": {"Puzzle", "Adventure", "RPG"},
        "U008": {"Sports", "Simulation", "Cozy"},
        "U009": {"Platformer", "Action", "Adventure"},
        "U010": {"RPG", "Strategy", "Puzzle"},
        "U011": {"Racing", "Sports", "Simulation"},
        "U012": {"Cozy", "Adventure", "Puzzle"},
        "U013": {"Action", "Platformer", "RPG"},
        "U014": {"Strategy", "Simulation", "Cozy"},
        "U015": {"Sports", "Racing", "Adventure"},
        "U016": {"Puzzle", "Platformer", "Cozy"},
        "U017": {"RPG", "Action", "Strategy"},
        "U018": {"Simulation", "Adventure", "Sports"},
        "U019": {"Cozy", "Puzzle", "RPG"},
        "U020": {"Racing", "Action", "Platformer"},
    }
    ratings = []
    for user_id, favorites in user_favorites.items():
        for game in games:
            # Each profile rates about half the catalog; missing means unrated, not zero.
            if rng.random() > 0.48:
                continue
            favorite = game["genre"] in favorites
            base = rng.randint(3, 5) if favorite else rng.randint(1, 4)
            ratings.append({
                "user_id": user_id,
                "game_id": game["game_id"],
                "rating": base,
            })
    return ratings


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    games = create_games()
    ratings = create_ratings(games)
    write_csv(DATA_DIR / "games.csv", games)
    write_csv(DATA_DIR / "ratings.csv", ratings)
    print(f"Wrote {len(games)} synthetic games and {len(ratings)} synthetic ratings to {DATA_DIR}")


if __name__ == "__main__":
    main()
