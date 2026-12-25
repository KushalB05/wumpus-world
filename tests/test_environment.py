"""Tests for the Wumpus World Environment.

Covers: initial state, percept generation (breeze, stench, glitter),
wall collision, agent rotation, forward movement, shooting, Wumpus
death, gold collection, scoring, and climbing.
"""

import pytest

from environment import WumpusEnvironment


# ====================================================================
# Helpers
# ====================================================================

def make_env(**overrides) -> WumpusEnvironment:
    """Create an environment with sensible deterministic defaults.

    Default board: Wumpus at (1,3), gold at (2,3), pit at (3,1).
    """
    defaults = dict(
        grid_size=4,
        wumpus_pos=(1, 3),
        gold_pos=(2, 3),
        pits=[(3, 1)],
    )
    defaults.update(overrides)
    return WumpusEnvironment(**defaults)


# ====================================================================
# 1. Initial State
# ====================================================================

class TestInitialState:
    """Verify that a fresh environment is configured correctly."""

    def test_agent_start_position(self) -> None:
        env = make_env()
        assert env.agent_pos == (1, 1)

    def test_agent_start_direction(self) -> None:
        env = make_env()
        assert env.agent_dir == "RIGHT"

    def test_has_arrow(self) -> None:
        env = make_env()
        assert env.has_arrow is True

    def test_has_no_gold(self) -> None:
        env = make_env()
        assert env.has_gold is False

    def test_wumpus_alive(self) -> None:
        env = make_env()
        assert env.wumpus_alive is True

    def test_score_zero(self) -> None:
        env = make_env()
        assert env.score == 0

    def test_game_not_over(self) -> None:
        env = make_env()
        assert env.game_over is False
        assert env.won is False

    def test_grid_size(self) -> None:
        env = make_env()
        assert env.size == 4

    def test_start_cell_safe(self) -> None:
        """(1,1) must never contain a pit or the Wumpus."""
        env = make_env()
        assert env.wumpus_pos != (1, 1)
        assert (1, 1) not in env.pits

    def test_fixed_board(self) -> None:
        """Fixed board configuration is respected."""
        env = make_env(wumpus_pos=(4, 4), gold_pos=(3, 2), pits=[(2, 1), (3, 3)])
        assert env.wumpus_pos == (4, 4)
        assert env.gold_pos == (3, 2)
        assert env.pits == {(2, 1), (3, 3)}


# ====================================================================
# 2. get_adjacent
# ====================================================================

class TestGetAdjacent:
    """Verify orthogonal neighbour calculation."""

    def test_corner_bottom_left(self) -> None:
        env = make_env()
        adj = set(env.get_adjacent((1, 1)))
        assert adj == {(2, 1), (1, 2)}

    def test_corner_top_right(self) -> None:
        env = make_env()
        adj = set(env.get_adjacent((4, 4)))
        assert adj == {(3, 4), (4, 3)}

    def test_edge_cell(self) -> None:
        env = make_env()
        adj = set(env.get_adjacent((2, 1)))
        assert adj == {(1, 1), (3, 1), (2, 2)}

    def test_interior_cell(self) -> None:
        env = make_env()
        adj = set(env.get_adjacent((2, 2)))
        assert adj == {(1, 2), (3, 2), (2, 1), (2, 3)}


# ====================================================================
# 3. Percept Generation
# ====================================================================

class TestPercepts:
    """Verify that percepts are generated correctly."""

    def test_no_percepts_at_start(self) -> None:
        """Agent at (1,1) with no adjacent hazards → all False."""
        env = make_env(wumpus_pos=(3, 3), pits=[])
        percepts = env.get_percepts()
        assert percepts == {
            "Stench": False, "Breeze": False,
            "Glitter": False, "Bump": False, "Scream": False,
        }

    # --- Breeze -----------------------------------------------------

    def test_breeze_adjacent_to_pit(self) -> None:
        """Pit at (2,1) → Breeze at (1,1)."""
        env = make_env(pits=[(2, 1)])
        percepts = env.get_percepts()
        assert percepts["Breeze"] is True

    def test_no_breeze_no_adjacent_pit(self) -> None:
        """Pit at (3,3) → no Breeze at (1,1)."""
        env = make_env(pits=[(3, 3)])
        percepts = env.get_percepts()
        assert percepts["Breeze"] is False

    def test_breeze_multiple_pits(self) -> None:
        """Two pits adjacent → still Breeze (not doubled)."""
        env = make_env(pits=[(2, 1), (1, 2)])
        percepts = env.get_percepts()
        assert percepts["Breeze"] is True

    # --- Stench -----------------------------------------------------

    def test_stench_adjacent_to_wumpus(self) -> None:
        """Wumpus at (1,2) → Stench at (1,1)."""
        env = make_env(wumpus_pos=(1, 2))
        percepts = env.get_percepts()
        assert percepts["Stench"] is True

    def test_no_stench_no_adjacent_wumpus(self) -> None:
        """Wumpus at (4,4) → no Stench at (1,1)."""
        env = make_env(wumpus_pos=(4, 4))
        percepts = env.get_percepts()
        assert percepts["Stench"] is False

    def test_no_stench_dead_wumpus(self) -> None:
        """Dead Wumpus adjacent → no Stench."""
        env = make_env(wumpus_pos=(1, 2))
        env.wumpus_alive = False
        percepts = env.get_percepts()
        assert percepts["Stench"] is False

    # --- Glitter ----------------------------------------------------

    def test_glitter_on_gold_cell(self) -> None:
        """Gold at (1,1) → Glitter at (1,1)."""
        env = make_env(gold_pos=(1, 1))
        percepts = env.get_percepts()
        assert percepts["Glitter"] is True

    def test_no_glitter_different_cell(self) -> None:
        """Gold at (2,3) → no Glitter at (1,1)."""
        env = make_env(gold_pos=(2, 3))
        percepts = env.get_percepts()
        assert percepts["Glitter"] is False

    def test_no_glitter_after_grab(self) -> None:
        """Glitter disappears after gold is grabbed."""
        env = make_env(gold_pos=(1, 1))
        env.step("Grab")
        assert env.has_gold is True
        percepts = env.get_percepts()
        assert percepts["Glitter"] is False


# ====================================================================
# 4. Movement — Forward
# ====================================================================

class TestForward:
    """Verify Forward action and wall collisions."""

    def test_move_right(self) -> None:
        env = make_env(pits=[])
        env.step("Forward")
        assert env.agent_pos == (2, 1)

    def test_move_up(self) -> None:
        env = make_env(pits=[])
        env.agent_dir = "UP"
        env.step("Forward")
        assert env.agent_pos == (1, 2)

    def test_move_left_from_center(self) -> None:
        env = make_env(pits=[])
        env.agent_pos = (3, 3)
        env.agent_dir = "LEFT"
        env.step("Forward")
        assert env.agent_pos == (2, 3)

    def test_move_down_from_center(self) -> None:
        env = make_env(pits=[])
        env.agent_pos = (3, 3)
        env.agent_dir = "DOWN"
        env.step("Forward")
        assert env.agent_pos == (3, 2)

    # --- Wall collisions (Bump) -------------------------------------

    def test_bump_left_wall(self) -> None:
        """Moving LEFT from col 1 → Bump, position unchanged."""
        env = make_env(pits=[])
        env.agent_dir = "LEFT"
        percepts = env.step("Forward")
        assert percepts["Bump"] is True
        assert env.agent_pos == (1, 1)

    def test_bump_bottom_wall(self) -> None:
        """Moving DOWN from row 1 → Bump."""
        env = make_env(pits=[])
        env.agent_dir = "DOWN"
        percepts = env.step("Forward")
        assert percepts["Bump"] is True
        assert env.agent_pos == (1, 1)

    def test_bump_right_wall(self) -> None:
        """Moving RIGHT from col 4 → Bump."""
        env = make_env(pits=[])
        env.agent_pos = (4, 2)
        env.agent_dir = "RIGHT"
        percepts = env.step("Forward")
        assert percepts["Bump"] is True
        assert env.agent_pos == (4, 2)

    def test_bump_top_wall(self) -> None:
        """Moving UP from row 4 → Bump."""
        env = make_env(pits=[])
        env.agent_pos = (2, 4)
        env.agent_dir = "UP"
        percepts = env.step("Forward")
        assert percepts["Bump"] is True
        assert env.agent_pos == (2, 4)

    def test_no_bump_on_valid_move(self) -> None:
        env = make_env(pits=[])
        percepts = env.step("Forward")
        assert percepts["Bump"] is False


# ====================================================================
# 5. Rotation
# ====================================================================

class TestRotation:
    """Verify TurnLeft and TurnRight cycle through directions."""

    def test_turn_left_cycle(self) -> None:
        """RIGHT → UP → LEFT → DOWN → RIGHT."""
        env = make_env()
        expected = ["UP", "LEFT", "DOWN", "RIGHT"]
        for d in expected:
            env.step("TurnLeft")
            assert env.agent_dir == d

    def test_turn_right_cycle(self) -> None:
        """RIGHT → DOWN → LEFT → UP → RIGHT."""
        env = make_env()
        expected = ["DOWN", "LEFT", "UP", "RIGHT"]
        for d in expected:
            env.step("TurnRight")
            assert env.agent_dir == d

    def test_turn_does_not_move(self) -> None:
        env = make_env()
        env.step("TurnLeft")
        assert env.agent_pos == (1, 1)
        env.step("TurnRight")
        assert env.agent_pos == (1, 1)


# ====================================================================
# 6. Shooting
# ====================================================================

class TestShooting:
    """Verify arrow mechanics, Wumpus death, and Scream percept."""

    def test_shoot_kills_wumpus_in_line(self) -> None:
        """Arrow travelling RIGHT hits Wumpus at (3,1)."""
        env = make_env(wumpus_pos=(3, 1), pits=[])
        percepts = env.step("Shoot")
        assert env.wumpus_alive is False
        assert percepts["Scream"] is True
        assert env.has_arrow is False

    def test_shoot_misses(self) -> None:
        """Arrow travelling RIGHT, Wumpus not in that row."""
        env = make_env(wumpus_pos=(2, 3), pits=[])
        percepts = env.step("Shoot")
        assert env.wumpus_alive is True
        assert percepts["Scream"] is False
        assert env.has_arrow is False

    def test_shoot_up(self) -> None:
        """Arrow travelling UP hits Wumpus at (1,3)."""
        env = make_env(wumpus_pos=(1, 3), pits=[])
        env.agent_dir = "UP"
        percepts = env.step("Shoot")
        assert env.wumpus_alive is False
        assert percepts["Scream"] is True

    def test_shoot_without_arrow(self) -> None:
        """Second shot has no effect (arrow already used)."""
        env = make_env(wumpus_pos=(3, 1), pits=[])
        env.step("Shoot")  # Uses arrow
        assert env.has_arrow is False
        score_before = env.score
        percepts = env.step("Shoot")  # No arrow
        assert percepts["Scream"] is False
        # Only −1 action cost (no additional −9 penalty).
        assert env.score == score_before - 1

    def test_shoot_scoring(self) -> None:
        """Shooting costs −10 total (−1 action + −9 arrow penalty)."""
        env = make_env(pits=[])
        env.step("Shoot")
        assert env.score == -10

    def test_enter_dead_wumpus_cell_safe(self) -> None:
        """Agent can walk onto a dead Wumpus cell without dying."""
        env = make_env(wumpus_pos=(2, 1), pits=[])
        env.step("Shoot")  # Kill Wumpus at (2,1)
        assert env.wumpus_alive is False
        env.step("Forward")  # Move to (2,1)
        assert env.agent_pos == (2, 1)
        assert env.game_over is False


# ====================================================================
# 7. Death
# ====================================================================

class TestDeath:
    """Verify death by pit and by live Wumpus."""

    def test_death_by_pit(self) -> None:
        env = make_env(pits=[(2, 1)])
        env.step("Forward")  # Move into pit at (2,1)
        assert env.game_over is True
        assert env.won is False
        assert env.agent_pos == (2, 1)

    def test_death_by_wumpus(self) -> None:
        env = make_env(wumpus_pos=(2, 1), pits=[])
        env.step("Forward")  # Move into Wumpus at (2,1)
        assert env.game_over is True
        assert env.won is False

    def test_death_score_pit(self) -> None:
        """Death by pit: −1 (action) + −1000 (death) = −1001."""
        env = make_env(pits=[(2, 1)])
        env.step("Forward")
        assert env.score == -1001

    def test_death_score_wumpus(self) -> None:
        """Death by Wumpus: −1 (action) + −1000 (death) = −1001."""
        env = make_env(wumpus_pos=(2, 1), pits=[])
        env.step("Forward")
        assert env.score == -1001

    def test_actions_ignored_after_game_over(self) -> None:
        """No state changes after death."""
        env = make_env(pits=[(2, 1)])
        env.step("Forward")  # Die
        score = env.score
        pos = env.agent_pos
        env.step("Forward")  # Should be ignored
        assert env.score == score
        assert env.agent_pos == pos


# ====================================================================
# 8. Gold Collection
# ====================================================================

class TestGoldCollection:
    """Verify Grab action and Glitter percept interaction."""

    def test_grab_gold(self) -> None:
        """Grab on gold cell sets has_gold = True."""
        env = make_env(gold_pos=(2, 1), pits=[])
        env.step("Forward")  # Move to (2,1)
        env.step("Grab")
        assert env.has_gold is True

    def test_grab_no_gold(self) -> None:
        """Grab on empty cell does nothing."""
        env = make_env(gold_pos=(4, 4), pits=[])
        env.step("Grab")
        assert env.has_gold is False

    def test_glitter_before_grab(self) -> None:
        """Glitter percept is True when arriving at gold cell."""
        env = make_env(gold_pos=(2, 1), pits=[])
        percepts = env.step("Forward")  # Arrive at gold cell
        assert percepts["Glitter"] is True

    def test_no_glitter_after_grab(self) -> None:
        """Glitter disappears after Grab."""
        env = make_env(gold_pos=(2, 1), pits=[])
        env.step("Forward")
        env.step("Grab")
        percepts = env.get_percepts()
        assert percepts["Glitter"] is False


# ====================================================================
# 9. Climbing
# ====================================================================

class TestClimbing:
    """Verify Climb action at (1,1) and elsewhere."""

    def test_climb_with_gold_wins(self) -> None:
        """Climb at (1,1) with gold → game won."""
        env = make_env(gold_pos=(1, 1), pits=[])
        env.step("Grab")
        env.step("Climb")
        assert env.game_over is True
        assert env.won is True

    def test_climb_without_gold(self) -> None:
        """Climb at (1,1) without gold → game over but not won."""
        env = make_env(pits=[])
        env.step("Climb")
        assert env.game_over is True
        assert env.won is False

    def test_climb_not_at_start(self) -> None:
        """Climb at a non-(1,1) cell does nothing."""
        env = make_env(pits=[])
        env.step("Forward")  # Move to (2,1)
        env.step("Climb")
        assert env.game_over is False


# ====================================================================
# 10. Scoring
# ====================================================================

class TestScoring:
    """Verify cumulative score calculations."""

    def test_action_cost(self) -> None:
        """Each action costs −1."""
        env = make_env(pits=[])
        env.step("TurnLeft")
        assert env.score == -1
        env.step("TurnRight")
        assert env.score == -2

    def test_win_score(self) -> None:
        """Grab at (1,1) + Climb = −1 − 1 + 1000 = 998."""
        env = make_env(gold_pos=(1, 1), pits=[])
        env.step("Grab")     # −1
        env.step("Climb")    # −1 + 1000
        assert env.score == 998

    def test_full_game_score(self) -> None:
        """Move right, grab gold, move back left, climb.

        Forward(−1) + Grab(−1) + TurnLeft(−1) + TurnLeft(−1)
        + Forward(−1) + Climb(−1 + 1000) = 994.
        """
        env = make_env(gold_pos=(2, 1), pits=[], wumpus_pos=(4, 4))
        env.step("Forward")    # (2,1), −1
        env.step("Grab")       # −2
        env.step("TurnLeft")   # face UP, −3
        env.step("TurnLeft")   # face LEFT, −4
        env.step("Forward")    # (1,1), −5
        env.step("Climb")      # −6 + 1000
        assert env.score == 994
        assert env.won is True

    def test_shoot_and_explore_score(self) -> None:
        """Shoot (−10) + Forward (−1) = −11."""
        env = make_env(pits=[], wumpus_pos=(4, 4))
        env.step("Shoot")     # −10
        env.step("Forward")   # −11
        assert env.score == -11


# ====================================================================
# 11. Invalid Actions
# ====================================================================

class TestInvalidActions:
    """Verify that unrecognised action strings are rejected."""

    def test_invalid_action_raises(self) -> None:
        env = make_env()
        with pytest.raises(ValueError, match="Invalid action"):
            env.step("Jump")

    def test_case_sensitive(self) -> None:
        env = make_env()
        with pytest.raises(ValueError):
            env.step("forward")
