"""Reusable 100-level world generator for Wumpus World Adventures.

Defines 5 worlds with 20 levels each (100 total):
1. Enchanted Forest (Levels 1-20)
2. Dark Jungle (Levels 21-40)
3. Forgotten Mountains (Levels 41-60)
4. Dragon Kingdom (Levels 61-80)
5. Lost Treasure Realm (Levels 81-100)
"""

from __future__ import annotations

import random
from typing import Any

WORLDS: list[dict[str, Any]] = [
    {
        "id": 1,
        "name": "Enchanted Forest",
        "icon": "🌲",
        "sky_color": 0x7EC8E3,
        "fog_color": 0x6DB7CE,
        "ground_color": 0x4E8C4A,
        "path_color": 0xC8A97E,
        "tree_color": 0x2D6A31,
        "accent_color": 0xFACC15,
    },
    {
        "id": 2,
        "name": "Dark Jungle",
        "icon": "🌴",
        "sky_color": 0x1B3B2B,
        "fog_color": 0x163024,
        "ground_color": 0x1E4629,
        "path_color": 0x7A6448,
        "tree_color": 0x113619,
        "accent_color": 0x34D399,
    },
    {
        "id": 3,
        "name": "Forgotten Mountains",
        "icon": "🏔️",
        "sky_color": 0x475569,
        "fog_color": 0x334155,
        "ground_color": 0x64748B,
        "path_color": 0x94A3B8,
        "tree_color": 0x334155,
        "accent_color": 0x38BDF8,
    },
    {
        "id": 4,
        "name": "Dragon Kingdom",
        "icon": "🐉",
        "sky_color": 0x3B1313,
        "fog_color": 0x2B0C0C,
        "ground_color": 0x451A14,
        "path_color": 0x78350F,
        "tree_color": 0x290D0A,
        "accent_color": 0xF97316,
    },
    {
        "id": 5,
        "name": "Lost Treasure Realm",
        "icon": "👑",
        "sky_color": 0x241342,
        "fog_color": 0x1B0D33,
        "ground_color": 0x311B5C,
        "path_color": 0xD97706,
        "tree_color": 0x4C1D95,
        "accent_color": 0xFDE047,
    },
]


def get_level_config(level_num: int) -> dict[str, Any]:
    """Generate deterministic configuration for any level 1..100."""
    lvl = max(1, min(100, int(level_num)))
    world_idx = (lvl - 1) // 20
    stage_in_world = ((lvl - 1) % 20) + 1
    world = WORLDS[world_idx]

    rng = random.Random(lvl * 7919)

    # Progressive difficulty parameters
    base_speed = 16.0 + (world_idx * 2.2) + (stage_in_world * 0.28)
    track_length = 260 + (lvl * 6)
    obstacle_spacing = max(14.0, 26.0 - (lvl * 0.11))

    # Deterministic WumpusEnvironment board tied to this level
    candidates = [(c, r) for c in range(1, 5) for r in range(1, 5) if (c, r) != (1, 1)]
    # Keep a provably safe opening route to the gold on every generated
    # level. Previously hazards were sampled across the whole board, which
    # could make the objective unreachable and the AI appear to stall.
    wumpus_pos = (4, 4)
    gold_pos = (2, 2)

    pit_count = 1 if lvl == 1 else (2 if lvl <= 15 else (3 if lvl <= 55 else 4))
    safe_route = {(1, 1), (1, 2), (2, 1), (2, 2)}
    pit_pool = [c for c in candidates if c not in safe_route and c != wumpus_pos
                and c not in {(1, 3), (3, 1), (3, 2), (2, 3)}]
    pits = rng.sample(pit_pool, k=min(pit_count, len(pit_pool)))

    # Safe/non-hazard cells for 3D gold coins, gold bars, hidden key, and secret treasure
    hazard_set = set(pits) | {wumpus_pos, (1, 1)}
    loot_pool = [c for c in candidates if c not in hazard_set and c != gold_pos]
    rng.shuffle(loot_pool)

    bonus_pickups: dict[str, dict[str, Any]] = {}
    for idx, cell in enumerate(loot_pool[:4]):
        key_str = f"{cell[0]},{cell[1]}"
        if idx == 0:
            bonus_pickups[key_str] = {"type": "bar", "value": 15}
        elif idx == 1 and lvl >= 3:
            bonus_pickups[key_str] = {"type": "secret", "value": 25}
        else:
            bonus_pickups[key_str] = {"type": "coin", "value": 5}

    # The manual mode key must never spawn behind a hazard or in a room the
    # player cannot reasonably discover before reaching the treasure.
    key_pos = (1, 2) if lvl >= 2 else None

    return {
        "level": lvl,
        "world_id": world["id"],
        "world_name": world["name"],
        "world_icon": world["icon"],
        "stage_in_world": stage_in_world,
        "title": f"{world['name']} — Stage {stage_in_world}",
        "speed": round(base_speed, 2),
        "track_length": track_length,
        "obstacle_spacing": round(obstacle_spacing, 2),
        "dragon_at_distance": int(track_length * 0.78),
        "key_pos": list(key_pos) if key_pos else None,
        "bonus_pickups": bonus_pickups,
        "colors": {
            "sky": world["sky_color"],
            "fog": world["fog_color"],
            "ground": world["ground_color"],
            "path": world["path_color"],
            "tree": world["tree_color"],
            "accent": world["accent_color"],
        },
        "env_config": {
            "wumpus_pos": wumpus_pos,
            "gold_pos": gold_pos,
            "pits": pits,
        },
    }
