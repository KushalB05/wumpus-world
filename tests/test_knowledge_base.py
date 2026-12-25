"""Tests for the Wumpus World Knowledge Base.

Covers: initial state, TELL operation, negative breeze/stench
inference, positive breeze/stench constraints, model consistency,
confirmed hazards, possible hazards, safe-cell entailment, and
Scream handling.
"""

import pytest
from knowledge_base import WumpusKnowledgeBase


class TestKnowledgeBaseInitialState:
    """Verify initial configuration of WumpusKnowledgeBase."""

    def test_initial_attributes(self) -> None:
        kb = WumpusKnowledgeBase(grid_size=4)
        assert kb.size == 4
        assert kb.visited == set()
        assert kb.breeze_cells == set()
        assert kb.stench_cells == set()
        assert kb.wumpus_alive is True
        assert kb.safe == {(1, 1)}
        assert kb.confirmed_pits == set()
        assert kb.confirmed_wumpus == set()
        assert kb.possible_pits == set()
        assert kb.possible_wumpus == set()
        assert len(kb.reasoning_log) > 0

    def test_initial_safe_unvisited(self) -> None:
        kb = WumpusKnowledgeBase(grid_size=4)
        assert kb.ask_safe_unvisited() == {(1, 1)}


class TestKnowledgeBaseTellAndNegativePercepts:
    """Verify TELL with clean / negative percepts."""

    def test_tell_clean_start_cell(self) -> None:
        kb = WumpusKnowledgeBase(grid_size=4)
        percepts = {"Stench": False, "Breeze": False, "Glitter": False, "Bump": False, "Scream": False}
        kb.tell((1, 1), percepts)

        assert (1, 1) in kb.visited
        assert (1, 1) in kb.safe
        # Orthogonally adjacent cells (1,2) and (2,1) must be entailed safe
        assert (1, 2) in kb.safe
        assert (2, 1) in kb.safe
        assert kb.ask_safe_unvisited() == {(1, 2), (2, 1)}
        assert (1, 2) in kb.proven_not_pit
        assert (2, 1) in kb.proven_not_pit
        assert (1, 2) in kb.proven_not_wumpus
        assert (2, 1) in kb.proven_not_wumpus

    def test_negative_breeze_marks_all_adjacent_pit_free(self) -> None:
        kb = WumpusKnowledgeBase(grid_size=4)
        kb.tell((2, 2), {"Stench": False, "Breeze": False, "Glitter": False, "Bump": False, "Scream": False})
        for adj in [(1, 2), (3, 2), (2, 1), (2, 3)]:
            assert adj in kb.proven_not_pit

    def test_negative_stench_marks_all_adjacent_wumpus_free(self) -> None:
        kb = WumpusKnowledgeBase(grid_size=4)
        kb.tell((2, 2), {"Stench": False, "Breeze": False, "Glitter": False, "Bump": False, "Scream": False})
        for adj in [(1, 2), (3, 2), (2, 1), (2, 3)]:
            assert adj in kb.proven_not_wumpus


class TestKnowledgeBaseHazardInference:
    """Verify multi-clue hazard deduction and model consistency."""

    def test_positive_breeze_single_unknown_neighbour(self) -> None:
        """(1,1) safe, move to (2,1) breeze. Neighbours: (1,1), (3,1), (2,2).

        Then visit (1,2) no breeze => (2,2) and (1,3) safe.
        This forces (3,1) to be a confirmed pit!
        """
        kb = WumpusKnowledgeBase(grid_size=4)
        clean = {"Stench": False, "Breeze": False, "Glitter": False, "Bump": False, "Scream": False}
        breeze = {"Stench": False, "Breeze": True, "Glitter": False, "Bump": False, "Scream": False}

        kb.tell((1, 1), clean)
        kb.tell((2, 1), breeze)
        # At this point, (3,1) and (2,2) are possible pits
        assert (3, 1) in kb.possible_pits
        assert (2, 2) in kb.possible_pits
        assert (3, 1) not in kb.safe
        assert (2, 2) not in kb.safe

        # Visit (1,2) with no breeze
        kb.tell((1, 2), clean)
        # Now (2,2) is proven NOT pit, leaving (3,1) as confirmed pit
        assert (3, 1) in kb.confirmed_pits
        assert (2, 2) in kb.safe
        assert (1, 3) in kb.safe
        assert (3, 1) not in kb.safe

    def test_positive_stench_single_wumpus_deduction(self) -> None:
        """(1,1) clean, (2,1) stench, (1,2) no stench => Wumpus confirmed at (3,1)."""
        kb = WumpusKnowledgeBase(grid_size=4)
        clean = {"Stench": False, "Breeze": False, "Glitter": False, "Bump": False, "Scream": False}
        stench = {"Stench": True, "Breeze": False, "Glitter": False, "Bump": False, "Scream": False}

        kb.tell((1, 1), clean)
        kb.tell((2, 1), stench)
        kb.tell((1, 2), clean)

        assert (3, 1) in kb.confirmed_wumpus
        assert len(kb.confirmed_wumpus) == 1
        assert (3, 1) not in kb.safe
        # (2,2) is safe because neither pit nor wumpus
        assert (2, 2) in kb.safe

    def test_model_consistency_methods(self) -> None:
        kb = WumpusKnowledgeBase(grid_size=4)
        clean = {"Stench": False, "Breeze": False, "Glitter": False, "Bump": False, "Scream": False}
        breeze = {"Stench": False, "Breeze": True, "Glitter": False, "Bump": False, "Scream": False}

        kb.tell((1, 1), clean)
        kb.tell((2, 1), breeze)

        # Model where (3,1) is pit should be consistent
        m1 = {(3, 1): True, (2, 2): False, (1, 1): False, (2, 1): False}
        assert kb._is_pit_model_consistent(m1) is True

        # Model where no neighbour of (2,1) is pit should be inconsistent
        m2 = {(3, 1): False, (2, 2): False, (1, 1): False, (2, 1): False}
        assert kb._is_pit_model_consistent(m2) is False


class TestKnowledgeBaseScreamHandling:
    """Verify Scream updates knowledge base and clears Wumpus threat."""

    def test_scream_kills_wumpus_and_frees_safety(self) -> None:
        kb = WumpusKnowledgeBase(grid_size=4)
        clean = {"Stench": False, "Breeze": False, "Glitter": False, "Bump": False, "Scream": False}
        stench = {"Stench": True, "Breeze": False, "Glitter": False, "Bump": False, "Scream": False}

        kb.tell((1, 1), clean)
        kb.tell((2, 1), stench)
        kb.tell((1, 2), clean)

        # Wumpus is at (3,1)
        assert (3, 1) in kb.confirmed_wumpus
        assert (3, 1) not in kb.safe

        # Agent fires arrow and hears Scream
        scream_percept = {"Stench": False, "Breeze": False, "Glitter": False, "Bump": False, "Scream": True}
        kb.tell((2, 1), scream_percept)

        assert kb.wumpus_alive is False
        assert len(kb.confirmed_wumpus) == 0
        assert len(kb.possible_wumpus) == 0
        # (3,1) had no breeze adjacent to it (no breeze at (2,1)), so it is now safe!
        # Wait, was there a breeze at (2,1)? No, only stench.
        # So (3,1) is pit-free and wumpus is dead => (3,1) becomes safe!
        assert (3, 1) in kb.safe
