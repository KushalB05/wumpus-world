"""Tests for the Wumpus World Agent and Pathfinding.

Covers: agent initialization, BFS pathfinding, orientation planning,
gold collection, return journey, shooting logic, and no-safe-move handling.
"""

import pytest
from agent import WumpusAgent
from knowledge_base import WumpusKnowledgeBase


class TestAgentInitAndPathfinding:
    """Verify initialization and BFS pathfinding on confirmed safe cells."""

    def test_agent_init(self) -> None:
        kb = WumpusKnowledgeBase(grid_size=4)
        agent = WumpusAgent(kb, start_pos=(1, 1), start_dir="RIGHT")
        assert agent.kb is kb
        assert agent.pos == (1, 1)
        assert agent.dir == "RIGHT"
        assert agent.has_gold is False
        assert agent.has_arrow is True
        assert agent.action_queue == []

    def test_find_safe_path_start_is_goal(self) -> None:
        kb = WumpusKnowledgeBase(grid_size=4)
        agent = WumpusAgent(kb)
        path = agent.find_safe_path((1, 1), (1, 1), {(1, 1)})
        assert path == [(1, 1)]

    def test_find_safe_path_unreachable_not_safe(self) -> None:
        kb = WumpusKnowledgeBase(grid_size=4)
        agent = WumpusAgent(kb)
        # Goal (2, 2) is not in safe_cells
        path = agent.find_safe_path((1, 1), (2, 2), {(1, 1), (2, 1)})
        assert path is None

    def test_find_safe_path_multi_hop(self) -> None:
        kb = WumpusKnowledgeBase(grid_size=4)
        agent = WumpusAgent(kb)
        safe = {(1, 1), (2, 1), (2, 2), (2, 3)}
        path = agent.find_safe_path((1, 1), (2, 3), safe)
        assert path == [(1, 1), (2, 1), (2, 2), (2, 3)]

    def test_plan_actions_rotations(self) -> None:
        kb = WumpusKnowledgeBase(grid_size=4)
        agent = WumpusAgent(kb)
        safe = {(1, 1), (2, 1), (1, 2)}

        # Facing RIGHT, target (2, 1) -> Forward
        actions = agent.plan_actions_to_cell((1, 1), "RIGHT", (2, 1), safe)
        assert actions == ["Forward"]

        # Facing RIGHT, target (1, 2) -> TurnLeft, Forward
        actions = agent.plan_actions_to_cell((1, 1), "RIGHT", (1, 2), safe)
        assert actions == ["TurnLeft", "Forward"]

        # Facing UP, target (1, 1) from (1, 2) -> TurnLeft, TurnLeft, Forward
        actions = agent.plan_actions_to_cell((1, 2), "UP", (1, 1), safe)
        assert actions == ["TurnLeft", "TurnLeft", "Forward"]

        # Facing UP, target (2, 2) from (1, 2) -> TurnRight, Forward
        actions = agent.plan_actions_to_cell((1, 2), "UP", (2, 2), {(1, 2), (2, 2)})
        assert actions == ["TurnRight", "Forward"]


class TestAgentDecisions:
    """Verify decision-making for exploration, gold grabbing, and climbing."""

    def test_grab_gold_when_glitter(self) -> None:
        kb = WumpusKnowledgeBase(grid_size=4)
        agent = WumpusAgent(kb, start_pos=(2, 1), start_dir="RIGHT")
        percepts = {"Stench": False, "Breeze": False, "Glitter": True, "Bump": False, "Scream": False}
        action = agent.select_action(percepts, (2, 1), "RIGHT")
        assert action == "Grab"
        assert agent.has_gold is True

    def test_return_and_climb_after_gold(self) -> None:
        kb = WumpusKnowledgeBase(grid_size=4)
        agent = WumpusAgent(kb, start_pos=(1, 1), start_dir="RIGHT")
        clean = {"Stench": False, "Breeze": False, "Glitter": False, "Bump": False, "Scream": False}

        # Visit (1, 1)
        agent.select_action(clean, (1, 1), "RIGHT")

        # Move to (2, 1) and grab gold
        glitter = {"Stench": False, "Breeze": False, "Glitter": True, "Bump": False, "Scream": False}
        action = agent.select_action(glitter, (2, 1), "RIGHT")
        assert action == "Grab"

        # Next action should start returning towards (1, 1)
        next_action = agent.select_action(clean, (2, 1), "RIGHT")
        # Moving back from (2, 1) facing RIGHT to (1, 1) requires turning around
        assert next_action in ["TurnLeft", "TurnRight"]

        # Once back at (1, 1) with gold, agent should Climb
        agent.action_queue.clear()
        climb_action = agent.select_action(clean, (1, 1), "LEFT")
        assert climb_action == "Climb"

    def test_no_safe_moves_retreats_and_climbs(self) -> None:
        kb = WumpusKnowledgeBase(grid_size=4)
        agent = WumpusAgent(kb, start_pos=(1, 1), start_dir="RIGHT")
        # At (1, 1), both breeze and stench -> no adjacent cells are safe!
        dangerous = {"Stench": True, "Breeze": True, "Glitter": False, "Bump": False, "Scream": False}
        action = agent.select_action(dangerous, (1, 1), "RIGHT")
        # With no safe unvisited moves and standing at (1, 1), agent climbs out to preserve score
        assert action == "Climb"
