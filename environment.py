"""Wumpus World Environment Module.

Implements the 4x4 Wumpus World grid environment as described in
Russell & Norvig's "Artificial Intelligence: A Modern Approach".

Classes:
    WumpusEnvironment: The game world that generates percepts and
    executes agent actions. Maintains hidden state (pit locations,
    Wumpus position, gold position) that the agent cannot access
    directly.

Coordinate Convention:
    (col, row) where (1,1) is the bottom-left cell.
    Columns increase rightward (1-4).
    Rows increase upward (1-4).

Percepts: Stench, Breeze, Glitter, Bump, Scream.
Actions: Forward, TurnLeft, TurnRight, Grab, Shoot, Climb.

Scoring:
    -1 per action, +1000 for escaping with gold, -1000 for death,
    -10 total for shooting (includes the -1 action cost).
"""

from __future__ import annotations

import random
from typing import Optional

# Direction cycle ordered counter-clockwise for TurnLeft indexing.
DIRECTIONS: list[str] = ["RIGHT", "UP", "LEFT", "DOWN"]

# Movement deltas keyed by direction name: (delta_col, delta_row).
DIRECTION_VECTORS: dict[str, tuple[int, int]] = {
    "RIGHT": (1, 0),
    "UP": (0, 1),
    "LEFT": (-1, 0),
    "DOWN": (0, -1),
}

VALID_ACTIONS: set[str] = {
    "Forward", "TurnLeft", "TurnRight", "Grab", "Shoot", "Climb",
}


class WumpusEnvironment:
    """A 4x4 Wumpus World grid environment.

    The environment owns all hidden state (hazard positions, gold
    position) and exposes only percepts to the agent.  It accepts
    actions, updates internal state, computes the score, and returns
    the resulting percepts.

    Args:
        grid_size: Side length of the square grid (default 4).
        wumpus_pos: Fixed Wumpus position, or ``None`` for random.
        gold_pos: Fixed gold position, or ``None`` for random.
        pits: Fixed list of pit positions, or ``None`` for random
              (~20 % per non-start cell).
    """

    def __init__(
        self,
        grid_size: int = 4,
        wumpus_pos: Optional[tuple[int, int]] = None,
        gold_pos: Optional[tuple[int, int]] = None,
        pits: Optional[list[tuple[int, int]]] = None,
    ) -> None:
        self.size: int = grid_size

        # All cells except the safe starting square.
        available = [
            (c, r)
            for c in range(1, self.size + 1)
            for r in range(1, self.size + 1)
            if (c, r) != (1, 1)
        ]

        # --- Board layout (hidden from the agent) -------------------
        self.wumpus_pos: tuple[int, int] = (
            wumpus_pos if wumpus_pos is not None
            else random.choice(available)
        )
        self.gold_pos: tuple[int, int] = (
            gold_pos if gold_pos is not None
            else random.choice(available)
        )
        if pits is not None:
            self.pits: set[tuple[int, int]] = set(pits)
        else:
            self.pits = {
                cell for cell in available if random.random() < 0.2
            }

        # --- Agent state --------------------------------------------
        self.agent_pos: tuple[int, int] = (1, 1)
        self.agent_dir: str = "RIGHT"
        self.has_gold: bool = False
        self.has_arrow: bool = True
        self.wumpus_alive: bool = True
        self.score: int = 0
        self.game_over: bool = False
        self.won: bool = False

    # ----------------------------------------------------------------
    # Helpers
    # ----------------------------------------------------------------

    def get_adjacent(self, pos: tuple[int, int]) -> list[tuple[int, int]]:
        """Return the orthogonally adjacent cells within the grid.

        Args:
            pos: ``(col, row)`` of the cell to query.

        Returns:
            List of valid ``(col, row)`` neighbours.
        """
        col, row = pos
        neighbours: list[tuple[int, int]] = []
        for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nc, nr = col + dc, row + dr
            if 1 <= nc <= self.size and 1 <= nr <= self.size:
                neighbours.append((nc, nr))
        return neighbours

    # ----------------------------------------------------------------
    # Percepts
    # ----------------------------------------------------------------

    def get_percepts(
        self,
        bump: bool = False,
        scream: bool = False,
    ) -> dict[str, bool]:
        """Generate percepts for the agent's current cell.

        Stench and Breeze depend on adjacency to a live Wumpus or
        pits respectively.  Glitter is ``True`` when gold is present
        at the agent's cell and has not yet been grabbed.  Bump and
        Scream are transient flags passed in by :meth:`step`.

        Args:
            bump: Whether the agent just hit a wall.
            scream: Whether the Wumpus was just killed.

        Returns:
            Dict with keys ``Stench``, ``Breeze``, ``Glitter``,
            ``Bump``, ``Scream``, each mapping to a bool.
        """
        adj = self.get_adjacent(self.agent_pos)

        stench = self.wumpus_alive and self.wumpus_pos in adj
        breeze = any(cell in self.pits for cell in adj)
        glitter = (not self.has_gold) and (self.agent_pos == self.gold_pos)

        return {
            "Stench": stench,
            "Breeze": breeze,
            "Glitter": glitter,
            "Bump": bump,
            "Scream": scream,
        }

    # ----------------------------------------------------------------
    # Action execution
    # ----------------------------------------------------------------

    def step(self, action: str) -> dict[str, bool]:
        """Execute *action* and return the resulting percepts.

        Every action costs −1.  Shooting costs an additional −9 when
        the agent still has the arrow.  Entering a pit or a cell with
        a live Wumpus causes death (−1000).  Climbing out of ``(1,1)``
        with gold awards +1000.

        Args:
            action: One of ``Forward``, ``TurnLeft``, ``TurnRight``,
                    ``Grab``, ``Shoot``, ``Climb``.

        Returns:
            Percepts dict (see :meth:`get_percepts`).

        Raises:
            ValueError: If *action* is not a recognised action string.
        """
        if action not in VALID_ACTIONS:
            raise ValueError(
                f"Invalid action {action!r}. "
                f"Valid actions: {sorted(VALID_ACTIONS)}"
            )

        # Once the game is over no more state changes occur.
        if self.game_over:
            return self.get_percepts()

        bump = False
        scream = False

        # Universal action cost.
        self.score -= 1

        # --- Forward ------------------------------------------------
        if action == "Forward":
            dc, dr = DIRECTION_VECTORS[self.agent_dir]
            new_col = self.agent_pos[0] + dc
            new_row = self.agent_pos[1] + dr

            if 1 <= new_col <= self.size and 1 <= new_row <= self.size:
                self.agent_pos = (new_col, new_row)

                # Death by pit.
                if self.agent_pos in self.pits:
                    self.score -= 1000
                    self.game_over = True
                    self.won = False
                    return self.get_percepts(bump=False, scream=False)

                # Death by live Wumpus.
                if self.wumpus_alive and self.agent_pos == self.wumpus_pos:
                    self.score -= 1000
                    self.game_over = True
                    self.won = False
                    return self.get_percepts(bump=False, scream=False)
            else:
                # Wall collision — agent stays in place.
                bump = True

        # --- TurnLeft (counter-clockwise) ---------------------------
        elif action == "TurnLeft":
            idx = DIRECTIONS.index(self.agent_dir)
            self.agent_dir = DIRECTIONS[(idx + 1) % 4]

        # --- TurnRight (clockwise) ----------------------------------
        elif action == "TurnRight":
            idx = DIRECTIONS.index(self.agent_dir)
            self.agent_dir = DIRECTIONS[(idx - 1) % 4]

        # --- Grab ---------------------------------------------------
        elif action == "Grab":
            if self.agent_pos == self.gold_pos and not self.has_gold:
                self.has_gold = True

        # --- Shoot --------------------------------------------------
        elif action == "Shoot":
            if self.has_arrow:
                self.has_arrow = False
                self.score -= 9  # Additional arrow penalty.

                # Arrow travels along the facing direction until it
                # leaves the grid or hits the Wumpus.
                dc, dr = DIRECTION_VECTORS[self.agent_dir]
                ac, ar = self.agent_pos  # arrow starts at agent cell
                while True:
                    ac += dc
                    ar += dr
                    if not (1 <= ac <= self.size and 1 <= ar <= self.size):
                        break
                    if self.wumpus_alive and (ac, ar) == self.wumpus_pos:
                        self.wumpus_alive = False
                        scream = True
                        break
            # No arrow → wasted action (only the −1 cost applies).

        # --- Climb --------------------------------------------------
        elif action == "Climb":
            if self.agent_pos == (1, 1):
                self.game_over = True
                if self.has_gold:
                    self.score += 1000
                    self.won = True
                else:
                    self.won = False
            # Climbing anywhere else is a wasted action.

        return self.get_percepts(bump=bump, scream=scream)
