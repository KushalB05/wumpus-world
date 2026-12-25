"""Wumpus World Knowledge Base Module.

Implements a propositional-logic knowledge base for the Wumpus World
agent. Uses TELL/ASK interface and model checking (TT-Entails) to
determine which cells are guaranteed safe, confirmed hazards, or
possible hazards.

Classes:
    WumpusKnowledgeBase: Maintains logical knowledge about the grid,
    performs inference using propositional logic rules, and answers
    queries about cell safety via model enumeration.

Propositional Symbols:
    P(x,y) — Pit at cell (x,y).
    W(x,y) — Wumpus at cell (x,y).
    B(x,y) — Breeze perceived at cell (x,y).
    S(x,y) — Stench perceived at cell (x,y).
    G(x,y) — Glitter perceived at cell (x,y).
    OK(x,y) — Cell (x,y) is safe (no pit, no live Wumpus).

Key Rules:
    1. NOT P(1,1) AND NOT W(1,1) — start cell is safe.
    2. B(x,y) iff at least one orthogonally adjacent cell contains a pit.
    3. S(x,y) iff at least one orthogonally adjacent cell contains a live Wumpus.
    4. OK(x,y) iff NOT P(x,y) AND NOT W(x,y).
"""

from __future__ import annotations

import itertools
from typing import Optional


class WumpusKnowledgeBase:
    """Propositional Logic Knowledge Base for Wumpus World.

    Maintains beliefs, percept history, and hazard deductions. Performs
    sound logical inference and model checking (TT-Entails) to deduce
    guaranteed safe cells, confirmed hazards, and possible hazards.

    Attributes:
        size: Dimension of the N x N grid (default 4).
        visited: Set of visited coordinates (col, row).
        breeze_cells: Set of visited cells where Breeze was perceived.
        no_breeze_cells: Set of visited cells where Breeze was NOT perceived.
        stench_cells: Set of visited cells where Stench was perceived.
        no_stench_cells: Set of visited cells where Stench was NOT perceived.
        wumpus_alive: Whether the Wumpus is currently considered alive.
        safe: Set of cells proven safe (OK(x,y)).
        confirmed_pits: Set of cells proven to contain a pit (P(x,y)).
        confirmed_wumpus: Set of cells proven to contain the live Wumpus.
        possible_pits: Set of cells that might contain a pit in some consistent model.
        possible_wumpus: Set of cells that might contain the Wumpus in some consistent model.
        reasoning_log: List of human-readable explanation strings describing deductions.
    """

    def __init__(self, grid_size: int = 4) -> None:
        self.size: int = grid_size
        self.visited: set[tuple[int, int]] = set()

        # Percept histories
        self.breeze_cells: set[tuple[int, int]] = set()
        self.no_breeze_cells: set[tuple[int, int]] = set()
        self.stench_cells: set[tuple[int, int]] = set()
        self.no_stench_cells: set[tuple[int, int]] = set()

        self.wumpus_alive: bool = True

        # Inferred knowledge sets
        self.safe: set[tuple[int, int]] = {(1, 1)}
        self.confirmed_pits: set[tuple[int, int]] = set()
        self.confirmed_wumpus: set[tuple[int, int]] = set()
        self.possible_pits: set[tuple[int, int]] = set()
        self.possible_wumpus: set[tuple[int, int]] = set()

        # Proven non-hazard sets for quick pruning
        self.proven_not_pit: set[tuple[int, int]] = {(1, 1)}
        self.proven_not_wumpus: set[tuple[int, int]] = {(1, 1)}

        self.reasoning_log: list[str] = [
            "KB Initialized: (1,1) is safe (NOT P(1,1) AND NOT W(1,1))."
        ]

    # ----------------------------------------------------------------
    # Grid Helpers
    # ----------------------------------------------------------------

    def get_adjacent(self, pos: tuple[int, int]) -> list[tuple[int, int]]:
        """Return orthogonally adjacent coordinates within grid boundaries."""
        col, row = pos
        neighbours: list[tuple[int, int]] = []
        for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nc, nr = col + dc, row + dr
            if 1 <= nc <= self.size and 1 <= nr <= self.size:
                neighbours.append((nc, nr))
        return neighbours

    def _all_cells(self) -> list[tuple[int, int]]:
        """Return all cells in the grid."""
        return [
            (c, r)
            for c in range(1, self.size + 1)
            for r in range(1, self.size + 1)
        ]

    # ----------------------------------------------------------------
    # TELL Operation
    # ----------------------------------------------------------------

    def tell(self, pos: tuple[int, int], percepts: dict[str, bool]) -> None:
        """Receive percepts from the environment at pos and perform inference.

        Args:
            pos: Current cell (col, row).
            percepts: Dictionary containing 'Stench', 'Breeze', 'Glitter',
                      'Bump', 'Scream'.
        """
        self.visited.add(pos)
        self.safe.add(pos)
        self.proven_not_pit.add(pos)
        self.proven_not_wumpus.add(pos)

        log_entry = f"TELL at {pos}: Percepts={percepts}"
        self.reasoning_log.append(log_entry)

        # Handle Scream (Wumpus dead)
        if percepts.get("Scream", False):
            self.wumpus_alive = False
            self.confirmed_wumpus.clear()
            self.possible_wumpus.clear()
            self.reasoning_log.append("Scream heard: Wumpus is dead! Wumpus threat removed.")

        # Record Breeze percepts
        if percepts.get("Breeze", False):
            self.breeze_cells.add(pos)
        else:
            self.no_breeze_cells.add(pos)
            # Direct deduction: No breeze at pos => All adjacent cells have NO pit
            for adj in self.get_adjacent(pos):
                if adj not in self.proven_not_pit:
                    self.proven_not_pit.add(adj)
                    self.reasoning_log.append(
                        f"No breeze at {pos} => Proven NOT Pit at {adj}."
                    )

        # Record Stench percepts (if wumpus is alive)
        if self.wumpus_alive:
            if percepts.get("Stench", False):
                self.stench_cells.add(pos)
            else:
                self.no_stench_cells.add(pos)
                # Direct deduction: No stench at pos => All adjacent cells have NO Wumpus
                for adj in self.get_adjacent(pos):
                    if adj not in self.proven_not_wumpus:
                        self.proven_not_wumpus.add(adj)
                        self.reasoning_log.append(
                            f"No stench at {pos} => Proven NOT Wumpus at {adj}."
                        )

        # Run logical inference and model checking
        self._infer()

    # ----------------------------------------------------------------
    # Model Consistency Checks
    # ----------------------------------------------------------------

    def _is_pit_model_consistent(self, pit_map: dict[tuple[int, int], bool]) -> bool:
        """Check if a pit assignment (cell -> bool) satisfies all known rules.

        Rules to satisfy:
        1. Cells in proven_not_pit must have pit_map == False.
        2. Cells in confirmed_pits must have pit_map == True (if assigned).
        3. For every visited cell with Breeze, at least one neighbour must have pit_map == True.
        4. For every visited cell with No Breeze, ALL neighbours must have pit_map == False.
        """
        for cell, is_pit in pit_map.items():
            if is_pit and cell in self.proven_not_pit:
                return False

        # Check No Breeze constraint
        for nb in self.no_breeze_cells:
            for adj in self.get_adjacent(nb):
                if pit_map.get(adj, False):
                    return False

        # Check Breeze constraint
        for b in self.breeze_cells:
            adjacents = self.get_adjacent(b)
            # Check if at least one adjacent could be or is a pit
            has_pit = any(pit_map.get(adj, False) for adj in adjacents)
            if not has_pit:
                return False

        return True

    def _is_wumpus_model_consistent(self, wumpus_map: dict[tuple[int, int], bool]) -> bool:
        """Check if a Wumpus assignment satisfies all known rules.

        Rules:
        1. At most one cell has Wumpus == True.
        2. Visited cells cannot have live Wumpus (agent survived).
        3. Cells in proven_not_wumpus must have Wumpus == False.
        4. For every visited cell with Stench, adjacent cell with Wumpus == True must exist.
        5. For every visited cell with No Stench, no adjacent cell can have Wumpus == True.
        """
        wumpus_cells = [cell for cell, is_w in wumpus_map.items() if is_w]
        if len(wumpus_cells) > 1:
            return False

        for cell in wumpus_cells:
            if cell in self.proven_not_wumpus or cell in self.visited:
                return False

        # Check No Stench constraints
        for ns in self.no_stench_cells:
            for adj in self.get_adjacent(ns):
                if wumpus_map.get(adj, False):
                    return False

        # Check Stench constraints
        for s in self.stench_cells:
            adjacents = self.get_adjacent(s)
            has_wumpus = any(wumpus_map.get(adj, False) for adj in adjacents)
            if not has_wumpus:
                return False

        return True

    # ----------------------------------------------------------------
    # Inference Engine & Model Checking
    # ----------------------------------------------------------------

    def _infer(self) -> None:
        """Deduce confirmed hazards, possible hazards, and guaranteed safe cells.

        Uses propositional logic constraints and model checking (TT-entails)
        over the relevant frontier cells.
        """
        # 1. Direct deductions from Breeze cells
        for b in list(self.breeze_cells):
            unknown_adj = [adj for adj in self.get_adjacent(b) if adj not in self.proven_not_pit]
            if len(unknown_adj) == 1:
                confirmed = unknown_adj[0]
                if confirmed not in self.confirmed_pits:
                    self.confirmed_pits.add(confirmed)
                    self.reasoning_log.append(
                        f"Breeze at {b} with only 1 unknown neighbour => Confirmed Pit at {confirmed}."
                    )

        # 2. Wumpus inference
        if not self.wumpus_alive:
            self.confirmed_wumpus.clear()
            self.possible_wumpus.clear()
        else:
            # Candidates for Wumpus: cells not proven NOT wumpus and not visited
            all_cells = set(self._all_cells())
            candidates = all_cells - self.proven_not_wumpus - self.visited

            # Filter candidates against all Stench and No Stench constraints
            valid_wumpus_cells: set[tuple[int, int]] = set()
            for cand in candidates:
                # Test if cand as the single Wumpus is consistent
                w_map = {c: (c == cand) for c in (candidates | self.visited)}
                if self._is_wumpus_model_consistent(w_map):
                    valid_wumpus_cells.add(cand)

            self.possible_wumpus = valid_wumpus_cells
            if len(valid_wumpus_cells) == 1:
                self.confirmed_wumpus = set(valid_wumpus_cells)
                self.reasoning_log.append(
                    f"Only one consistent Wumpus location remaining => Confirmed Wumpus at {list(valid_wumpus_cells)[0]}."
                )
            else:
                self.confirmed_wumpus.clear()

        # 3. Model checking for Pits over frontier
        # Frontier cells are unvisited cells adjacent to at least one visited cell
        frontier: set[tuple[int, int]] = set()
        for v in self.visited:
            for adj in self.get_adjacent(v):
                if adj not in self.visited:
                    frontier.add(adj)

        # Identify cells on the pit frontier whose pit status is still unknown
        pit_frontier = [c for c in frontier if c not in self.proven_not_pit and c not in self.confirmed_pits]

        # Enumerate models over pit_frontier
        if not self.breeze_cells:
            # If no breeze anywhere, all adjacent are already proven not pit
            self.possible_pits = set(self.confirmed_pits)
        else:
            # Perform model checking over pit_frontier
            consistent_models: list[dict[tuple[int, int], bool]] = []
            fixed_knowns = {c: True for c in self.confirmed_pits}
            fixed_knowns.update({c: False for c in self.proven_not_pit})

            # Check combinations of truth values for pit_frontier
            for assignment in itertools.product([False, True], repeat=len(pit_frontier)):
                model = dict(zip(pit_frontier, assignment))
                model.update(fixed_knowns)
                if self._is_pit_model_consistent(model):
                    consistent_models.append(model)

            if consistent_models:
                # Check entailment for each cell in pit_frontier
                new_possible_pits: set[tuple[int, int]] = set(self.confirmed_pits)
                for cell in pit_frontier:
                    all_true = all(m[cell] is True for m in consistent_models)
                    all_false = all(m[cell] is False for m in consistent_models)
                    any_true = any(m[cell] is True for m in consistent_models)

                    if all_false:
                        if cell not in self.proven_not_pit:
                            self.proven_not_pit.add(cell)
                            self.reasoning_log.append(
                                f"Model checking entails NOT Pit at {cell}."
                            )
                    elif all_true:
                        if cell not in self.confirmed_pits:
                            self.confirmed_pits.add(cell)
                            self.reasoning_log.append(
                                f"Model checking entails Confirmed Pit at {cell}."
                            )
                    if any_true:
                        new_possible_pits.add(cell)

                self.possible_pits = new_possible_pits
            else:
                self.possible_pits = set(self.confirmed_pits)

        # 4. Update Safe Cells
        # Cell is safe iff NOT Pit is proven AND NOT live Wumpus is proven.
        for c in self._all_cells():
            if c in self.visited:
                self.safe.add(c)
                continue
            is_pit_free = c in self.proven_not_pit
            is_wumpus_free = (not self.wumpus_alive) or (c in self.proven_not_wumpus) or (
                len(self.confirmed_wumpus) == 1 and c not in self.confirmed_wumpus
            )

            if is_pit_free and is_wumpus_free:
                if c not in self.safe:
                    self.safe.add(c)
                    self.reasoning_log.append(
                        f"Safety entailed for {c}: proven no pit and no live Wumpus."
                    )

    # ----------------------------------------------------------------
    # ASK Interface
    # ----------------------------------------------------------------

    def ask_safe_unvisited(self) -> set[tuple[int, int]]:
        """Return the set of guaranteed safe cells that have not yet been visited."""
        return {c for c in self.safe if c not in self.visited}
