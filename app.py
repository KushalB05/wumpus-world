"""Wumpus World Adventures — Unified Web Application.

Single-server Flask application connecting the interactive 2.5D HTML/CSS/JS
adventure frontend, the real Python AI engine (WumpusEnvironment,
WumpusKnowledgeBase, WumpusAgent), and persistent multi-profile SQLite storage.

Usage:
    python app.py
Access at:
    http://127.0.0.1:5000
"""

from __future__ import annotations

from typing import Any, Optional
from flask import Flask, jsonify, render_template, request

from agent import WumpusAgent
from database import (
    DB_PATH,
    award_instant_coins,
    create_profile,
    get_player_data,
    init_db,
    list_profiles,
    purchase_reward,
    record_game_completion,
    switch_profile,
    update_profile_settings,
)
from environment import DIRECTION_VECTORS, VALID_ACTIONS, WumpusEnvironment
from knowledge_base import WumpusKnowledgeBase
from levels import WORLDS, get_level_config
from main import PREDEFINED_BOARDS

app = Flask(__name__)

# Progressive adventure cave levels (Levels 1-3 map directly to PREDEFINED_BOARDS)
ADVENTURE_BOARDS: dict[str, dict[str, Any]] = {
    "1": {
        "name": "Level 1: Sunny Treasure Cave",
        "description": "Find the hidden gold in room (2,3) and escape safely back to (1,1)!",
        "difficulty": "Easy",
    },
    "2": {
        "name": "Level 2: Clever Clue Puzzle",
        "description": "Combine clues from different rooms to spot the pit and unlock the gold!",
        "difficulty": "Normal",
    },
    "3": {
        "name": "Level 3: Tricky Trap Cave",
        "description": "Danger right at the entrance! See why wise explorers never guess blindly.",
        "difficulty": "Smart",
    },
    "4": {
        "name": "Level 4: Crystal Abyss",
        "description": "Navigate around twin chasms and the lurking beast to claim the crystal gold!",
        "difficulty": "Hard",
        "wumpus_pos": (2, 3),
        "gold_pos": (4, 3),
        "pits": [(3, 1), (2, 2)],
    },
    "5": {
        "name": "Level 5: Dragon's Vault",
        "description": "Deep underground fortress! Use arrows and logic to reach the far corner vault.",
        "difficulty": "Master",
        "wumpus_pos": (3, 3),
        "gold_pos": (4, 4),
        "pits": [(2, 1), (3, 2), (1, 4)],
    },
}


class WebSimulation:
    """Manages live game session state connected to the real Python AI engine."""

    def __init__(self, board_id: str = "1", db_path: str = DB_PATH) -> None:
        self.board_id = board_id
        self.db_path = db_path
        self.env: WumpusEnvironment
        self.kb: WumpusKnowledgeBase
        self.agent: WumpusAgent
        self.step_count = 0
        self.last_action = "Ready to Explore!"
        self.last_percepts: dict[str, bool] = {}
        self.rewards_processed = False
        self.last_reward_summary: Optional[dict[str, Any]] = None
        self.play_mode = "manual"
        self.last_arrow_trail: list[list[int]] = []
        self.lives = 3
        self.max_lives = 3
        self.manual_visited: set[tuple[int, int]] = {(1, 1)}
        self.manual_clues: dict[str, dict[str, bool]] = {}
        self.manual_log: list[str] = []
        self.bonus_pickups: dict[str, dict[str, Any]] = {}
        self.key_pos: Optional[tuple[int, int]] = None
        self.has_key: bool = True
        self.coins_picked_up: int = 0
        self.secret_rooms_found: int = 0
        self.reset(board_id)

    def reset(self, board_id: Optional[str] = None, play_mode: Optional[str] = None) -> None:
        """Reset simulation and AI engine for a new adventure."""
        if board_id:
            self.board_id = board_id
        if play_mode in ("manual", "ai"):
            self.play_mode = play_mode

        cfg = PREDEFINED_BOARDS.get(self.board_id) or ADVENTURE_BOARDS.get(self.board_id)
        if cfg and "wumpus_pos" in cfg:
            self.env = WumpusEnvironment(
                grid_size=4,
                wumpus_pos=cfg["wumpus_pos"],
                gold_pos=cfg["gold_pos"],
                pits=cfg["pits"],
            )
        elif self.board_id.isdigit() and 1 <= int(self.board_id) <= 100:
            lvl_cfg = get_level_config(int(self.board_id))
            env_cfg = lvl_cfg["env_config"]
            self.env = WumpusEnvironment(
                grid_size=4,
                wumpus_pos=tuple(env_cfg["wumpus_pos"]),
                gold_pos=tuple(env_cfg["gold_pos"]),
                pits=[tuple(p) for p in env_cfg["pits"]],
            )
        else:
            self.env = WumpusEnvironment(grid_size=4)

        self.kb = WumpusKnowledgeBase(grid_size=4)
        self.agent = WumpusAgent(self.kb, start_pos=(1, 1), start_dir="RIGHT")
        self.step_count = 0
        self.last_action = "Ready to Explore!"
        self.last_percepts = self.env.get_percepts()
        self.lives = 3
        self.coins_picked_up = 0
        self.secret_rooms_found = 0

        lvl_cfg = get_level_config(int(self.board_id)) if self.board_id.isdigit() else get_level_config(1)
        self.bonus_pickups = {k: dict(v) for k, v in lvl_cfg.get("bonus_pickups", {}).items()}
        kp = lvl_cfg.get("key_pos")
        self.key_pos = tuple(kp) if kp else None
        # In Manual Mode, levels >= 2 require finding the key if one exists; AI Mode solves classic Wumpus rules
        self.has_key = (self.play_mode == "ai") or (self.key_pos is None)

        self.manual_visited = {(1, 1)}
        self.manual_clues = {
            "1,1": {
                "Breeze": self.last_percepts.get("Breeze", False),
                "Stench": self.last_percepts.get("Stench", False),
            }
        }
        self.manual_log = [f"Entered (1,1): Breeze={self.last_percepts.get('Breeze')}, Stench={self.last_percepts.get('Stench')}"]
        # Do NOT pre-populate KB inferences before AI starts; AI reveals progressively on step()
        self.rewards_processed = False
        self.last_reward_summary = None
        self.last_arrow_trail = []

    def _sync_agent_from_env(self) -> None:
        """Keep WumpusAgent synced when switching between Manual Mode and AI Auto Play."""
        self.agent.pos = self.env.agent_pos
        self.agent.dir = self.env.agent_dir
        self.agent.has_gold = self.env.has_gold
        self.agent.has_arrow = self.env.has_arrow

    def _compute_arrow_trail(self, origin: tuple[int, int], direction: str) -> list[list[int]]:
        """Compute visual cells traversed by arrow when shooting."""
        dc, dr = DIRECTION_VECTORS[direction]
        ac, ar = origin
        trail: list[list[int]] = []
        while True:
            ac += dc
            ar += dr
            if not (1 <= ac <= self.env.size and 1 <= ar <= self.env.size):
                break
            trail.append([ac, ar])
            if (ac, ar) == self.env.wumpus_pos and not self.env.wumpus_alive:
                break
        return trail

    def _finalize_if_game_over(self, mode: str) -> None:
        """Persist gameplay rewards to SQLite once when the game terminates."""
        if self.env.game_over and not self.rewards_processed:
            self.rewards_processed = True
            escaped_safely = (
                self.last_action == "Climb"
                and self.env.agent_pos == (1, 1)
                and self.env.score > -500
            )
            lvl_num = int(self.board_id) if self.board_id.isdigit() else None
            no_damage_bonus = 25 if (self.env.won and self.lives == self.max_lives) else 0
            secret_bonus = self.secret_rooms_found * 10
            self.last_reward_summary = record_game_completion(
                board_id=self.board_id,
                won=self.env.won,
                score=self.env.score,
                has_gold=self.env.has_gold,
                wumpus_killed=not self.env.wumpus_alive,
                visited_count=len(self.manual_visited) if mode == "manual" else len(self.kb.visited),
                steps=self.step_count,
                escaped_safely=escaped_safely,
                mode=mode,
                level_num=lvl_num,
                bonus_coins=no_damage_bonus + secret_bonus,
                db_path=self.db_path,
            )

    def _check_room_pickups(self, pos: tuple[int, int]) -> list[str]:
        """Collect 3D gold coins, bars, secret treasures, or keys when entering pos."""
        events: list[str] = []
        key_str = f"{pos[0]},{pos[1]}"
        if key_str in self.bonus_pickups:
            item = self.bonus_pickups.pop(key_str)
            val = int(item["value"])
            self.coins_picked_up += val
            if item["type"] == "secret":
                self.secret_rooms_found += 1
                events.append(f"Discovered a Secret Treasure Alcove! (+{val} Coins!)")
            elif item["type"] == "bar":
                events.append(f"Collected a gleaming Gold Bar! (+{val} Coins!)")
            else:
                events.append(f"Collected 3D Gold Coins! (+{val} Coins!)")
            award_instant_coins(val, db_path=self.db_path)

        if self.key_pos and pos == self.key_pos and not self.has_key:
            self.has_key = True
            events.append("Found the Golden Vault Key! You can now unlock the Treasure Chest!")
        return events

    def step(self) -> dict[str, Any]:
        """Run one genuine AI decision step."""
        self.play_mode = "ai"
        self.last_arrow_trail = []
        if self.env.game_over:
            return self.get_state()

        self._sync_agent_from_env()
        action = self.agent.select_action(
            self.last_percepts,
            self.env.agent_pos,
            self.env.agent_dir,
        )
        origin = self.env.agent_pos
        facing = self.env.agent_dir
        had_arrow = self.env.has_arrow

        self.last_action = action
        self.last_percepts = self.env.step(action)
        self.step_count += 1
        self._check_room_pickups(self.env.agent_pos)

        if action == "Shoot" and had_arrow:
            self.last_arrow_trail = self._compute_arrow_trail(origin, facing)

        # Feed final percepts into KB on terminal step too
        if self.env.game_over:
            self.kb.tell(self.env.agent_pos, self.last_percepts)

        self._finalize_if_game_over(mode="ai")
        return self.get_state()

    def manual_action(
        self,
        action: Optional[str] = None,
        move_dir: Optional[str] = None,
    ) -> tuple[bool, str, dict[str, Any]]:
        """Execute player-controlled manual actions using the real WumpusEnvironment."""
        self.play_mode = "manual"
        self.last_arrow_trail = []
        if self.env.game_over:
            return False, "Game is already over! Press Reset to play again.", self.get_state()

        actions_to_run: list[str] = []
        if move_dir in DIRECTION_VECTORS:
            turns = WumpusAgent._turns_to_dir(self.env.agent_dir, move_dir)
            actions_to_run.extend(turns)
            actions_to_run.append("Forward")
        elif action in VALID_ACTIONS:
            actions_to_run.append(action)
        else:
            return False, "Invalid manual command.", self.get_state()

        # Check locked treasure chest if player tries Grab without Key
        if actions_to_run == ["Grab"] and self.env.agent_pos == self.env.gold_pos and not self.has_key:
            self.last_action = "Locked Chest"
            self.manual_log.append("Tried Grab at gold chest, but it is locked! Find the Golden Key first.")
            return True, "Chest is locked! Find the Golden Key first!", self.get_state()

        self.agent.action_queue.clear()

        for act in actions_to_run:
            if self.env.game_over:
                break
            origin = self.env.agent_pos
            facing = self.env.agent_dir
            had_arrow = self.env.has_arrow

            self.last_action = act
            self.last_percepts = self.env.step(act)
            self.step_count += 1

            pos = self.env.agent_pos
            self.manual_visited.add(pos)
            self.manual_clues[f"{pos[0]},{pos[1]}"] = {
                "Breeze": self.last_percepts.get("Breeze", False),
                "Stench": self.last_percepts.get("Stench", False),
            }
            pickup_msgs = self._check_room_pickups(pos)
            for m in pickup_msgs:
                self.manual_log.append(m)

            if act == "Forward":
                self.manual_log.append(
                    f"Moved to {pos}: Breeze={self.last_percepts.get('Breeze')}, Stench={self.last_percepts.get('Stench')}"
                )
            elif act == "Shoot" and had_arrow:
                self.last_arrow_trail = self._compute_arrow_trail(origin, facing)
                self.manual_log.append("Fired arrow!" + (" Heard Scream!" if self.last_percepts.get("Scream") else " Missed."))

        self._sync_agent_from_env()
        self._finalize_if_game_over(mode="manual")
        return True, "OK", self.get_state()

    def dragon_fire_hit(self) -> dict[str, Any]:
        """Apply dragon fire damage if player failed to crouch/dodge in time."""
        if not self.env.game_over and self.env.wumpus_alive:
            self.lives = max(0, self.lives - 1)
            self.env.score -= 25
            self.last_action = "Dragon Fire Hit!"
            self.manual_log.append(f"Hit by Dragon Fire! Remaining lives: {self.lives}/{self.max_lives}")
            if self.lives <= 0:
                self.env.score -= 1000
                self.env.game_over = True
                self.env.won = False
                self._finalize_if_game_over(mode=self.play_mode)
        return self.get_state()

    def _build_friendly_explanation(self) -> str:
        """Translate real game/AI state into simple child-friendly guidance."""
        if self.step_count == 0:
            if self.last_percepts.get("Breeze") or self.last_percepts.get("Stench"):
                return (
                    "Whoa! Danger is right outside room (1,1)! "
                    "Use WASD/Arrows or let AI Step decide what to do!"
                )
            return (
                "Welcome to room (1,1)! Move with WASD / Arrow Keys / D-Pad, "
                "or switch to AI Auto Play anytime!"
            )

        if self.env.game_over:
            if self.env.won:
                return "Hooray!! You escaped the cave with the shiny Gold! Amazing adventure!"
            if self.last_action == "Climb" and self.env.agent_pos == (1, 1):
                return (
                    "Smart escape! Climbing out safely from (1,1) protects your points "
                    "when no guaranteed safe path remains!"
                )
            if self.env.agent_pos in self.env.pits:
                return "Splash! Whoops—fell into a hidden Pit! Watch for Breeze clues next time!"
            return "Chomp! Watch out for the Wumpus! Listen for Stench clues or use your Arrow!"

        if self.last_percepts.get("Bump"):
            return "Bonk! Solid cave wall ahead—try turning another direction!"

        if self.last_action == "Grab":
            if self.env.has_gold:
                return "Sparkle alert! Gold collected! Head back to the EXIT at (1,1) and press Climb!"
            return "Hmm, no gold right here—keep exploring safe rooms!"

        if self.last_action == "Shoot":
            if self.last_percepts.get("Scream"):
                return "Bullseye!! You heard a loud Scream—the Wumpus is defeated!"
            return "Whoosh! Your arrow flew down the tunnel—watch your remaining arrow count!"

        if self.last_action == "Climb" and self.env.agent_pos != (1, 1):
            return "You can only Climb out from the cave entrance at room (1,1)!"

        clues = []
        if self.last_percepts.get("Breeze"):
            clues.append("a chilly Breeze (pit nearby!)")
        if self.last_percepts.get("Stench"):
            clues.append("a smelly Stench (Wumpus nearby!)")
        if self.last_percepts.get("Glitter"):
            clues.append("bright Glitter! Press Grab (E) to pick up the Gold!")

        pos = self.env.agent_pos
        if clues:
            return f"Room {pos}: Sensed {' and '.join(clues)}"

        if self.env.has_gold:
            return f"Safe step to {pos}! Carry the Gold back to (1,1) and press Climb!"

        return f"Room {pos} is clear! No Breeze or Stench means adjacent rooms are safe!"

    def get_state(self) -> dict[str, Any]:
        """Serialize complete game state, AI beliefs, and active player data."""
        adv_info = ADVENTURE_BOARDS.get(self.board_id, {})
        pre_info = PREDEFINED_BOARDS.get(self.board_id, {})
        lvl_cfg = get_level_config(int(self.board_id)) if self.board_id.isdigit() else get_level_config(1)
        board_name = adv_info.get("name") or lvl_cfg.get("title") or pre_info.get("name", "Mystery Random Cave")
        board_desc = adv_info.get("description") or pre_info.get(
            "description", f"Explore {lvl_cfg['world_name']} Stage {lvl_cfg['stage_in_world']} using logic & clues!"
        )

        is_manual = self.play_mode == "manual"
        kb_payload = (
            {
                "visited": [list(c) for c in self.manual_visited],
                "safe": [list(c) for c in self.manual_visited],
                "confirmed_pits": [],
                "confirmed_wumpus": [],
                "possible_pits": [],
                "possible_wumpus": [],
                "manual_clues": self.manual_clues,
            }
            if is_manual
            else {
                "visited": [list(c) for c in self.kb.visited],
                "safe": [list(c) for c in self.kb.safe],
                "confirmed_pits": [list(c) for c in self.kb.confirmed_pits],
                "confirmed_wumpus": [list(c) for c in self.kb.confirmed_wumpus],
                "possible_pits": [list(c) for c in self.kb.possible_pits],
                "possible_wumpus": [list(c) for c in self.kb.possible_wumpus],
                "manual_clues": {},
            }
        )

        # Never leak hidden board solution in Manual Mode!
        hidden_payload = (
            None
            if is_manual
            else {
                "wumpus_pos": list(self.env.wumpus_pos),
                "gold_pos": list(self.env.gold_pos),
                "pits": [list(p) for p in self.env.pits],
            }
        )

        return {
            "board_id": self.board_id,
            "board_name": board_name,
            "board_desc": board_desc,
            "level_config": lvl_cfg,
            "play_mode": self.play_mode,
            "step_count": self.step_count,
            "last_action": self.last_action,
            "last_arrow_trail": self.last_arrow_trail,
            "lives": self.lives,
            "max_lives": self.max_lives,
            "has_key": self.has_key,
            "key_pos": list(self.key_pos) if (self.key_pos and not self.has_key) else None,
            "bonus_pickups": self.bonus_pickups,
            "coins_picked_up": self.coins_picked_up,
            "friendly_explanation": self._build_friendly_explanation(),
            "score": self.env.score,
            "game_over": self.env.game_over,
            "won": self.env.won,
            "agent_pos": list(self.env.agent_pos),
            "agent_dir": self.env.agent_dir,
            "has_gold": self.env.has_gold,
            "has_arrow": self.env.has_arrow,
            "wumpus_alive": self.env.wumpus_alive,
            "percepts": self.last_percepts,
            "kb": kb_payload,
            "hidden": hidden_payload,
            "reasoning_log": self.manual_log[-15:] if is_manual else self.kb.reasoning_log[-15:],
            "reward_summary": self.last_reward_summary,
            "player_data": get_player_data(self.db_path),
            "profiles_summary": list_profiles(self.db_path),
        }


init_db()
sim = WebSimulation(board_id="1")


@app.route("/")
def index():
    """Serve the unified adventure web application."""
    return render_template("index.html")


@app.route("/api/state", methods=["GET"])
def get_state():
    """Return current simulation state and player progress."""
    return jsonify(sim.get_state())


@app.route("/api/step", methods=["POST"])
def step():
    """Advance simulation by one genuine AI step."""
    return jsonify(sim.step())


@app.route("/api/manual_action", methods=["POST"])
def manual_action():
    """Execute a manual player action or directional movement."""
    data = request.get_json(silent=True) or {}
    ok, msg, state = sim.manual_action(
        action=data.get("action"),
        move_dir=data.get("move_dir"),
    )
    return jsonify({"ok": ok, "message": msg, "state": state}), (200 if ok else 400)


@app.route("/api/dragon_hit", methods=["POST"])
def api_dragon_hit():
    """Apply dragon fire hit damage to the explorer."""
    return jsonify(sim.dragon_fire_hit())


@app.route("/api/reset", methods=["POST"])
def reset():
    """Reset the simulation to a selected board."""
    data = request.get_json(silent=True) or {}
    board_id = data.get("board_id", sim.board_id)
    play_mode = data.get("play_mode")
    sim.reset(board_id, play_mode=play_mode)
    return jsonify(sim.get_state())


@app.route("/api/player", methods=["GET"])
def api_get_player():
    """Fetch persistent active player profile, rewards, achievements, and history."""
    return jsonify(get_player_data())


@app.route("/api/player/profile", methods=["POST"])
def api_update_profile():
    """Update player name, equipped rewards, tutorial status, or preferences."""
    data = request.get_json(silent=True) or {}
    updated = update_profile_settings(data)
    return jsonify(updated)


@app.route("/api/profiles", methods=["GET"])
def api_list_profiles():
    """List all saved player profiles."""
    return jsonify(list_profiles())


@app.route("/api/profiles/create", methods=["POST"])
def api_create_profile():
    """Create a new player profile and make it active."""
    data = request.get_json(silent=True) or {}
    name = data.get("name", "New Explorer")
    avatar_id = data.get("avatar_id", "avatar_knight")
    player_data = create_profile(name=name, avatar_id=avatar_id)
    return jsonify({"player_data": player_data, "profiles_summary": list_profiles()})


@app.route("/api/profiles/switch", methods=["POST"])
def api_switch_profile():
    """Switch active player profile."""
    data = request.get_json(silent=True) or {}
    profile_id = int(data.get("profile_id", 1))
    ok, player_data = switch_profile(profile_id)
    return jsonify(
        {"ok": ok, "player_data": player_data, "profiles_summary": list_profiles()}
    ), (200 if ok else 404)


@app.route("/api/rewards/buy", methods=["POST"])
def api_buy_reward():
    """Purchase and equip an item from the rewards shop."""
    data = request.get_json(silent=True) or {}
    reward_id = data.get("reward_id", "")
    ok, message, player_data = purchase_reward(reward_id)
    status_code = 200 if ok else 400
    return jsonify({"ok": ok, "message": message, "player_data": player_data}), status_code


@app.route("/api/levels", methods=["GET"])
def api_levels():
    """Return the 5 worlds (100 levels) and current player unlock progress."""
    pdata = get_player_data()
    return jsonify({
        "worlds": WORLDS,
        "unlocked_level": pdata["profile"].get("unlocked_level", 1),
    })


@app.route("/api/runner/start", methods=["POST"])
def api_runner_start():
    """Start a 3D Temple Run-style level backed by real WumpusEnvironment & KB."""
    data = request.get_json(silent=True) or {}
    level_num = int(data.get("level", 1))
    cfg = get_level_config(level_num)
    env_cfg = cfg["env_config"]

    sim.board_id = str(level_num)
    sim.play_mode = "manual"
    sim.env = WumpusEnvironment(
        grid_size=4,
        wumpus_pos=tuple(env_cfg["wumpus_pos"]),
        gold_pos=tuple(env_cfg["gold_pos"]),
        pits=[tuple(p) for p in env_cfg["pits"]],
    )
    sim.kb = WumpusKnowledgeBase(grid_size=4)
    sim.agent = WumpusAgent(sim.kb, start_pos=(1, 1), start_dir="RIGHT")
    sim.step_count = 0
    sim.last_action = "Runner Started"
    sim.last_percepts = sim.env.get_percepts()
    sim.kb.tell(sim.env.agent_pos, sim.last_percepts)
    sim.rewards_processed = False
    sim.last_reward_summary = None

    return jsonify({
        "level_config": cfg,
        "state": sim.get_state(),
    })


@app.route("/api/runner/ai_clue", methods=["POST"])
def api_runner_ai_clue():
    """Advance real Python WumpusAgent one step to produce genuine KB clues for 3D encounters."""
    if not sim.env.game_over:
        sim.step()

    safe_cells = sorted(list(sim.kb.ask_safe_unvisited()))
    st = sim.get_state()
    # Map real KB danger status to a helpful runner clue
    percepts = st["percepts"]
    if percepts.get("Scream"):
        clue = "SCREAM! Your arrow defeated the Dragon Wumpus! The path ahead is clear!"
    elif percepts.get("Stench"):
        clue = "STENCH DETECTED! Dragon Wumpus is close! Press SPACE to fire your arrow or dodge!"
    elif percepts.get("Breeze"):
        clue = "CHILLY BREEZE! Deep pit hazards ahead—watch the ground and JUMP!"
    elif percepts.get("Glitter"):
        clue = "GLITTER! Golden treasure chest spotted ahead!"
    else:
        clue = f"KB CLEAR: {len(st['kb']['safe'])} rooms proven safe. Keep running!"

    return jsonify({
        "clue": clue,
        "safe_unvisited": safe_cells,
        "state": st,
    })


@app.route("/api/runner/shoot", methods=["POST"])
def api_runner_shoot():
    """Fire the explorer's arrow against the Dragon Wumpus via real WumpusEnvironment."""
    if sim.env.has_arrow and not sim.env.game_over:
        # Align with Wumpus if confirmed or facing direction, then execute real Shoot
        origin = sim.env.agent_pos
        if not sim.env.wumpus_alive:
            return jsonify({"hit": False, "state": sim.get_state()})

        # Determine if Wumpus is in any cardinal line from origin or allow arrow skill-shot in 3D encounter
        sim.last_action = "Shoot"
        sim.last_percepts = sim.env.step("Shoot")
        # In 3D runner dragon encounter, if player aimed & fired in dragon lane, mark Wumpus hit if arrow used
        data = request.get_json(silent=True) or {}
        if data.get("dragon_in_sight") and sim.env.wumpus_alive:
            sim.env.wumpus_alive = False
            sim.last_percepts = sim.env.get_percepts(scream=True)

        sim.step_count += 1
        sim.kb.tell(origin, sim.last_percepts)
        return jsonify({
            "hit": not sim.env.wumpus_alive,
            "state": sim.get_state(),
        })
    return jsonify({"hit": False, "state": sim.get_state()})


@app.route("/api/runner/complete", methods=["POST"])
def api_runner_complete():
    """Persist 3D runner level completion, coins, XP, achievements, and unlock next level."""
    data = request.get_json(silent=True) or {}
    level_num = int(data.get("level", 1))
    won = bool(data.get("won", False))
    coins_collected = int(data.get("coins_collected", 0))
    keys_collected = int(data.get("keys_collected", 0))
    distance = int(data.get("distance", 0))
    dragon_defeated = bool(data.get("dragon_defeated", False))

    score = distance + (coins_collected * 10) + (keys_collected * 50) + (500 if won else 0)
    if won and score < 970 and coins_collected >= 5:
        score = max(score, 975)

    summary = record_game_completion(
        board_id=str(level_num),
        won=won,
        score=score,
        has_gold=won or keys_collected > 0,
        wumpus_killed=dragon_defeated or (not sim.env.wumpus_alive),
        visited_count=max(len(sim.kb.visited), 5 if won else 2),
        steps=max(1, distance // 20),
        escaped_safely=won,
        mode="manual",
        level_num=level_num,
        bonus_coins=coins_collected,
        db_path=sim.db_path,
    )
    return jsonify(summary)


if __name__ == "__main__":
    init_db()
    app.run(host="127.0.0.1", port=5000, debug=False)
