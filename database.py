"""SQLite persistence layer for Wumpus World Adventures.

Supports multiple player profiles with separate coins, XP, levels,
achievements, unlocked rewards, missions, and game history stored locally
in SQLite.
"""

from __future__ import annotations

import os
import sqlite3
from datetime import date, datetime
from typing import Any

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "wumpus_adventure.db")

XP_PER_LEVEL = 120

REWARDS_CATALOG: list[dict[str, Any]] = [
    # Avatars & Skins
    {
        "id": "avatar_knight",
        "name": "Lantern Scout",
        "category": "avatar",
        "icon": "🧭",
        "cost": 0,
        "description": "Fearless cave ranger armed with a glowing brass lantern.",
    },
    {
        "id": "avatar_wizard",
        "name": "Arcane Mystic",
        "category": "avatar",
        "icon": "🧙",
        "cost": 50,
        "description": "Channels crystal aura to sense hidden cave traps.",
    },
    {
        "id": "avatar_astronaut",
        "name": "Cyber Striker",
        "category": "avatar",
        "icon": "🥷",
        "cost": 100,
        "description": "Tactical shadow explorer with night-vision visor.",
    },
    {
        "id": "avatar_dragon",
        "name": "Golden Dragonborn",
        "category": "avatar",
        "icon": "🐉",
        "cost": 150,
        "description": "Mythic dragon guardian who commands the treasure vaults.",
    },
    {
        "id": "avatar_pirate",
        "name": "Treasure Hunter",
        "category": "avatar",
        "icon": "🏴‍☠️",
        "cost": 200,
        "description": "Daring captain with tricorn hat & golden compass!",
    },
    # Cave Themes
    {
        "id": "theme_cavern",
        "name": "Shadow Lantern Cavern",
        "category": "theme",
        "icon": "🪨",
        "cost": 0,
        "description": "Atmospheric torchlit stone bridge deep underground.",
    },
    {
        "id": "theme_emerald",
        "name": "Jade Ruins",
        "category": "theme",
        "icon": "🌿",
        "cost": 75,
        "description": "Ancient emerald jungle vault sparkling with glowing vines.",
    },
    {
        "id": "theme_crystal",
        "name": "Amethyst Crystal Cavern",
        "category": "theme",
        "icon": "💎",
        "cost": 120,
        "description": "Neon violet & emerald crystal sanctum lit by hanging lanterns.",
    },
    {
        "id": "theme_lava",
        "name": "Obsidian Volcano",
        "category": "theme",
        "icon": "🌋",
        "cost": 180,
        "description": "Blazing magma fortress forged in dark volcanic rock.",
    },
    # Characters & Visual Effects
    {
        "id": "effect_sparkle",
        "name": "Lantern Embers",
        "category": "effect",
        "icon": "✨",
        "cost": 0,
        "description": "Warm floating embers around your explorer.",
    },
    {
        "id": "effect_rainbow",
        "name": "Prism Aura",
        "category": "effect",
        "icon": "🌈",
        "cost": 90,
        "description": "Luminous rainbow trail and deluxe victory confetti!",
    },
    {
        "id": "char_fluffy",
        "name": "Frost Yeti Wumpus",
        "category": "character",
        "icon": "👾",
        "cost": 110,
        "description": "Transforms the cave Wumpus into an animated Frost Beast.",
    },
    {
        "id": "char_golden",
        "name": "Royal Crown Vault",
        "category": "character",
        "icon": "👑",
        "cost": 140,
        "description": "Upgrades cave gold into a radiant royal crown chest!",
    },
]

ACHIEVEMENTS_CATALOG: list[dict[str, Any]] = [
    {
        "id": "first_step",
        "name": "First Expedition",
        "icon": "🥾",
        "description": "Complete your first Wumpus World cave adventure.",
        "reward_coins": 20,
    },
    {
        "id": "gold_hunter",
        "name": "Treasure Seeker",
        "icon": "🪙",
        "description": "Find and grab the hidden gold chest inside a cave.",
        "reward_coins": 30,
    },
    {
        "id": "cave_champion",
        "name": "Cave Champion",
        "icon": "🏆",
        "description": "Escape the cave alive with the gold!",
        "reward_coins": 50,
    },
    {
        "id": "manual_hero",
        "name": "Tactical Commander",
        "icon": "🎮",
        "description": "Win an adventure controlling the explorer in Manual Mode!",
        "reward_coins": 60,
    },
    {
        "id": "smart_retreat",
        "name": "Wise Survivor",
        "icon": "🦉",
        "description": "Retreat safely when no guaranteed safe path remains.",
        "reward_coins": 35,
    },
    {
        "id": "master_mapper",
        "name": "Master Cartographer",
        "icon": "🗺️",
        "description": "Explore 5 or more rooms in a single adventure.",
        "reward_coins": 30,
    },
    {
        "id": "high_scorer",
        "name": "Cavern Legend",
        "icon": "⭐",
        "description": "Score 970 or more points in one adventure.",
        "reward_coins": 60,
    },
    {
        "id": "monster_tamer",
        "name": "Sharp Archer",
        "icon": "🏹",
        "description": "Defeat the Wumpus with a well-aimed arrow.",
        "reward_coins": 40,
    },
    {
        "id": "collector",
        "name": "Vault Collector",
        "icon": "🎁",
        "description": "Unlock 5 or more items in the Rewards Shop.",
        "reward_coins": 45,
    },
]

REWARDS_BY_ID = {item["id"]: item for item in REWARDS_CATALOG}
ACHIEVEMENTS_BY_ID = {item["id"]: item for item in ACHIEVEMENTS_CATALOG}


def get_connection(db_path: str = DB_PATH) -> sqlite3.Connection:
    """Create a SQLite connection with row factory enabled."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def _table_columns(conn: sqlite3.Connection, table_name: str) -> set[str]:
    rows = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
    return {r["name"] for r in rows}


def _seed_profile_defaults(conn: sqlite3.Connection, profile_id: int) -> None:
    """Ensure starter rewards and achievement rows exist for a profile."""
    now_str = datetime.now().isoformat(timespec="seconds")
    for reward in REWARDS_CATALOG:
        if reward["cost"] == 0:
            conn.execute(
                """
                INSERT OR IGNORE INTO unlocked_rewards (profile_id, reward_id, unlocked_at)
                VALUES (?, ?, ?)
                """,
                (profile_id, reward["id"], now_str),
            )
    for ach in ACHIEVEMENTS_CATALOG:
        conn.execute(
            """
            INSERT OR IGNORE INTO achievements (profile_id, id, unlocked, unlocked_at)
            VALUES (?, ?, 0, NULL)
            """,
            (profile_id, ach["id"]),
        )


def init_db(db_path: str = DB_PATH) -> None:
    """Initialize SQLite tables, migrate legacy schema if present, and seed defaults."""
    with get_connection(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )

        # Check if legacy single-profile tables exist and migrate cleanly
        existing_tables = {
            r["name"]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }

        if "player_profile" in existing_tables and "profile_id" not in _table_columns(conn, "unlocked_rewards"):
            # Migrate legacy single-profile DB into multi-profile schema preserving data
            conn.execute(
                """
                CREATE TABLE player_profile_new (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL DEFAULT 'Brave Explorer',
                    avatar_id TEXT NOT NULL DEFAULT 'avatar_knight',
                    theme_id TEXT NOT NULL DEFAULT 'theme_cavern',
                    effect_id TEXT NOT NULL DEFAULT 'effect_sparkle',
                    character_id TEXT NOT NULL DEFAULT 'char_default',
                    coins INTEGER NOT NULL DEFAULT 100,
                    xp INTEGER NOT NULL DEFAULT 0,
                    level INTEGER NOT NULL DEFAULT 1,
                    total_points INTEGER NOT NULL DEFAULT 0,
                    best_score INTEGER NOT NULL DEFAULT 0,
                    games_played INTEGER NOT NULL DEFAULT 0,
                    games_won INTEGER NOT NULL DEFAULT 0,
                    manual_wins INTEGER NOT NULL DEFAULT 0,
                    tutorial_completed INTEGER NOT NULL DEFAULT 0,
                    sound_enabled INTEGER NOT NULL DEFAULT 1,
                    developer_mode INTEGER NOT NULL DEFAULT 0,
                    daily_challenge_date TEXT NOT NULL DEFAULT '',
                    daily_challenge_progress INTEGER NOT NULL DEFAULT 0,
                    daily_challenge_claimed INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            conn.execute(
                """
                INSERT INTO player_profile_new (
                    id, name, avatar_id, theme_id, effect_id, character_id,
                    coins, xp, level, total_points, best_score, games_played, games_won,
                    tutorial_completed, sound_enabled, developer_mode,
                    daily_challenge_date, daily_challenge_progress, daily_challenge_claimed
                )
                SELECT id, name, avatar_id, theme_id, effect_id, character_id,
                    coins, xp, level, total_points, best_score, games_played, games_won,
                    tutorial_completed, sound_enabled, developer_mode,
                    daily_challenge_date, daily_challenge_progress, daily_challenge_claimed
                FROM player_profile
                """
            )
            conn.execute("DROP TABLE player_profile")
            conn.execute("ALTER TABLE player_profile_new RENAME TO player_profile")

            conn.execute(
                """
                CREATE TABLE unlocked_rewards_new (
                    profile_id INTEGER NOT NULL,
                    reward_id TEXT NOT NULL,
                    unlocked_at TEXT NOT NULL,
                    PRIMARY KEY (profile_id, reward_id)
                )
                """
            )
            conn.execute(
                "INSERT INTO unlocked_rewards_new (profile_id, reward_id, unlocked_at) SELECT 1, reward_id, unlocked_at FROM unlocked_rewards"
            )
            conn.execute("DROP TABLE unlocked_rewards")
            conn.execute("ALTER TABLE unlocked_rewards_new RENAME TO unlocked_rewards")

            conn.execute(
                """
                CREATE TABLE achievements_new (
                    profile_id INTEGER NOT NULL,
                    id TEXT NOT NULL,
                    unlocked INTEGER NOT NULL DEFAULT 0,
                    unlocked_at TEXT,
                    PRIMARY KEY (profile_id, id)
                )
                """
            )
            conn.execute(
                "INSERT INTO achievements_new (profile_id, id, unlocked, unlocked_at) SELECT 1, id, unlocked, unlocked_at FROM achievements"
            )
            conn.execute("DROP TABLE achievements")
            conn.execute("ALTER TABLE achievements_new RENAME TO achievements")

            conn.execute(
                """
                CREATE TABLE game_history_new (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    profile_id INTEGER NOT NULL DEFAULT 1,
                    board_id TEXT NOT NULL,
                    won INTEGER NOT NULL,
                    score INTEGER NOT NULL,
                    coins_earned INTEGER NOT NULL,
                    xp_earned INTEGER NOT NULL,
                    steps INTEGER NOT NULL,
                    mode TEXT NOT NULL DEFAULT 'ai',
                    played_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "INSERT INTO game_history_new (id, profile_id, board_id, won, score, coins_earned, xp_earned, steps, played_at) SELECT id, 1, board_id, won, score, coins_earned, xp_earned, steps, played_at FROM game_history"
            )
            conn.execute("DROP TABLE game_history")
            conn.execute("ALTER TABLE game_history_new RENAME TO game_history")
        else:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS player_profile (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL DEFAULT 'Brave Explorer',
                    avatar_id TEXT NOT NULL DEFAULT 'avatar_knight',
                    theme_id TEXT NOT NULL DEFAULT 'theme_cavern',
                    effect_id TEXT NOT NULL DEFAULT 'effect_sparkle',
                    character_id TEXT NOT NULL DEFAULT 'char_default',
                    coins INTEGER NOT NULL DEFAULT 100,
                    xp INTEGER NOT NULL DEFAULT 0,
                    level INTEGER NOT NULL DEFAULT 1,
                    total_points INTEGER NOT NULL DEFAULT 0,
                    best_score INTEGER NOT NULL DEFAULT 0,
                    games_played INTEGER NOT NULL DEFAULT 0,
                    games_won INTEGER NOT NULL DEFAULT 0,
                    manual_wins INTEGER NOT NULL DEFAULT 0,
                    tutorial_completed INTEGER NOT NULL DEFAULT 0,
                    sound_enabled INTEGER NOT NULL DEFAULT 1,
                    developer_mode INTEGER NOT NULL DEFAULT 0,
                    daily_challenge_date TEXT NOT NULL DEFAULT '',
                    daily_challenge_progress INTEGER NOT NULL DEFAULT 0,
                    daily_challenge_claimed INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS unlocked_rewards (
                    profile_id INTEGER NOT NULL,
                    reward_id TEXT NOT NULL,
                    unlocked_at TEXT NOT NULL,
                    PRIMARY KEY (profile_id, reward_id)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS achievements (
                    profile_id INTEGER NOT NULL,
                    id TEXT NOT NULL,
                    unlocked INTEGER NOT NULL DEFAULT 0,
                    unlocked_at TEXT,
                    PRIMARY KEY (profile_id, id)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS game_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    profile_id INTEGER NOT NULL DEFAULT 1,
                    board_id TEXT NOT NULL,
                    won INTEGER NOT NULL,
                    score INTEGER NOT NULL,
                    coins_earned INTEGER NOT NULL,
                    xp_earned INTEGER NOT NULL,
                    steps INTEGER NOT NULL,
                    mode TEXT NOT NULL DEFAULT 'ai',
                    played_at TEXT NOT NULL
                )
                """
            )

        # Ensure default profile #1 exists
        if "unlocked_level" not in _table_columns(conn, "player_profile"):
            conn.execute("ALTER TABLE player_profile ADD COLUMN unlocked_level INTEGER NOT NULL DEFAULT 1")

        today_str = date.today().isoformat()
        existing = conn.execute("SELECT id FROM player_profile LIMIT 1").fetchone()
        if not existing:
            cur = conn.execute(
                "INSERT INTO player_profile (name, daily_challenge_date) VALUES ('Brave Explorer', ?)",
                (today_str,),
            )
            first_id = cur.lastrowid or 1
        else:
            first_id = existing["id"]

        conn.execute(
            "INSERT OR IGNORE INTO app_settings (key, value) VALUES ('active_profile_id', ?)",
            (str(first_id),),
        )

        # Seed rewards and achievements for all profiles
        all_profiles = conn.execute("SELECT id FROM player_profile").fetchall()
        for p in all_profiles:
            _seed_profile_defaults(conn, p["id"])
        conn.commit()


def _get_active_profile_id(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT value FROM app_settings WHERE key = 'active_profile_id'").fetchone()
    if row:
        pid = int(row["value"])
        exists = conn.execute("SELECT id FROM player_profile WHERE id = ?", (pid,)).fetchone()
        if exists:
            return pid
    first = conn.execute("SELECT id FROM player_profile ORDER BY id ASC LIMIT 1").fetchone()
    return first["id"] if first else 1


def _refresh_daily_challenge(conn: sqlite3.Connection, profile_id: int) -> None:
    """Reset daily challenge progress automatically when a new day starts."""
    today_str = date.today().isoformat()
    row = conn.execute(
        "SELECT daily_challenge_date FROM player_profile WHERE id = ?",
        (profile_id,),
    ).fetchone()
    if row and row["daily_challenge_date"] != today_str:
        conn.execute(
            """
            UPDATE player_profile
            SET daily_challenge_date = ?,
                daily_challenge_progress = 0,
                daily_challenge_claimed = 0
            WHERE id = ?
            """,
            (today_str, profile_id),
        )


def list_profiles(db_path: str = DB_PATH) -> dict[str, Any]:
    """Return all saved player profiles and the active profile ID."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        active_id = _get_active_profile_id(conn)
        rows = conn.execute(
            "SELECT id, name, avatar_id, level, coins, games_played, games_won FROM player_profile ORDER BY id ASC"
        ).fetchall()
        profiles = []
        for r in rows:
            p = dict(r)
            p["active"] = p["id"] == active_id
            p["avatar_icon"] = REWARDS_BY_ID.get(p["avatar_id"], {}).get("icon", "🧭")
            profiles.append(p)
        return {"active_profile_id": active_id, "profiles": profiles}


def create_profile(name: str, avatar_id: str = "avatar_knight", db_path: str = DB_PATH) -> dict[str, Any]:
    """Create a brand-new player profile with separate stats and switch to it."""
    init_db(db_path)
    clean_name = (name or "").strip()[:24] or "New Explorer"
    if avatar_id not in REWARDS_BY_ID or REWARDS_BY_ID[avatar_id]["cost"] > 0:
        avatar_id = "avatar_knight"
    today_str = date.today().isoformat()

    with get_connection(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO player_profile (name, avatar_id, daily_challenge_date) VALUES (?, ?, ?)",
            (clean_name, avatar_id, today_str),
        )
        new_id = cur.lastrowid
        _seed_profile_defaults(conn, new_id)
        conn.execute(
            "INSERT OR REPLACE INTO app_settings (key, value) VALUES ('active_profile_id', ?)",
            (str(new_id),),
        )
        conn.commit()
    return get_player_data(db_path)


def switch_profile(profile_id: int, db_path: str = DB_PATH) -> tuple[bool, dict[str, Any]]:
    """Switch active player profile to profile_id."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        exists = conn.execute("SELECT id FROM player_profile WHERE id = ?", (profile_id,)).fetchone()
        if not exists:
            return False, get_player_data(db_path)
        conn.execute(
            "INSERT OR REPLACE INTO app_settings (key, value) VALUES ('active_profile_id', ?)",
            (str(profile_id),),
        )
        conn.commit()
    return True, get_player_data(db_path)


def get_player_data(db_path: str = DB_PATH) -> dict[str, Any]:
    """Return active player profile, achievements, rewards, missions, and profile list."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        pid = _get_active_profile_id(conn)
        _refresh_daily_challenge(conn, pid)
        conn.commit()

        profile_row = conn.execute("SELECT * FROM player_profile WHERE id = ?", (pid,)).fetchone()
        profile = dict(profile_row)

        xp = profile["xp"]
        level = 1 + (xp // XP_PER_LEVEL)
        xp_in_level = xp % XP_PER_LEVEL
        profile["level"] = level
        profile["xp_in_level"] = xp_in_level
        profile["xp_for_next"] = XP_PER_LEVEL
        profile["xp_percent"] = round((xp_in_level / XP_PER_LEVEL) * 100)

        unlocked_rows = conn.execute(
            "SELECT reward_id, unlocked_at FROM unlocked_rewards WHERE profile_id = ?",
            (pid,),
        ).fetchall()
        unlocked_set = {r["reward_id"] for r in unlocked_rows}

        rewards = []
        for item in REWARDS_CATALOG:
            r_copy = dict(item)
            r_copy["unlocked"] = item["id"] in unlocked_set
            r_copy["equipped"] = item["id"] in {
                profile["avatar_id"],
                profile["theme_id"],
                profile["effect_id"],
                profile["character_id"],
            }
            rewards.append(r_copy)

        ach_rows = conn.execute(
            "SELECT id, unlocked, unlocked_at FROM achievements WHERE profile_id = ?",
            (pid,),
        ).fetchall()
        ach_status = {r["id"]: dict(r) for r in ach_rows}
        achievements = []
        for item in ACHIEVEMENTS_CATALOG:
            st = ach_status.get(item["id"], {"unlocked": 0, "unlocked_at": None})
            a_copy = dict(item)
            a_copy["unlocked"] = bool(st["unlocked"])
            a_copy["unlocked_at"] = st["unlocked_at"]
            achievements.append(a_copy)

        history_rows = conn.execute(
            "SELECT * FROM game_history WHERE profile_id = ? ORDER BY id DESC LIMIT 8",
            (pid,),
        ).fetchall()

        won_boards = {
            r["board_id"]
            for r in conn.execute(
                "SELECT DISTINCT board_id FROM game_history WHERE profile_id = ? AND won = 1",
                (pid,),
            ).fetchall()
        }

        missions = [
            {
                "id": "m_first_win",
                "title": "Conquer Sunny Treasure Cave",
                "done": "1" in won_boards,
                "reward": "+40 Coins",
            },
            {
                "id": "m_manual",
                "title": "Win a Cave in Manual Mode",
                "done": profile.get("manual_wins", 0) >= 1,
                "reward": "+60 Coins",
            },
            {
                "id": "m_crystal",
                "title": "Beat Crystal Abyss (Level 4)",
                "done": "4" in won_boards,
                "reward": "+75 Coins",
            },
        ]

        return {
            "profile": profile,
            "rewards": rewards,
            "achievements": achievements,
            "recent_games": [dict(r) for r in history_rows],
            "missions": missions,
            "won_boards": sorted(list(won_boards)),
            "daily_challenge": {
                "title": "Cave Explorer's Quest",
                "description": "Win 1 cave adventure today to earn a bonus chest!",
                "target": 1,
                "progress": profile["daily_challenge_progress"],
                "claimed": bool(profile["daily_challenge_claimed"]),
                "reward_coins": 50,
                "reward_xp": 40,
            },
        }


def update_profile_settings(
    updates: dict[str, Any],
    db_path: str = DB_PATH,
) -> dict[str, Any]:
    """Update editable player name, tutorial flag, sound, dev mode, or equipped items."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        pid = _get_active_profile_id(conn)
        unlocked_rows = conn.execute(
            "SELECT reward_id FROM unlocked_rewards WHERE profile_id = ?",
            (pid,),
        ).fetchall()
        unlocked_set = {r["reward_id"] for r in unlocked_rows}

        allowed_fields: dict[str, Any] = {}
        if "name" in updates and isinstance(updates["name"], str):
            clean_name = updates["name"].strip()[:24]
            if clean_name:
                allowed_fields["name"] = clean_name

        if "tutorial_completed" in updates:
            allowed_fields["tutorial_completed"] = 1 if updates["tutorial_completed"] else 0

        if "sound_enabled" in updates:
            allowed_fields["sound_enabled"] = 1 if updates["sound_enabled"] else 0

        if "developer_mode" in updates:
            allowed_fields["developer_mode"] = 1 if updates["developer_mode"] else 0

        for col, cat in (
            ("avatar_id", "avatar"),
            ("theme_id", "theme"),
            ("effect_id", "effect"),
            ("character_id", "character"),
        ):
            if col in updates:
                val = updates[col]
                if val in unlocked_set and REWARDS_BY_ID.get(val, {}).get("category") == cat:
                    allowed_fields[col] = val

        if allowed_fields:
            set_clause = ", ".join(f"{k} = ?" for k in allowed_fields)
            conn.execute(
                f"UPDATE player_profile SET {set_clause} WHERE id = ?",
                list(allowed_fields.values()) + [pid],
            )
            conn.commit()

    return get_player_data(db_path)


def purchase_reward(reward_id: str, db_path: str = DB_PATH) -> tuple[bool, str, dict[str, Any]]:
    """Purchase a reward item safely for the active profile."""
    init_db(db_path)
    reward = REWARDS_BY_ID.get(reward_id)
    if not reward:
        return False, "Reward item not found.", get_player_data(db_path)

    with get_connection(db_path) as conn:
        pid = _get_active_profile_id(conn)
        already = conn.execute(
            "SELECT reward_id FROM unlocked_rewards WHERE profile_id = ? AND reward_id = ?",
            (pid, reward_id),
        ).fetchone()
        if already:
            return False, "You already own this item!", get_player_data(db_path)

        profile = conn.execute("SELECT coins FROM player_profile WHERE id = ?", (pid,)).fetchone()
        if profile["coins"] < reward["cost"]:
            return False, "Not enough coins yet! Play more adventures to earn coins.", get_player_data(db_path)

        new_coins = profile["coins"] - reward["cost"]
        now_str = datetime.now().isoformat(timespec="seconds")

        conn.execute("UPDATE player_profile SET coins = ? WHERE id = ?", (new_coins, pid))
        conn.execute(
            "INSERT INTO unlocked_rewards (profile_id, reward_id, unlocked_at) VALUES (?, ?, ?)",
            (pid, reward_id, now_str),
        )

        cat_to_col = {
            "avatar": "avatar_id",
            "theme": "theme_id",
            "effect": "effect_id",
            "character": "character_id",
        }
        col = cat_to_col.get(reward["category"])
        if col:
            conn.execute(f"UPDATE player_profile SET {col} = ? WHERE id = ?", (reward_id, pid))

        total_unlocked = conn.execute(
            "SELECT COUNT(*) AS cnt FROM unlocked_rewards WHERE profile_id = ?",
            (pid,),
        ).fetchone()["cnt"]
        if total_unlocked >= 5:
            _unlock_achievement_tx(conn, pid, "collector", now_str)

        conn.commit()

    return True, f"Unlocked and equipped {reward['name']}!", get_player_data(db_path)


def _unlock_achievement_tx(
    conn: sqlite3.Connection,
    profile_id: int,
    ach_id: str,
    now_str: str,
) -> dict[str, Any] | None:
    """Unlock an achievement inside an open transaction and award its bonus coins."""
    row = conn.execute(
        "SELECT unlocked FROM achievements WHERE profile_id = ? AND id = ?",
        (profile_id, ach_id),
    ).fetchone()
    if not row or row["unlocked"]:
        return None

    ach = ACHIEVEMENTS_BY_ID.get(ach_id)
    if not ach:
        return None

    conn.execute(
        "UPDATE achievements SET unlocked = 1, unlocked_at = ? WHERE profile_id = ? AND id = ?",
        (now_str, profile_id, ach_id),
    )
    conn.execute(
        "UPDATE player_profile SET coins = coins + ? WHERE id = ?",
        (ach["reward_coins"], profile_id),
    )
    return ach


def award_instant_coins(amount: int, db_path: str = DB_PATH) -> dict[str, Any]:
    """Immediately add earned coins to the active player's SQLite balance."""
    init_db(db_path)
    if amount <= 0:
        return get_player_data(db_path)
    with get_connection(db_path) as conn:
        pid = _get_active_profile_id(conn)
        conn.execute("UPDATE player_profile SET coins = coins + ? WHERE id = ?", (amount, pid))
        conn.commit()
    return get_player_data(db_path)


def record_game_completion(
    board_id: str,
    won: bool,
    score: int,
    has_gold: bool,
    wumpus_killed: bool,
    visited_count: int,
    steps: int,
    escaped_safely: bool,
    mode: str = "ai",
    level_num: int | None = None,
    bonus_coins: int = 0,
    db_path: str = DB_PATH,
) -> dict[str, Any]:
    """Record a finished game for the active profile, granting coins, XP, and badges."""
    init_db(db_path)
    now_str = datetime.now().isoformat(timespec="seconds")

    coins_earned = 15 + max(0, bonus_coins)
    xp_earned = 25
    stars = 0
    if won:
        stars = 3 if score >= 975 else (2 if score >= 950 else 1)

    if visited_count >= 3:
        coins_earned += min(20, visited_count * 3)
        xp_earned += min(25, visited_count * 4)

    if has_gold:
        coins_earned += 25
        xp_earned += 30

    if wumpus_killed:
        coins_earned += 20
        xp_earned += 25

    if won:
        coins_earned += 60 + max(0, score // 100)
        xp_earned += 80
        if mode == "manual":
            coins_earned += 25
            xp_earned += 30
    elif escaped_safely:
        coins_earned += 15
        xp_earned += 20

    newly_unlocked: list[dict[str, Any]] = []
    daily_completed_now = False

    with get_connection(db_path) as conn:
        pid = _get_active_profile_id(conn)
        _refresh_daily_challenge(conn, pid)
        profile = conn.execute("SELECT * FROM player_profile WHERE id = ?", (pid,)).fetchone()

        new_xp = profile["xp"] + xp_earned
        old_level = 1 + (profile["xp"] // XP_PER_LEVEL)
        new_level = 1 + (new_xp // XP_PER_LEVEL)
        leveled_up = new_level > old_level

        new_best = score if profile["games_played"] == 0 else max(profile["best_score"], score)
        points_add = max(0, score)
        manual_win_add = 1 if (won and mode == "manual") else 0
        current_unlocked = profile["unlocked_level"] if "unlocked_level" in profile.keys() else 1
        new_unlocked_level = current_unlocked
        if won and level_num is not None and level_num >= current_unlocked and current_unlocked < 100:
            new_unlocked_level = min(100, level_num + 1)

        conn.execute(
            """
            UPDATE player_profile
            SET coins = coins + ?,
                xp = ?,
                level = ?,
                total_points = total_points + ?,
                best_score = ?,
                games_played = games_played + 1,
                games_won = games_won + ?,
                manual_wins = manual_wins + ?,
                unlocked_level = ?
            WHERE id = ?
            """,
            (coins_earned, new_xp, new_level, points_add, new_best, 1 if won else 0, manual_win_add, new_unlocked_level, pid),
        )

        if won and not profile["daily_challenge_claimed"]:
            new_prog = min(1, profile["daily_challenge_progress"] + 1)
            if new_prog >= 1:
                daily_completed_now = True
                coins_earned += 50
                xp_earned += 40
                new_xp += 40
                new_level = 1 + (new_xp // XP_PER_LEVEL)
                leveled_up = new_level > old_level
                conn.execute(
                    """
                    UPDATE player_profile
                    SET coins = coins + 50,
                        xp = ?,
                        level = ?,
                        daily_challenge_progress = 1,
                        daily_challenge_claimed = 1
                    WHERE id = ?
                    """,
                    (new_xp, new_level, pid),
                )

        checks = [
            ("first_step", True),
            ("gold_hunter", has_gold),
            ("cave_champion", won),
            ("manual_hero", won and mode == "manual"),
            ("smart_retreat", (not won) and escaped_safely and steps >= 1),
            ("master_mapper", visited_count >= 5),
            ("high_scorer", score >= 970),
            ("monster_tamer", wumpus_killed),
        ]
        for ach_id, condition in checks:
            if condition:
                unlocked_ach = _unlock_achievement_tx(conn, pid, ach_id, now_str)
                if unlocked_ach:
                    newly_unlocked.append(unlocked_ach)

        conn.execute(
            """
            INSERT INTO game_history (profile_id, board_id, won, score, coins_earned, xp_earned, steps, mode, played_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (pid, board_id, 1 if won else 0, score, coins_earned, xp_earned, steps, mode, now_str),
        )
        conn.commit()

    return {
        "coins_earned": coins_earned,
        "xp_earned": xp_earned,
        "stars": stars,
        "leveled_up": leveled_up,
        "new_level": new_level,
        "newly_unlocked_achievements": newly_unlocked,
        "daily_completed_now": daily_completed_now,
        "player_data": get_player_data(db_path),
    }
