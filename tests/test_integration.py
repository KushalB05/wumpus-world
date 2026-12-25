"""Integration tests for the Wumpus World AI project.

Covers:
- Board 1 (Standard Textbook Layout): safe exploration, gold collection at (2,3), safe climb out.
- Board 2 (Multi-Clue Deduction): hazard deduction from multiple visited cells, safe route unlocking.
- Board 3 (No Safe Move Left): safe retreat and climb when uncertainty prevents safe forward progress.
- Death condition: score penalty and termination upon hazard entry.
- Full autonomous loop execution without hardcoded paths.
"""

import pytest

from agent import WumpusAgent
from environment import WumpusEnvironment
from knowledge_base import WumpusKnowledgeBase
from main import PREDEFINED_BOARDS


def run_simulation(env: WumpusEnvironment, kb: WumpusKnowledgeBase, agent: WumpusAgent, max_steps: int = 60) -> int:
    """Run an autonomous simulation loop until termination or max_steps."""
    percepts = env.get_percepts()
    steps = 0

    while not env.game_over and steps < max_steps:
        action = agent.select_action(percepts, env.agent_pos, env.agent_dir)
        percepts = env.step(action)
        steps += 1

    return steps


class TestPredefinedBoards:
    """Integration tests on the three required deterministic demonstration boards."""

    def test_board_1_standard_textbook(self) -> None:
        """Board 1: Russell & Norvig Fig 7.2 textbook layout.

        Wumpus at (1,3), Gold at (2,3), Pits at [(3,1), (3,3), (4,4)].
        The agent must explore safely, collect gold at (2,3), return to (1,1)
        and climb out to win.
        """
        cfg = PREDEFINED_BOARDS["1"]
        env = WumpusEnvironment(
            grid_size=4,
            wumpus_pos=cfg["wumpus_pos"],
            gold_pos=cfg["gold_pos"],
            pits=cfg["pits"],
        )
        kb = WumpusKnowledgeBase(grid_size=4)
        agent = WumpusAgent(kb, start_pos=(1, 1), start_dir="RIGHT")

        steps = run_simulation(env, kb, agent, max_steps=50)

        assert env.won is True
        assert env.game_over is True
        assert env.has_gold is True
        assert env.agent_pos == (1, 1)
        assert env.score > 900
        assert steps < 40
        # Agent should have visited gold pos (2,3)
        assert (2, 3) in kb.visited
        # Initial safe cells should be proven
        assert (1, 1) in kb.visited

    def test_board_2_multi_clue_deduction(self) -> None:
        """Board 2: Multi-Clue Deduction.

        Wumpus at (1,3), Gold at (3,2), Pit at (3,1).
        Agent visits (2,1) [breeze] and (1,2) [clean/stench],
        combining clues to deduce that (3,1) is a confirmed pit,
        which unlocks a safe route to (2,2) and (3,2).
        """
        cfg = PREDEFINED_BOARDS["2"]
        env = WumpusEnvironment(
            grid_size=4,
            wumpus_pos=cfg["wumpus_pos"],
            gold_pos=cfg["gold_pos"],
            pits=cfg["pits"],
        )
        kb = WumpusKnowledgeBase(grid_size=4)
        agent = WumpusAgent(kb, start_pos=(1, 1), start_dir="RIGHT")

        steps = run_simulation(env, kb, agent, max_steps=50)

        assert env.won is True
        assert env.game_over is True
        assert env.has_gold is True
        assert env.agent_pos == (1, 1)
        assert env.score > 900
        # Multi-clue inference must confirm the pit at (3,1)
        assert (3, 1) in kb.confirmed_pits
        # Wumpus at (1,3) should be confirmed
        assert (1, 3) in kb.confirmed_wumpus
        # Agent safely retrieved gold at (3,2)
        assert (3, 2) in kb.visited

    def test_board_3_no_safe_move_left(self) -> None:
        """Board 3: No Safe Move Left.

        Wumpus at (2,1), Pit at (1,2), Gold at (4,4).
        Percepts at (1,1) are Breeze and Stench.
        Neither (2,1) nor (1,2) is safe.
        The agent must not blindly enter any dangerous cell and must safely climb out.
        """
        cfg = PREDEFINED_BOARDS["3"]
        env = WumpusEnvironment(
            grid_size=4,
            wumpus_pos=cfg["wumpus_pos"],
            gold_pos=cfg["gold_pos"],
            pits=cfg["pits"],
        )
        kb = WumpusKnowledgeBase(grid_size=4)
        agent = WumpusAgent(kb, start_pos=(1, 1), start_dir="RIGHT")

        steps = run_simulation(env, kb, agent, max_steps=10)

        assert env.game_over is True
        assert env.won is False
        assert env.agent_pos == (1, 1)
        # Agent did not die (-1000 penalty avoided)
        assert env.score == -1
        assert steps == 1
        # Unknown adjacent cells were correctly identified as hazardous
        assert (1, 2) in kb.possible_pits or (1, 2) in kb.possible_wumpus
        assert (2, 1) in kb.possible_pits or (2, 1) in kb.possible_wumpus
        assert (1, 2) not in kb.safe
        assert (2, 1) not in kb.safe


class TestIntegrationScenarios:
    """Additional integration checks for edge cases and game integrity."""

    def test_agent_never_accesses_hidden_env_state(self) -> None:
        """Verify agent only consumes public interfaces."""
        env = WumpusEnvironment(grid_size=4, pits=[(2, 1)], wumpus_pos=(1, 2), gold_pos=(3, 3))
        kb = WumpusKnowledgeBase(grid_size=4)
        agent = WumpusAgent(kb)

        # Agent attributes must not hold env references
        assert not hasattr(agent, "env")
        assert not hasattr(kb, "env")
        assert not hasattr(agent, "pits")
        assert not hasattr(kb, "pits")

    def test_shooting_and_navigating_dead_wumpus_cell(self) -> None:
        """Verify agent can kill Wumpus and safely enter its cell."""
        # Wumpus at (2,1) directly in front of agent facing RIGHT at (1,1)
        env = WumpusEnvironment(grid_size=4, wumpus_pos=(2, 1), pits=[], gold_pos=(3, 1))
        # Arrow shot kills Wumpus
        percepts = env.step("Shoot")
        assert env.wumpus_alive is False
        assert percepts["Scream"] is True

        # Now forward into dead Wumpus cell is safe
        move_percepts = env.step("Forward")
        assert env.agent_pos == (2, 1)
        assert env.game_over is False


class TestGameRunnerInterface:
    """Verify GameRunner controls, board switching, rendering, and step logic."""

    def test_game_runner_initialization_and_reset(self) -> None:
        from main import GameRunner
        runner = GameRunner(board_id="1", show_debug=False)
        assert runner.board_id == "1"
        assert runner.show_debug is False
        assert runner.step_count == 0
        assert runner.env.agent_pos == (1, 1)

        # Step forward
        runner.step()
        assert runner.step_count == 1

        # Reset with different board
        runner.reset(board_id="3")
        assert runner.board_id == "3"
        assert runner.step_count == 0
        assert runner.env.agent_pos == (1, 1)

    def test_game_runner_render_output(self, capsys) -> None:
        from main import GameRunner
        runner = GameRunner(board_id="1", show_debug=True)
        runner.render()
        captured = capsys.readouterr()
        assert "WUMPUS WORLD SIMULATION" in captured.out
        assert "GRID VIEW" in captured.out
        assert "REASONING LOG" in captured.out
        assert "DEBUG: Hidden Board Shown" in captured.out


class TestWebApplicationEndpoints:
    """Verify Flask web server routes, SQLite persistence, and simulation interaction."""

    def test_index_route(self) -> None:
        from app import app
        client = app.test_client()
        response = client.get("/")
        assert response.status_code == 200
        assert b"Wumpus World Adventures" in response.data

    def test_api_state_and_step(self) -> None:
        from app import app
        client = app.test_client()
        # Reset to Board 1
        res_reset = client.post("/api/reset", json={"board_id": "1"})
        assert res_reset.status_code == 200
        data_reset = res_reset.get_json()
        assert data_reset["board_id"] == "1"
        assert data_reset["step_count"] == 0
        assert "friendly_explanation" in data_reset
        assert "player_data" in data_reset

        # Step
        res_step = client.post("/api/step")
        assert res_step.status_code == 200
        data_step = res_step.get_json()
        assert data_step["step_count"] == 1
        assert "reasoning_log" in data_step
        assert len(data_step["reasoning_log"]) > 0

    def test_database_persistence_and_rewards(self, tmp_path) -> None:
        from database import (
            get_player_data,
            init_db,
            purchase_reward,
            record_game_completion,
            update_profile_settings,
        )

        db_file = str(tmp_path / "test_adventure.db")
        init_db(db_file)

        # Profile edit persists
        updated = update_profile_settings({"name": "Leo", "tutorial_completed": True}, db_path=db_file)
        assert updated["profile"]["name"] == "Leo"
        assert updated["profile"]["tutorial_completed"] == 1

        # Initial coins = 100; cannot buy 150-coin item (prevents negative balance)
        ok_expensive, _, data_after_fail = purchase_reward("avatar_dragon", db_path=db_file)
        assert ok_expensive is False
        assert data_after_fail["profile"]["coins"] == 100

        # Can buy 50-coin item
        ok_buy, _, data_after_buy = purchase_reward("avatar_wizard", db_path=db_file)
        assert ok_buy is True
        assert data_after_buy["profile"]["coins"] == 50
        assert data_after_buy["profile"]["avatar_id"] == "avatar_wizard"

        # Duplicate purchase prevented
        ok_dup, _, data_after_dup = purchase_reward("avatar_wizard", db_path=db_file)
        assert ok_dup is False
        assert data_after_dup["profile"]["coins"] == 50

        # Game completion awards coins, XP, level, and achievements
        summary = record_game_completion(
            board_id="1",
            won=True,
            score=979,
            has_gold=True,
            wumpus_killed=False,
            visited_count=6,
            steps=21,
            escaped_safely=True,
            db_path=db_file,
        )
        assert summary["coins_earned"] > 0
        assert summary["xp_earned"] > 0
        reloaded = get_player_data(db_file)
        assert reloaded["profile"]["games_played"] == 1
        assert reloaded["profile"]["games_won"] == 1
        assert reloaded["profile"]["best_score"] == 979
        unlocked_ids = {a["id"] for a in reloaded["achievements"] if a["unlocked"]}
        assert "first_step" in unlocked_ids
        assert "gold_hunter" in unlocked_ids
        assert "cave_champion" in unlocked_ids
        assert "high_scorer" in unlocked_ids

    def test_manual_gameplay_and_multi_profiles(self, tmp_path) -> None:
        from app import app
        from database import create_profile, get_player_data, init_db, list_profiles, purchase_reward, switch_profile

        client = app.test_client()
        client.post("/api/reset", json={"board_id": "1", "play_mode": "manual"})

        # Move UP from (1,1) facing RIGHT -> turns LEFT to UP (-1) and Forward (-1) to (1,2)
        res_up = client.post("/api/manual_action", json={"move_dir": "UP"})
        assert res_up.status_code == 200
        state_up = res_up.get_json()["state"]
        assert state_up["agent_pos"] == [1, 2]
        assert state_up["agent_dir"] == "UP"
        assert state_up["score"] == -2
        assert state_up["play_mode"] == "manual"

        # Multi-profile isolation test
        db_file = str(tmp_path / "multi_prof.db")
        init_db(db_file)
        purchase_reward("avatar_wizard", db_path=db_file)  # profile 1 spends 50 coins -> 50 left
        p2_data = create_profile("Maya", db_path=db_file)
        assert p2_data["profile"]["name"] == "Maya"
        assert p2_data["profile"]["coins"] == 100

        profs = list_profiles(db_file)
        assert len(profs["profiles"]) == 2
        ok, p1_reloaded = switch_profile(1, db_path=db_file)
        assert ok is True
        assert p1_reloaded["profile"]["coins"] == 50
        assert get_player_data(db_file)["profile"]["id"] == 1

    def test_100_levels_and_3d_runner_endpoints(self) -> None:
        from app import app
        from levels import WORLDS, get_level_config

        assert len(WORLDS) == 5
        l1 = get_level_config(1)
        l100 = get_level_config(100)
        assert l1["world_name"] == "Enchanted Forest"
        assert l100["world_name"] == "Lost Treasure Realm"
        assert l100["speed"] > l1["speed"]

        client = app.test_client()
        res_lvls = client.get("/api/levels")
        assert res_lvls.status_code == 200
        assert len(res_lvls.get_json()["worlds"]) == 5

        res_start = client.post("/api/runner/start", json={"level": 1})
        assert res_start.status_code == 200
        assert res_start.get_json()["level_config"]["level"] == 1

        res_clue = client.post("/api/runner/ai_clue")
        assert res_clue.status_code == 200
        assert "clue" in res_clue.get_json()

        res_shoot = client.post("/api/runner/shoot", json={"dragon_in_sight": True})
        assert res_shoot.status_code == 200
        assert res_shoot.get_json()["hit"] is True

    def test_unified_3d_puzzle_ai_solve_and_level_unlock(self, tmp_path) -> None:
        from app import WebSimulation
        from database import get_player_data, init_db

        db_file = str(tmp_path / "prog.db")
        init_db(db_file)
        sim = WebSimulation(board_id="1", db_path=db_file)

        # Solve Level 1 using real Python AI Agent
        for _ in range(45):
            st = sim.step()
            if st["game_over"]:
                break

        assert st["game_over"] is True
        assert st["won"] is True
        assert st["level_config"]["level"] == 1
        assert st["reward_summary"]["stars"] >= 1
        reloaded = get_player_data(db_file)
        assert reloaded["profile"]["unlocked_level"] == 2

    def test_manual_mode_hides_solution_and_gold_updates_coins(self, tmp_path) -> None:
        from app import WebSimulation
        from database import get_player_data, init_db

        db_file = str(tmp_path / "manual_strict.db")
        init_db(db_file)
        sim = WebSimulation(board_id="1", db_path=db_file)
        sim.reset(board_id="1", play_mode="manual")

        st0 = sim.get_state()
        assert st0["hidden"] is None
        assert st0["kb"]["confirmed_pits"] == []
        assert st0["kb"]["confirmed_wumpus"] == []
        assert st0["kb"]["safe"] == [[1, 1]]

        # Instant coin pickup test
        initial_coins = get_player_data(db_file)["profile"]["coins"]
        sim.bonus_pickups["1,2"] = {"type": "coin", "value": 5}
        _, _, st1 = sim.manual_action(move_dir="UP")
        assert st1["hidden"] is None
        assert get_player_data(db_file)["profile"]["coins"] == initial_coins + 5

        # Dragon fire hit reduces lives
        assert st1["lives"] == 3
        st_hit = sim.dragon_fire_hit()
        assert st_hit["lives"] == 2
