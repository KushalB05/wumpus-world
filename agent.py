"""Wumpus World Autonomous Agent Module.

Implements a knowledge-based agent that explores the 4x4 Wumpus World
grid using logical reasoning. The agent receives percepts from the
environment, updates its knowledge base via TELL, queries safe cells
via ASK, and plans movement using BFS pathfinding.

Classes:
    WumpusAgent: Autonomous agent that uses a WumpusKnowledgeBase
    to make safe exploration decisions without accessing hidden
    environment state.
"""

from __future__ import annotations

from collections import deque
from typing import Optional

DIRECTIONS: list[str] = ["RIGHT", "UP", "LEFT", "DOWN"]


class WumpusAgent:
    """Knowledge-based autonomous agent for Wumpus World.

    Attributes:
        kb: WumpusKnowledgeBase instance maintaining beliefs and inferences.
        pos: Current (col, row) position of the agent.
        dir: Current facing direction ("RIGHT", "UP", "LEFT", "DOWN").
        has_gold: Whether the agent is holding the gold.
        has_arrow: Whether the agent still possesses its arrow.
        action_queue: Queue of planned low-level actions to execute.
    """

    def __init__(
        self,
        kb,
        start_pos: tuple[int, int] = (1, 1),
        start_dir: str = "RIGHT",
    ) -> None:
        self.kb = kb
        self.pos: tuple[int, int] = start_pos
        self.dir: str = start_dir
        self.has_gold: bool = False
        self.has_arrow: bool = True
        self.action_queue: list[str] = []

    # ----------------------------------------------------------------
    # Pathfinding & Movement Planning
    # ----------------------------------------------------------------

    def find_safe_path(
        self,
        start: tuple[int, int],
        goal: tuple[int, int],
        safe_cells: set[tuple[int, int]],
    ) -> Optional[list[tuple[int, int]]]:
        """Find the shortest path of coordinates from start to goal via BFS.

        Traverses strictly through cells present in safe_cells.

        Args:
            start: Starting (col, row).
            goal: Target (col, row).
            safe_cells: Set of cells confirmed safe for traversal.

        Returns:
            List of coordinate tuples from start to goal inclusive, or None
            if no safe path exists.
        """
        if start == goal:
            return [start]
        if goal not in safe_cells:
            return None

        queue: deque[tuple[tuple[int, int], list[tuple[int, int]]]] = deque([(start, [start])])
        visited: set[tuple[int, int]] = {start}

        while queue:
            current, path = queue.popleft()
            col, row = current

            for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                neighbour = (col + dc, row + dr)
                if (
                    neighbour in safe_cells
                    and neighbour not in visited
                    and 1 <= neighbour[0] <= self.kb.size
                    and 1 <= neighbour[1] <= self.kb.size
                ):
                    if neighbour == goal:
                        return path + [neighbour]
                    visited.add(neighbour)
                    queue.append((neighbour, path + [neighbour]))

        return None

    @staticmethod
    def _turns_to_dir(curr_dir: str, target_dir: str) -> list[str]:
        """Generate minimum rotation actions from curr_dir to target_dir."""
        idx_curr = DIRECTIONS.index(curr_dir)
        idx_target = DIRECTIONS.index(target_dir)
        diff = (idx_target - idx_curr) % 4
        if diff == 0:
            return []
        if diff == 1:
            return ["TurnLeft"]
        if diff == 2:
            return ["TurnLeft", "TurnLeft"]
        return ["TurnRight"]

    def plan_actions_to_cell(
        self,
        start_pos: tuple[int, int],
        start_dir: str,
        target_pos: tuple[int, int],
        safe_cells: set[tuple[int, int]],
    ) -> list[str]:
        """Generate low-level actions to navigate from start to target.

        Uses BFS to find a path through safe_cells, then generates
        rotation (TurnLeft / TurnRight) and Forward actions.

        Args:
            start_pos: Starting (col, row).
            start_dir: Starting orientation.
            target_pos: Target (col, row).
            safe_cells: Set of known safe cells.

        Returns:
            List of actions: TurnLeft, TurnRight, Forward. Empty if already
            at target_pos or if target_pos is unreachable.
        """
        path = self.find_safe_path(start_pos, target_pos, safe_cells)
        if not path or len(path) <= 1:
            return []

        actions: list[str] = []
        curr_pos = start_pos
        curr_dir = start_dir

        for next_pos in path[1:]:
            dc = next_pos[0] - curr_pos[0]
            dr = next_pos[1] - curr_pos[1]

            if dc == 1:
                target_dir = "RIGHT"
            elif dc == -1:
                target_dir = "LEFT"
            elif dr == 1:
                target_dir = "UP"
            else:
                target_dir = "DOWN"

            turns = self._turns_to_dir(curr_dir, target_dir)
            actions.extend(turns)
            actions.append("Forward")

            curr_dir = target_dir
            curr_pos = next_pos

        return actions

    # ----------------------------------------------------------------
    # Decision Making
    # ----------------------------------------------------------------

    def select_action(
        self,
        percepts: dict[str, bool],
        pos: tuple[int, int],
        direction: str,
    ) -> str:
        """Select the next best action given current percepts and state.

        Workflow:
        1. Update agent position and direction.
        2. TELL percepts to knowledge base.
        3. If Glitter is detected, Grab gold.
        4. If holding gold, navigate back to (1, 1) and Climb.
        5. If actions remain in action_queue, execute next action.
        6. Query KB for safe unvisited cells and plan route.
        7. If no safe exploration exists, evaluate shooting Wumpus or safely exit.

        Args:
            percepts: Current environmental percepts dict.
            pos: Current (col, row) position.
            direction: Current orientation.

        Returns:
            Action string: Forward, TurnLeft, TurnRight, Grab, Shoot, Climb.
        """
        self.pos = pos
        self.dir = direction

        # 1. Update Knowledge Base
        self.kb.tell(self.pos, percepts)

        # 2. Gold grab
        if percepts.get("Glitter", False) and not self.has_gold:
            self.has_gold = True
            self.action_queue.clear()
            return "Grab"

        # 3. If carrying gold, return to (1, 1) and climb
        if self.has_gold:
            if self.pos == (1, 1):
                return "Climb"
            if self.action_queue:
                return self.action_queue.pop(0)

            actions = self.plan_actions_to_cell(self.pos, self.dir, (1, 1), self.kb.safe)
            if actions:
                self.action_queue = actions
                return self.action_queue.pop(0)
            return "Climb"

        # 4. If ongoing queued actions, execute next
        if self.action_queue:
            return self.action_queue.pop(0)

        # 5. Safe exploration: find nearest safe unvisited cell
        safe_unvisited = self.kb.ask_safe_unvisited()
        if safe_unvisited:
            best_actions: Optional[list[str]] = None
            # Sort for deterministic plan selection
            for target in sorted(safe_unvisited):
                actions = self.plan_actions_to_cell(self.pos, self.dir, target, self.kb.safe)
                if actions:
                    if best_actions is None or len(actions) < len(best_actions):
                        best_actions = actions

            if best_actions:
                self.action_queue = best_actions
                return self.action_queue.pop(0)

        # 6. Shooting opportunity: if Wumpus is confirmed and alive
        if self.has_arrow and self.kb.wumpus_alive and len(self.kb.confirmed_wumpus) == 1:
            w_pos = list(self.kb.confirmed_wumpus)[0]

            # In same column:
            if self.pos[0] == w_pos[0]:
                target_dir = "UP" if w_pos[1] > self.pos[1] else "DOWN"
                if self.dir == target_dir:
                    self.has_arrow = False
                    return "Shoot"
                turns = self._turns_to_dir(self.dir, target_dir)
                self.action_queue = turns[1:] + ["Shoot"]
                self.has_arrow = False
                return turns[0]

            # In same row:
            if self.pos[1] == w_pos[1]:
                target_dir = "RIGHT" if w_pos[0] > self.pos[0] else "LEFT"
                if self.dir == target_dir:
                    self.has_arrow = False
                    return "Shoot"
                turns = self._turns_to_dir(self.dir, target_dir)
                self.action_queue = turns[1:] + ["Shoot"]
                self.has_arrow = False
                return turns[0]

            # Try moving to an aligned safe cell
            aligned_safe = [
                c for c in self.kb.safe
                if (c[0] == w_pos[0] or c[1] == w_pos[1])
                and self.find_safe_path(self.pos, c, self.kb.safe) is not None
            ]
            if aligned_safe:
                aligned_safe.sort(
                    key=lambda c: len(self.find_safe_path(self.pos, c, self.kb.safe) or [])
                )
                actions = self.plan_actions_to_cell(self.pos, self.dir, aligned_safe[0], self.kb.safe)
                if actions:
                    self.action_queue = actions
                    return self.action_queue.pop(0)

        # 7. No safe moves or actions left: safely retreat to (1, 1) and climb
        if self.pos == (1, 1):
            return "Climb"

        actions = self.plan_actions_to_cell(self.pos, self.dir, (1, 1), self.kb.safe)
        if actions:
            self.action_queue = actions
            return self.action_queue.pop(0)

        return "Climb"
